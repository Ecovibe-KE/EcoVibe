"""Central carbon calculation engine.

Emissions = activity data x emission factor. Factors are resolved from the
database, never hardcoded here. Every calculation records the exact factor
snapshot and methodology version used, so historical results can be
reproduced even after factors are updated.
"""

from collections import defaultdict
from datetime import date, datetime
from decimal import Decimal

from models import db
from models.carbon import (
    AssessmentStatus,
    CarbonActivity,
    CarbonAssessment,
    CarbonRecommendation,
    CarbonResult,
)
from .constants import (
    ASSESSMENT_TYPES,
    DIVERSION_METHODS,
    ENGINE_VERSION,
    METHODOLOGY_VERSION,
    RECYCLING_METHODS,
    WASTE_METHOD_ALIASES,
)
from .factors import EmissionFactorService, MissingFactorError
from .recommendations import RecommendationService
from .scope import classify_scope
from .units import UnitConversionError, normalize_quantity


def _as_date(value):
    if value in (None, ""):
        return None
    if isinstance(value, date):
        return value
    return datetime.strptime(str(value)[:10], "%Y-%m-%d").date()


class CarbonCalculator:
    """Calculate and persist carbon footprints from activity data."""

    def calculate(self, payload, as_of=None):
        """Run a calculation without writing to the database."""
        if not isinstance(payload, dict):
            raise ValueError("Calculation payload must be an object")
        assessment_type = payload.get("assessment_type", "personal")
        if assessment_type not in ASSESSMENT_TYPES:
            raise ValueError(f"Invalid assessment_type: {assessment_type}")
        activities = payload.get("activities")
        if not isinstance(activities, list) or not activities:
            raise ValueError("At least one activity is required")

        as_of = _as_date(as_of) or _as_date(payload.get("end_date")) or date.today()
        country = payload.get("country")
        calculated = []
        warnings = []
        by_category = defaultdict(lambda: Decimal("0"))
        by_gas = defaultdict(lambda: Decimal("0"))
        by_scope = defaultdict(lambda: Decimal("0"))
        waste_tonnes = defaultdict(lambda: Decimal("0"))

        for index, activity in enumerate(activities):
            if not isinstance(activity, dict):
                warnings.append(f"Activity {index + 1} is not an object; skipped")
                continue

            # Waste mass is tracked even when no treatment factor exists so
            # circular-economy metrics still reflect reported waste.
            if activity.get("category") == "waste":
                method = WASTE_METHOD_ALIASES.get(
                    str(activity.get("waste_method", "")).strip().lower()
                )
                try:
                    tonnes = normalize_quantity(
                        activity.get("quantity"),
                        activity.get("unit") or "kg",
                        "tonne",
                    )
                    waste_tonnes[method or "unspecified"] += tonnes
                except (UnitConversionError, ValueError):
                    pass

            try:
                item = self._calculate_activity(
                    activity, assessment_type, country, as_of
                )
            except (MissingFactorError, UnitConversionError, ValueError) as exc:
                warnings.append(
                    f"{activity.get('category', 'activity')}/"
                    f"{activity.get('activity_type', 'unknown')}: {exc}"
                )
                item = {
                    "category": activity.get("category"),
                    "activity_type": activity.get("activity_type"),
                    "description": activity.get("description"),
                    "quantity": None,
                    "unit": activity.get("unit"),
                    "raw_data": activity,
                    "factor_id": None,
                    "factor_snapshot": None,
                    "scope": None,
                    "greenhouse_gas": None,
                    "emissions_kg_co2e": None,
                    "calculation_note": str(exc),
                    "error": str(exc),
                }
            calculated.append(item)

            if item["emissions_kg_co2e"] is not None:
                emissions = Decimal(str(item["emissions_kg_co2e"]))
                by_category[item["category"]] += emissions
                by_gas[item["greenhouse_gas"] or "CO2e"] += emissions
                if item["scope"]:
                    by_scope[item["scope"]] += emissions

        total = sum(by_category.values(), Decimal("0"))
        period_label = self._period_label(payload)
        result = {
            "status": (
                AssessmentStatus.COMPLETED if not warnings else AssessmentStatus.PARTIAL
            ),
            "assessment_type": assessment_type,
            "subject_name": payload.get("subject_name"),
            "country": country,
            "county": payload.get("county"),
            "industry": payload.get("industry"),
            "organization_name": payload.get("organization_name"),
            "organization_size": payload.get("organization_size"),
            "start_date": (
                _as_date(payload.get("start_date")).isoformat()
                if _as_date(payload.get("start_date"))
                else None
            ),
            "end_date": (
                _as_date(payload.get("end_date")).isoformat()
                if _as_date(payload.get("end_date"))
                else None
            ),
            "reporting_period": payload.get("reporting_period"),
            "period_label": period_label,
            "activities": calculated,
            "totals": {
                "kg_co2e": float(total),
                "tonnes_co2e": float(total / Decimal("1000")),
            },
            "by_category": {key: float(value) for key, value in by_category.items()},
            "by_gas": {key: float(value) for key, value in by_gas.items()},
            "by_scope": {key: float(value) for key, value in by_scope.items()},
            "hotspots": self._hotspots(by_category, total),
            "waste_metrics": self._waste_metrics(waste_tonnes),
            "recommendations": RecommendationService.generate(by_category, total),
            "warnings": warnings,
            "methodology": {
                "engine_version": ENGINE_VERSION,
                "methodology_version": METHODOLOGY_VERSION,
                "formula": "Emissions (kg CO2e) = activity data x emission factor",
                "disclosure": (
                    "Calculated estimate using administrator-approved factors. "
                    "This is not an independently verified emissions inventory."
                ),
            },
        }
        return result

    @staticmethod
    def _calculate_activity(activity, assessment_type, country, as_of):
        category = activity.get("category")
        activity_type = activity.get("activity_type")
        if not category or not activity_type:
            raise ValueError("category and activity_type are required")

        lookup_category = category
        lookup_activity = activity_type
        method = None
        note = None
        quantity = activity.get("quantity")
        unit = activity.get("unit")

        if category == "transport" and activity.get("fuel_type"):
            # Fuel-based and distance-based methods are mutually exclusive to
            # prevent double counting the same journey.
            lookup_category = "energy"
            lookup_activity = activity["fuel_type"]
            if activity.get("fuel_litres") not in (None, ""):
                quantity = activity["fuel_litres"]
                unit = "litre"
                note = (
                    "Fuel-based method applied; distance-based emissions excluded "
                    "to avoid double counting."
                )
            elif activity.get("distance_km") not in (None, ""):
                raise MissingFactorError(
                    "No approved distance-based factor for this transport mode; "
                    "supply fuel consumed or add a documented distance factor"
                )
            else:
                raise ValueError("Vehicle activities require fuel consumed or distance")
        elif category == "waste":
            method = WASTE_METHOD_ALIASES.get(
                str(activity.get("waste_method", "")).strip().lower()
            )
            if not method:
                raise ValueError("A supported waste management method is required")
            unit = unit or "kg"
        elif category == "water":
            unit = unit or "m3"
            if activity_type == "wastewater":
                lookup_activity = "wastewater_treatment"
            elif activity_type in ("borehole", "private_provider"):
                lookup_activity = "water_supply"
                note = (
                    "Water supply factor applied; verify provider-specific factors "
                    "where available."
                )

        if quantity is None:
            raise ValueError("Activity quantity is required")
        if str(unit).lower() in ("kes", "ksh", "shilling", "shillings", "currency"):
            raise UnitConversionError(
                "Spend-based inputs require an administrator-configured monetary "
                "factor; provide consumption in physical units instead"
            )

        factor = EmissionFactorService.resolve(
            lookup_category,
            lookup_activity,
            preferred_unit=unit,
            country=country,
            treatment_method=method,
            as_of=as_of,
        )
        normalized = normalize_quantity(quantity, unit, factor.unit)
        emissions = normalized * Decimal(str(factor.emission_value))

        return {
            "category": category,
            "activity_type": activity_type,
            "description": activity.get("description"),
            "quantity": float(normalized),
            "unit": factor.unit,
            "raw_data": activity,
            "factor_id": factor.id,
            "factor_snapshot": EmissionFactorService.snapshot(factor),
            "scope": classify_scope(category, activity_type, assessment_type),
            "greenhouse_gas": factor.greenhouse_gas,
            "emissions_kg_co2e": float(emissions),
            "calculation_note": note,
            "error": None,
        }

    @staticmethod
    def _hotspots(by_category, total):
        if total <= 0:
            return []
        hotspots = []
        for category, emissions in by_category.items():
            if emissions <= 0:
                continue
            hotspots.append(
                {
                    "category": category,
                    "kg_co2e": float(emissions),
                    "percentage": float(
                        (emissions / total * 100).quantize(Decimal("0.01"))
                    ),
                }
            )
        return sorted(hotspots, key=lambda item: item["kg_co2e"], reverse=True)

    @staticmethod
    def _waste_metrics(waste_tonnes):
        total = sum(waste_tonnes.values(), Decimal("0"))
        diverted = sum(
            (waste_tonnes.get(method, Decimal("0")) for method in DIVERSION_METHODS),
            Decimal("0"),
        )
        recycled = sum(
            (waste_tonnes.get(method, Decimal("0")) for method in RECYCLING_METHODS),
            Decimal("0"),
        )
        return {
            "total_waste_tonnes": float(total),
            "total_diverted_tonnes": float(diverted),
            "recycling_rate_percent": (
                float((recycled / total * 100).quantize(Decimal("0.01")))
                if total > 0
                else 0.0
            ),
            "waste_recovery_rate_percent": (
                float((diverted / total * 100).quantize(Decimal("0.01")))
                if total > 0
                else 0.0
            ),
            "by_method_tonnes": {
                key: float(value) for key, value in waste_tonnes.items()
            },
            "note": (
                "Recycling, composting and digestion are not assumed to be "
                "zero-emission; treatment-specific factors are applied."
            ),
        }

    @staticmethod
    def _period_label(payload):
        start = _as_date(payload.get("start_date"))
        end = _as_date(payload.get("end_date"))
        if start and end:
            return f"{start.isoformat()} to {end.isoformat()}"
        return payload.get("reporting_period") or "Not specified"

    def persist(self, payload, result, owner_id):
        """Store a calculated assessment, its activities and recommendations."""
        assessment = CarbonAssessment(
            owner_id=owner_id,
            assessment_type=result["assessment_type"],
            subject_name=result.get("subject_name") or "Unnamed assessment",
            country=result.get("country") or "KE",
            county=result.get("county"),
            industry=result.get("industry"),
            organization_name=result.get("organization_name"),
            organization_size=result.get("organization_size"),
            start_date=_as_date(result.get("start_date")),
            end_date=_as_date(result.get("end_date")),
            reporting_period=result.get("reporting_period"),
            status=result["status"],
            methodology_version=result["methodology"]["methodology_version"],
            engine_version=result["methodology"]["engine_version"],
            total_kg_co2e=result["totals"]["kg_co2e"],
            total_tonnes_co2e=result["totals"]["tonnes_co2e"],
        )
        for item in result["activities"]:
            assessment.activities.append(
                CarbonActivity(
                    category=item["category"],
                    activity_type=item["activity_type"],
                    description=item["description"],
                    quantity=item["quantity"] or 0,
                    unit=item["unit"] or "unit",
                    raw_data=item["raw_data"],
                    factor_id=item["factor_id"],
                    factor_snapshot=item["factor_snapshot"],
                    scope=item["scope"],
                    emissions_kg_co2e=item["emissions_kg_co2e"],
                    calculation_note=item["calculation_note"],
                )
            )
        assessment.result = CarbonResult(
            total_kg_co2e=result["totals"]["kg_co2e"],
            total_tonnes_co2e=result["totals"]["tonnes_co2e"],
            by_category=result["by_category"],
            by_gas=result["by_gas"],
            by_scope=result["by_scope"],
            hotspots=result["hotspots"],
            waste_metrics=result["waste_metrics"],
            period_label=result["period_label"],
            status=result["status"],
            methodology_version=result["methodology"]["methodology_version"],
            engine_version=result["methodology"]["engine_version"],
        )
        for recommendation in result["recommendations"]:
            assessment.recommendations.append(
                CarbonRecommendation(
                    category=recommendation["category"],
                    title=recommendation["title"],
                    description=recommendation["description"],
                    priority=recommendation["priority"],
                    estimated_reduction_kg=recommendation["estimated_reduction_kg"],
                )
            )
        db.session.add(assessment)
        return assessment

    @staticmethod
    def reproduce(assessment):
        """Recalculate totals from stored factor snapshots (no live factors)."""
        total = Decimal("0")
        by_category = defaultdict(lambda: Decimal("0"))
        for activity in assessment.activities:
            if activity.emissions_kg_co2e is not None:
                emissions = Decimal(str(activity.emissions_kg_co2e))
            elif activity.factor_snapshot:
                emissions = Decimal(str(activity.quantity)) * Decimal(
                    str(activity.factor_snapshot["emission_value"])
                )
            else:
                continue
            total += emissions
            by_category[activity.category] += emissions
        return {
            "total_kg_co2e": float(total),
            "by_category": {key: float(value) for key, value in by_category.items()},
        }
