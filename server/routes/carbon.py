"""Carbon calculator REST endpoints.

All endpoints use the existing JWT authentication, role model and response
envelope. Assessments are owner-scoped; administrators may inspect all
assessments and manage emission factors.
"""

import csv
import io
import logging
from datetime import date

from flask import Blueprint, Response, request
from flask_jwt_extended import get_jwt_identity, jwt_required
from flask_restful import Api, Resource

from models import db
from models.carbon import (
    CarbonAssessment,
    EmissionFactor,
    EmissionFactorAudit,
    FactorApproval,
)
from models.user import Role, User
from services.carbon import CarbonCalculator, EmissionFactorService
from services.carbon.constants import ASSESSMENT_TYPES, CATEGORIES, WASTE_METHODS
from utils.responses import restful_response

carbon_bp = Blueprint("carbon", __name__)
api = Api(carbon_bp)
logger = logging.getLogger(__name__)

ADMIN_ROLES = ("admin", "super_admin")
UPDATABLE_FACTOR_FIELDS = (
    "name",
    "category",
    "activity_type",
    "treatment_method",
    "emission_value",
    "unit",
    "greenhouse_gas",
    "co2e_conversion_basis",
    "gwp_version",
    "geographic_applicability",
    "country",
    "source_organization",
    "source_reference",
    "publication_year",
    "effective_date",
    "expiry_date",
    "methodology_version",
    "approval_status",
    "is_active",
    "notes",
)


def error(message, code=400):
    return restful_response("error", None, message, code)


def parse_date(value):
    if value in (None, ""):
        return None
    if isinstance(value, date):
        return value
    try:
        return date.fromisoformat(str(value)[:10])
    except ValueError:
        raise ValueError(f"Invalid ISO date: {value}")


def role_value(user):
    return user.role.value if hasattr(user.role, "value") else str(user.role)


def current_user():
    identity = get_jwt_identity()
    try:
        identity = int(identity)
    except (TypeError, ValueError):
        return None
    return db.session.get(User, identity)


def require_admin():
    def decorator(func):
        @jwt_required()
        def wrapper(*args, **kwargs):
            user = current_user()
            if not user:
                return error("User not found", 404)
            if role_value(user) not in ADMIN_ROLES:
                return error("Forbidden: administrator access required", 403)
            return func(*args, current_user=user, **kwargs)

        wrapper.__name__ = func.__name__
        return wrapper

    return decorator


def can_access(assessment, user):
    return role_value(user) in ADMIN_ROLES or assessment.owner_id == user.id


def pagination_args():
    page = max(1, request.args.get("page", 1, type=int) or 1)
    per_page = max(1, min(request.args.get("per_page", 10, type=int) or 10, 100))
    return page, per_page


def audit(factor_id, action, user_id, changes):
    db.session.add(
        EmissionFactorAudit(
            factor_id=factor_id, action=action, changed_by=user_id, changes=changes
        )
    )


class CarbonCalculationResource(Resource):
    @jwt_required()
    def post(self):
        user = current_user()
        if not user:
            return error("User not found", 404)
        payload = request.get_json(silent=True) or {}
        try:
            result = CarbonCalculator().calculate(payload)
        except ValueError as exc:
            return error(str(exc), 400)

        response_data = result
        if payload.get("save") is True:
            assessment = CarbonCalculator().persist(payload, result, user.id)
            db.session.commit()
            response_data = {
                "assessment": assessment.to_dict(),
                "results": result,
            }
        return restful_response("success", response_data, "Footprint calculated", 200)


class CarbonAssessmentListResource(Resource):
    @jwt_required()
    def get(self):
        user = current_user()
        if not user:
            return error("User not found", 404)
        page, per_page = pagination_args()
        query = CarbonAssessment.query.filter_by(is_deleted=False)
        if role_value(user) not in ADMIN_ROLES:
            query = query.filter_by(owner_id=user.id)
        assessment_type = request.args.get("assessment_type")
        if assessment_type:
            query = query.filter_by(assessment_type=assessment_type)
        status = request.args.get("status")
        if status:
            query = query.filter_by(status=status)
        search = request.args.get("search", "").strip()
        if search:
            query = query.filter(CarbonAssessment.subject_name.ilike(f"%{search}%"))
        result = query.order_by(CarbonAssessment.created_at.desc()).paginate(
            page=page, per_page=per_page, error_out=False
        )
        return restful_response(
            "success",
            {
                "assessments": [a.to_dict() for a in result.items],
                "pagination": {
                    "page": result.page,
                    "pages": result.pages,
                    "per_page": result.per_page,
                    "total": result.total,
                },
            },
            "Assessments retrieved successfully",
            200,
        )

    @jwt_required()
    def post(self):
        user = current_user()
        if not user:
            return error("User not found", 404)
        payload = request.get_json(silent=True) or {}
        if payload.get("assessment_type") not in ASSESSMENT_TYPES:
            return error("A valid assessment_type is required", 400)
        if not str(payload.get("subject_name", "")).strip():
            return error("subject_name is required", 400)
        try:
            result = CarbonCalculator().calculate(payload)
        except ValueError as exc:
            return error(str(exc), 400)
        assessment = CarbonCalculator().persist(payload, result, user.id)
        db.session.commit()
        return restful_response(
            "success",
            {"assessment": assessment.to_dict(), "results": result},
            "Assessment created successfully",
            201,
        )


class CarbonAssessmentResource(Resource):
    @jwt_required()
    def get(self, assessment_id):
        user = current_user()
        if not user:
            return error("User not found", 404)
        assessment = db.session.get(CarbonAssessment, assessment_id)
        if not assessment or assessment.is_deleted:
            return error("Assessment not found", 404)
        if not can_access(assessment, user):
            return error("Not authorized to view this assessment", 403)
        return restful_response(
            "success",
            assessment.to_dict(include_activities=True),
            "Assessment retrieved",
            200,
        )

    @jwt_required()
    def delete(self, assessment_id):
        user = current_user()
        if not user:
            return error("User not found", 404)
        assessment = db.session.get(CarbonAssessment, assessment_id)
        if not assessment or assessment.is_deleted:
            return error("Assessment not found", 404)
        if not can_access(assessment, user):
            return error("Not authorized to delete this assessment", 403)
        assessment.is_deleted = True
        db.session.commit()
        return restful_response("success", None, "Assessment deleted", 200)


class CarbonAssessmentResultsResource(Resource):
    @jwt_required()
    def get(self, assessment_id):
        user = current_user()
        if not user:
            return error("User not found", 404)
        assessment = db.session.get(CarbonAssessment, assessment_id)
        if not assessment or assessment.is_deleted:
            return error("Assessment not found", 404)
        if not can_access(assessment, user):
            return error("Not authorized to view these results", 403)
        if not assessment.result:
            return error("Results are not available for this assessment", 404)
        return restful_response(
            "success",
            assessment.result.to_dict(include_activities=True),
            "Results retrieved",
            200,
        )


class CarbonAssessmentReportResource(Resource):
    """Authenticated CSV export of a complete assessment."""

    @jwt_required()
    def get(self, assessment_id):
        user = current_user()
        if not user:
            return error("User not found", 404)
        assessment = db.session.get(CarbonAssessment, assessment_id)
        if not assessment or assessment.is_deleted:
            return error("Assessment not found", 404)
        if not can_access(assessment, user):
            return error("Not authorized to download this report", 403)
        if not assessment.result:
            return error("Results are not available for this assessment", 404)

        output = io.StringIO()
        writer = csv.writer(output)
        writer.writerow(["EcoVibe carbon footprint report"])
        writer.writerow(["Assessment ID", assessment.id])
        writer.writerow(["Subject", assessment.subject_name])
        writer.writerow(["Assessment type", assessment.assessment_type])
        writer.writerow(["Country", assessment.country])
        writer.writerow(["Reporting period", assessment.result.period_label])
        writer.writerow(["Status", assessment.status])
        writer.writerow(["Total kg CO2e", assessment.total_kg_co2e])
        writer.writerow(["Total tonnes CO2e", assessment.total_tonnes_co2e])
        writer.writerow(
            [
                "Methodology",
                assessment.result.methodology_version,
                assessment.result.engine_version,
            ]
        )
        writer.writerow([])

        writer.writerow(["Emissions by category (kg CO2e)"])
        for key, value in sorted(assessment.result.by_category.items()):
            writer.writerow([key, value])
        writer.writerow([])

        writer.writerow(["Emissions by GHG Protocol scope (kg CO2e)"])
        for key, value in sorted(assessment.result.by_scope.items()):
            writer.writerow([key, value])
        writer.writerow([])

        writer.writerow(["Emissions by greenhouse gas (kg CO2e)"])
        for key, value in sorted(assessment.result.by_gas.items()):
            writer.writerow([key, value])
        writer.writerow([])

        writer.writerow(
            [
                "Activity",
                "Category",
                "Type",
                "Quantity",
                "Unit",
                "Scope",
                "Emissions kg CO2e",
                "Factor value",
                "Factor unit",
                "Source organisation",
                "Source reference",
                "Publication year",
                "Calculation note",
            ]
        )
        for activity in assessment.activities:
            snapshot = activity.factor_snapshot or {}
            writer.writerow(
                [
                    activity.description or "",
                    activity.category,
                    activity.activity_type,
                    activity.quantity,
                    activity.unit,
                    activity.scope or "",
                    (
                        activity.emissions_kg_co2e
                        if activity.emissions_kg_co2e is not None
                        else ""
                    ),
                    snapshot.get("emission_value", ""),
                    snapshot.get("unit", ""),
                    snapshot.get("source_organization", ""),
                    snapshot.get("source_reference", ""),
                    snapshot.get("publication_year", ""),
                    activity.calculation_note or "",
                ]
            )
        writer.writerow([])

        writer.writerow(["Waste metrics", "Value"])
        for key, value in assessment.result.waste_metrics.items():
            writer.writerow([key, value if not isinstance(value, dict) else ""])
            if isinstance(value, dict):
                for sub_key, sub_value in value.items():
                    writer.writerow([f"  {sub_key}", sub_value])
        writer.writerow([])

        writer.writerow(
            ["Priority", "Category", "Recommendation", "Illustrative reduction kg"]
        )
        for recommendation in sorted(
            assessment.recommendations, key=lambda item: item.priority
        ):
            writer.writerow(
                [
                    recommendation.priority,
                    recommendation.category,
                    recommendation.title,
                    recommendation.estimated_reduction_kg,
                ]
            )

        filename = f"ecovibe-carbon-assessment-{assessment.id}.csv"
        logger.info(
            "Carbon CSV report downloaded: assessment_id=%s user_id=%s",
            assessment.id,
            user.id,
        )
        return Response(
            output.getvalue(),
            mimetype="text/csv; charset=utf-8",
            headers={
                "Content-Disposition": f'attachment; filename="{filename}"',
                "Cache-Control": "no-store",
                "X-Content-Type-Options": "nosniff",
            },
        )


class CarbonRecommendationsResource(Resource):
    @jwt_required()
    def get(self, assessment_id):
        user = current_user()
        if not user:
            return error("User not found", 404)
        assessment = db.session.get(CarbonAssessment, assessment_id)
        if not assessment or assessment.is_deleted:
            return error("Assessment not found", 404)
        if not can_access(assessment, user):
            return error("Not authorized to view these recommendations", 403)
        recommendations = sorted(
            assessment.recommendations, key=lambda item: item.priority
        )
        return restful_response(
            "success",
            [item.to_dict() for item in recommendations],
            "Recommendations retrieved",
            200,
        )


class CarbonCategoriesResource(Resource):
    @jwt_required()
    def get(self):
        return restful_response(
            "success",
            {
                "categories": CATEGORIES,
                "waste_methods": list(WASTE_METHODS),
                "assessment_types": list(ASSESSMENT_TYPES),
            },
            "Categories retrieved successfully",
            200,
        )


class CarbonEmissionFactorListResource(Resource):
    @jwt_required()
    def get(self):
        page, per_page = pagination_args()
        query = EmissionFactor.query.filter_by(
            approval_status=FactorApproval.APPROVED, is_active=True
        )
        category = request.args.get("category")
        if category:
            query = query.filter_by(category=category)
        country = request.args.get("country")
        if country:
            query = query.filter_by(country=country.upper())
        search = request.args.get("search", "").strip()
        if search:
            query = query.filter(EmissionFactor.name.ilike(f"%{search}%"))
        result = query.order_by(EmissionFactor.name).paginate(
            page=page, per_page=per_page, error_out=False
        )
        return restful_response(
            "success",
            {
                "emission_factors": [f.to_dict() for f in result.items],
                "pagination": {
                    "page": result.page,
                    "pages": result.pages,
                    "per_page": result.per_page,
                    "total": result.total,
                },
            },
            "Emission factors retrieved successfully",
            200,
        )


class AdminCarbonAssessmentListResource(Resource):
    @require_admin()
    def get(self, current_user):
        page, per_page = pagination_args()
        query = CarbonAssessment.query.filter_by(is_deleted=False)
        result = query.order_by(CarbonAssessment.created_at.desc()).paginate(
            page=page, per_page=per_page, error_out=False
        )
        return restful_response(
            "success",
            {
                "assessments": [a.to_dict() for a in result.items],
                "pagination": {
                    "page": result.page,
                    "pages": result.pages,
                    "per_page": result.per_page,
                    "total": result.total,
                },
            },
            "All assessments retrieved successfully",
            200,
        )


class AdminEmissionFactorListResource(Resource):
    @require_admin()
    def get(self, current_user):
        factors = EmissionFactor.query.order_by(EmissionFactor.name).all()
        return restful_response(
            "success", [f.to_dict() for f in factors], "Emission factors retrieved", 200
        )

    @require_admin()
    def post(self, current_user):
        data = request.get_json(silent=True) or {}
        errors = EmissionFactorService.validate_factor_data(data)
        if errors:
            return error("; ".join(errors), 400)
        try:
            effective_date = parse_date(data.get("effective_date"))
            expiry_date = parse_date(data.get("expiry_date"))
        except ValueError as exc:
            return error(str(exc), 400)
        factor = EmissionFactor(
            name=data["name"],
            category=data["category"],
            activity_type=data["activity_type"],
            treatment_method=data.get("treatment_method"),
            emission_value=data["emission_value"],
            unit=data["unit"],
            greenhouse_gas=data.get("greenhouse_gas", "CO2e"),
            co2e_conversion_basis=data["co2e_conversion_basis"],
            gwp_version=data.get("gwp_version"),
            geographic_applicability=data["geographic_applicability"],
            country=data.get("country"),
            source_organization=data["source_organization"],
            source_reference=data["source_reference"],
            publication_year=int(data["publication_year"]),
            effective_date=effective_date,
            expiry_date=expiry_date,
            methodology_version=data.get("methodology_version", "1.0"),
            approval_status=data.get("approval_status", FactorApproval.PENDING),
            is_active=data.get("is_active", True),
            notes=data.get("notes"),
            created_by=current_user.id,
        )
        db.session.add(factor)
        db.session.flush()
        audit(factor.id, "create", current_user.id, {"name": factor.name})
        db.session.commit()
        return restful_response(
            "success", factor.to_dict(), "Emission factor created", 201
        )


class AdminEmissionFactorResource(Resource):
    @require_admin()
    def put(self, factor_id, current_user):
        factor = db.session.get(EmissionFactor, factor_id)
        if not factor:
            return error("Emission factor not found", 404)
        data = request.get_json(silent=True) or {}
        changes = {}
        for field in UPDATABLE_FACTOR_FIELDS:
            if field not in data:
                continue
            value = data[field]
            if field == "approval_status" and value not in (
                FactorApproval.PENDING,
                FactorApproval.APPROVED,
                FactorApproval.REJECTED,
            ):
                return error("Invalid approval_status", 400)
            if field in ("effective_date", "expiry_date"):
                try:
                    value = parse_date(value)
                except ValueError as exc:
                    return error(str(exc), 400)
            changes[field] = value

        merged = {field: getattr(factor, field) for field in UPDATABLE_FACTOR_FIELDS}
        merged.update(changes)
        errors = EmissionFactorService.validate_factor_data(merged)
        if errors:
            return error("; ".join(errors), 400)

        if changes:
            for field, value in changes.items():
                setattr(factor, field, value)
            audit(
                factor.id,
                "update",
                current_user.id,
                {
                    key: value.isoformat() if isinstance(value, date) else value
                    for key, value in changes.items()
                },
            )
            db.session.commit()
        return restful_response(
            "success", factor.to_dict(), "Emission factor updated", 200
        )

    @require_admin()
    def delete(self, factor_id, current_user):
        factor = db.session.get(EmissionFactor, factor_id)
        if not factor:
            return error("Emission factor not found", 404)
        factor.is_active = False
        audit(factor.id, "deactivate", current_user.id, {"is_active": False})
        db.session.commit()
        return restful_response("success", None, "Emission factor deactivated", 200)


class AdminEmissionFactorApprovalResource(Resource):
    @require_admin()
    def post(self, factor_id, current_user):
        factor = db.session.get(EmissionFactor, factor_id)
        if not factor:
            return error("Emission factor not found", 404)
        factor.approval_status = FactorApproval.APPROVED
        audit(factor.id, "approve", current_user.id, {"approval_status": "approved"})
        db.session.commit()
        return restful_response(
            "success", factor.to_dict(), "Emission factor approved", 200
        )


api.add_resource(CarbonCalculationResource, "/carbon/calculate")
api.add_resource(CarbonAssessmentListResource, "/carbon/assessments")
api.add_resource(CarbonAssessmentResource, "/carbon/assessments/<int:assessment_id>")
api.add_resource(
    CarbonAssessmentResultsResource, "/carbon/assessments/<int:assessment_id>/results"
)
api.add_resource(
    CarbonAssessmentReportResource, "/carbon/assessments/<int:assessment_id>/report.csv"
)
api.add_resource(
    CarbonRecommendationsResource, "/carbon/recommendations/<int:assessment_id>"
)
api.add_resource(CarbonCategoriesResource, "/carbon/categories")
api.add_resource(CarbonEmissionFactorListResource, "/carbon/emission-factors")
api.add_resource(AdminCarbonAssessmentListResource, "/admin/carbon/assessments")
api.add_resource(AdminEmissionFactorListResource, "/admin/carbon/emission-factors")
api.add_resource(
    AdminEmissionFactorResource, "/admin/carbon/emission-factors/<int:factor_id>"
)
api.add_resource(
    AdminEmissionFactorApprovalResource,
    "/admin/carbon/emission-factors/<int:factor_id>/approve",
)

__all__ = ["carbon_bp", "Role"]
