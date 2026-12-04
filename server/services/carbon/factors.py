"""Emission factor selection and snapshotting."""

from datetime import date

from sqlalchemy import or_

from models.carbon import EmissionFactor, FactorApproval
from .units import canonical_unit, unit_dimension


class MissingFactorError(LookupError):
    """No approved, applicable emission factor was found."""


class EmissionFactorService:
    """Resolve administrator-approved factors for a given activity."""

    REQUIRED_FIELDS = (
        "name",
        "category",
        "activity_type",
        "emission_value",
        "unit",
        "greenhouse_gas",
        "co2e_conversion_basis",
        "geographic_applicability",
        "source_organization",
        "source_reference",
        "publication_year",
        "methodology_version",
    )

    @staticmethod
    def validate_factor_data(data):
        errors = []
        for field in EmissionFactorService.REQUIRED_FIELDS:
            if data.get(field) in (None, ""):
                errors.append(f"{field} is required")
        try:
            value = float(data.get("emission_value"))
            if value < 0:
                errors.append("emission_value must be zero or positive")
        except (TypeError, ValueError):
            errors.append("emission_value must be numeric")
        try:
            canonical_unit(data.get("unit"))
        except ValueError:
            errors.append("unit is not supported")
        if data.get("publication_year") is not None:
            try:
                year = int(data["publication_year"])
                if not 1900 <= year <= 2100:
                    errors.append("publication_year is out of range")
            except (TypeError, ValueError):
                errors.append("publication_year must be an integer")
        return errors

    @staticmethod
    def snapshot(factor):
        """Create an immutable record of the factor used in a calculation."""
        return {
            "id": factor.id,
            "name": factor.name,
            "category": factor.category,
            "activity_type": factor.activity_type,
            "treatment_method": factor.treatment_method,
            "emission_value": float(factor.emission_value),
            "unit": factor.unit,
            "greenhouse_gas": factor.greenhouse_gas,
            "co2e_conversion_basis": factor.co2e_conversion_basis,
            "gwp_version": factor.gwp_version,
            "geographic_applicability": factor.geographic_applicability,
            "country": factor.country,
            "source_organization": factor.source_organization,
            "source_reference": factor.source_reference,
            "publication_year": factor.publication_year,
            "effective_date": (
                factor.effective_date.isoformat() if factor.effective_date else None
            ),
            "expiry_date": (
                factor.expiry_date.isoformat() if factor.expiry_date else None
            ),
            "methodology_version": factor.methodology_version,
        }

    @staticmethod
    def resolve(
        category,
        activity_type,
        preferred_unit=None,
        country=None,
        treatment_method=None,
        as_of=None,
    ):
        """Return the best applicable approved factor or raise MissingFactorError.

        Selection priority: exact country match, documented international
        fallback, then other documented fallback countries; within a tier the
        most recently published factor wins. A factor whose unit dimension
        matches the supplied activity unit is preferred.
        """
        query = EmissionFactor.query.filter(
            EmissionFactor.approval_status == FactorApproval.APPROVED,
            EmissionFactor.is_active.is_(True),
            EmissionFactor.category == category,
            EmissionFactor.activity_type == activity_type,
        )
        if treatment_method is not None:
            query = query.filter(EmissionFactor.treatment_method == treatment_method)
        else:
            query = query.filter(EmissionFactor.treatment_method.is_(None))

        as_of = as_of or date.today()
        query = query.filter(
            or_(
                EmissionFactor.effective_date.is_(None),
                EmissionFactor.effective_date <= as_of,
            ),
            or_(
                EmissionFactor.expiry_date.is_(None),
                EmissionFactor.expiry_date >= as_of,
            ),
        )
        candidates = query.all()
        if not candidates:
            raise MissingFactorError(
                f"No approved emission factor for {category}/{activity_type}"
                + (f" ({treatment_method})" if treatment_method else "")
            )

        preferred_dim = unit_dimension(preferred_unit) if preferred_unit else None
        requested_country = (country or "").upper()

        def rank(factor):
            if factor.country and factor.country.upper() == requested_country:
                country_rank = 0
            elif (
                factor.country is None
                or "fallback" in (factor.geographic_applicability or "").lower()
                or "international" in (factor.geographic_applicability or "").lower()
            ):
                country_rank = 1
            else:
                country_rank = 2
            unit_rank = (
                0
                if preferred_dim and unit_dimension(factor.unit) == preferred_dim
                else 1
            )
            return (
                country_rank,
                unit_rank,
                -(factor.publication_year or 0),
                -(factor.effective_date.toordinal() if factor.effective_date else 0),
                -factor.id,
            )

        return sorted(candidates, key=rank)[0]
