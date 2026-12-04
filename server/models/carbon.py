"""Carbon accounting models.

All emission factors are administrator-managed database records. Calculated
activities store an immutable snapshot of the factor used so historical
results remain reproducible after factors are updated.
"""

from datetime import datetime, timezone

from . import db


def _utcnow():
    return datetime.now(timezone.utc)


class FactorApproval:
    PENDING = "pending"
    APPROVED = "approved"
    REJECTED = "rejected"


class AssessmentStatus:
    DRAFT = "draft"
    COMPLETED = "completed"
    PARTIAL = "partial"


class EmissionFactor(db.Model):
    __tablename__ = "emission_factors"

    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(255), nullable=False)
    category = db.Column(db.String(80), nullable=False, index=True)
    activity_type = db.Column(db.String(120), nullable=False, index=True)
    treatment_method = db.Column(db.String(60), nullable=True)
    emission_value = db.Column(db.Numeric(18, 6), nullable=False)
    unit = db.Column(db.String(40), nullable=False)
    greenhouse_gas = db.Column(db.String(40), nullable=False, default="CO2e")
    co2e_conversion_basis = db.Column(db.String(120), nullable=False)
    gwp_version = db.Column(db.String(40), nullable=True)
    geographic_applicability = db.Column(db.String(120), nullable=False)
    country = db.Column(db.String(2), nullable=True, index=True)
    source_organization = db.Column(db.String(255), nullable=False)
    source_reference = db.Column(db.String(500), nullable=False)
    publication_year = db.Column(db.Integer, nullable=False)
    effective_date = db.Column(db.Date, nullable=True)
    expiry_date = db.Column(db.Date, nullable=True)
    methodology_version = db.Column(db.String(80), nullable=False, default="1.0")
    approval_status = db.Column(
        db.String(20), nullable=False, default=FactorApproval.PENDING, index=True
    )
    is_active = db.Column(db.Boolean, nullable=False, default=True)
    notes = db.Column(db.Text, nullable=True)
    created_by = db.Column(
        db.Integer, db.ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )
    created_at = db.Column(db.DateTime(timezone=True), nullable=False, default=_utcnow)
    updated_at = db.Column(
        db.DateTime(timezone=True), nullable=False, default=_utcnow, onupdate=_utcnow
    )

    creator = db.relationship("User", foreign_keys=[created_by])

    __table_args__ = (
        db.Index("ix_emission_factor_lookup", "category", "activity_type", "unit"),
    )

    @staticmethod
    def validate_non_negative(value):
        if value is None or float(value) < 0:
            raise ValueError("Emission factor value must be zero or positive")

    def to_dict(self):
        return {
            "id": self.id,
            "name": self.name,
            "category": self.category,
            "activity_type": self.activity_type,
            "treatment_method": self.treatment_method,
            "emission_value": float(self.emission_value),
            "unit": self.unit,
            "greenhouse_gas": self.greenhouse_gas,
            "co2e_conversion_basis": self.co2e_conversion_basis,
            "gwp_version": self.gwp_version,
            "geographic_applicability": self.geographic_applicability,
            "country": self.country,
            "source_organization": self.source_organization,
            "source_reference": self.source_reference,
            "publication_year": self.publication_year,
            "effective_date": (
                self.effective_date.isoformat() if self.effective_date else None
            ),
            "expiry_date": self.expiry_date.isoformat() if self.expiry_date else None,
            "methodology_version": self.methodology_version,
            "approval_status": self.approval_status,
            "is_active": self.is_active,
            "notes": self.notes,
            "created_by": self.created_by,
            "created_at": self.created_at.isoformat() if self.created_at else None,
            "updated_at": self.updated_at.isoformat() if self.updated_at else None,
        }


class EmissionFactorAudit(db.Model):
    __tablename__ = "emission_factor_audits"

    id = db.Column(db.Integer, primary_key=True)
    factor_id = db.Column(
        db.Integer,
        db.ForeignKey("emission_factors.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    action = db.Column(db.String(30), nullable=False)
    changes = db.Column(db.JSON, nullable=False, default=dict)
    changed_by = db.Column(
        db.Integer, db.ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )
    created_at = db.Column(db.DateTime(timezone=True), nullable=False, default=_utcnow)

    factor = db.relationship("EmissionFactor", backref="audits")
    editor = db.relationship("User", foreign_keys=[changed_by])

    def to_dict(self):
        return {
            "id": self.id,
            "factor_id": self.factor_id,
            "action": self.action,
            "changes": self.changes,
            "changed_by": self.changed_by,
            "created_at": self.created_at.isoformat() if self.created_at else None,
        }


class CarbonAssessment(db.Model):
    __tablename__ = "carbon_assessments"

    id = db.Column(db.Integer, primary_key=True)
    owner_id = db.Column(
        db.Integer,
        db.ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    assessment_type = db.Column(db.String(30), nullable=False)
    subject_name = db.Column(db.String(255), nullable=False)
    country = db.Column(db.String(2), nullable=False, default="KE")
    county = db.Column(db.String(120), nullable=True)
    industry = db.Column(db.String(120), nullable=True)
    organization_name = db.Column(db.String(255), nullable=True)
    organization_size = db.Column(db.String(60), nullable=True)
    start_date = db.Column(db.Date, nullable=True)
    end_date = db.Column(db.Date, nullable=True)
    reporting_period = db.Column(db.String(60), nullable=True)
    status = db.Column(
        db.String(20), nullable=False, default=AssessmentStatus.DRAFT, index=True
    )
    methodology_version = db.Column(db.String(80), nullable=True)
    engine_version = db.Column(db.String(40), nullable=True)
    total_kg_co2e = db.Column(db.Numeric(18, 6), nullable=True)
    total_tonnes_co2e = db.Column(db.Numeric(18, 6), nullable=True)
    is_deleted = db.Column(db.Boolean, nullable=False, default=False)
    created_at = db.Column(db.DateTime(timezone=True), nullable=False, default=_utcnow)
    updated_at = db.Column(
        db.DateTime(timezone=True), nullable=False, default=_utcnow, onupdate=_utcnow
    )

    owner = db.relationship("User", foreign_keys=[owner_id])
    activities = db.relationship(
        "CarbonActivity",
        backref="assessment",
        cascade="all, delete-orphan",
        passive_deletes=True,
    )
    result = db.relationship(
        "CarbonResult",
        uselist=False,
        backref="assessment",
        cascade="all, delete-orphan",
    )
    recommendations = db.relationship(
        "CarbonRecommendation", backref="assessment", cascade="all, delete-orphan"
    )

    def to_dict(self, include_activities=False):
        data = {
            "id": self.id,
            "owner_id": self.owner_id,
            "assessment_type": self.assessment_type,
            "subject_name": self.subject_name,
            "country": self.country,
            "county": self.county,
            "industry": self.industry,
            "organization_name": self.organization_name,
            "organization_size": self.organization_size,
            "start_date": self.start_date.isoformat() if self.start_date else None,
            "end_date": self.end_date.isoformat() if self.end_date else None,
            "reporting_period": self.reporting_period,
            "status": self.status,
            "methodology_version": self.methodology_version,
            "engine_version": self.engine_version,
            "total_kg_co2e": (
                float(self.total_kg_co2e) if self.total_kg_co2e is not None else None
            ),
            "total_tonnes_co2e": (
                float(self.total_tonnes_co2e)
                if self.total_tonnes_co2e is not None
                else None
            ),
            "created_at": self.created_at.isoformat() if self.created_at else None,
            "updated_at": self.updated_at.isoformat() if self.updated_at else None,
        }
        if include_activities:
            data["activities"] = [a.to_dict() for a in self.activities]
        return data


class CarbonActivity(db.Model):
    __tablename__ = "carbon_activities"

    id = db.Column(db.Integer, primary_key=True)
    assessment_id = db.Column(
        db.Integer,
        db.ForeignKey("carbon_assessments.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    category = db.Column(db.String(80), nullable=False, index=True)
    activity_type = db.Column(db.String(120), nullable=False)
    description = db.Column(db.String(255), nullable=True)
    quantity = db.Column(db.Numeric(18, 6), nullable=False)
    unit = db.Column(db.String(40), nullable=False)
    raw_data = db.Column(db.JSON, nullable=False, default=dict)
    factor_id = db.Column(
        db.Integer,
        db.ForeignKey("emission_factors.id", ondelete="SET NULL"),
        nullable=True,
    )
    factor_snapshot = db.Column(db.JSON, nullable=True)
    scope = db.Column(db.String(20), nullable=True)
    emissions_kg_co2e = db.Column(db.Numeric(18, 6), nullable=True)
    calculation_note = db.Column(db.Text, nullable=True)
    created_at = db.Column(db.DateTime(timezone=True), nullable=False, default=_utcnow)

    factor = db.relationship("EmissionFactor")

    def to_dict(self):
        return {
            "id": self.id,
            "assessment_id": self.assessment_id,
            "category": self.category,
            "activity_type": self.activity_type,
            "description": self.description,
            "quantity": float(self.quantity),
            "unit": self.unit,
            "raw_data": self.raw_data,
            "factor_id": self.factor_id,
            "factor_snapshot": self.factor_snapshot,
            "scope": self.scope,
            "emissions_kg_co2e": (
                float(self.emissions_kg_co2e)
                if self.emissions_kg_co2e is not None
                else None
            ),
            "calculation_note": self.calculation_note,
            "created_at": self.created_at.isoformat() if self.created_at else None,
        }


class CarbonResult(db.Model):
    __tablename__ = "carbon_results"

    id = db.Column(db.Integer, primary_key=True)
    assessment_id = db.Column(
        db.Integer,
        db.ForeignKey("carbon_assessments.id", ondelete="CASCADE"),
        nullable=False,
        unique=True,
    )
    total_kg_co2e = db.Column(db.Numeric(18, 6), nullable=False)
    total_tonnes_co2e = db.Column(db.Numeric(18, 6), nullable=False)
    by_category = db.Column(db.JSON, nullable=False, default=dict)
    by_gas = db.Column(db.JSON, nullable=False, default=dict)
    by_scope = db.Column(db.JSON, nullable=False, default=dict)
    hotspots = db.Column(db.JSON, nullable=False, default=list)
    waste_metrics = db.Column(db.JSON, nullable=False, default=dict)
    period_label = db.Column(db.String(120), nullable=True)
    status = db.Column(
        db.String(20), nullable=False, default=AssessmentStatus.COMPLETED
    )
    methodology_version = db.Column(db.String(80), nullable=False)
    engine_version = db.Column(db.String(40), nullable=False)
    calculated_at = db.Column(
        db.DateTime(timezone=True), nullable=False, default=_utcnow
    )

    def to_dict(self, include_activities=False):
        data = {
            "id": self.id,
            "assessment_id": self.assessment_id,
            "total_kg_co2e": float(self.total_kg_co2e),
            "total_tonnes_co2e": float(self.total_tonnes_co2e),
            "by_category": self.by_category,
            "by_gas": self.by_gas,
            "by_scope": self.by_scope,
            "hotspots": self.hotspots,
            "waste_metrics": self.waste_metrics,
            "period_label": self.period_label,
            "status": self.status,
            "methodology_version": self.methodology_version,
            "engine_version": self.engine_version,
            "calculated_at": (
                self.calculated_at.isoformat() if self.calculated_at else None
            ),
        }
        if include_activities:
            data["activities"] = [a.to_dict() for a in self.assessment.activities]
        return data


class CarbonRecommendation(db.Model):
    __tablename__ = "carbon_recommendations"

    id = db.Column(db.Integer, primary_key=True)
    assessment_id = db.Column(
        db.Integer,
        db.ForeignKey("carbon_assessments.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    category = db.Column(db.String(80), nullable=False)
    title = db.Column(db.String(255), nullable=False)
    description = db.Column(db.Text, nullable=False)
    priority = db.Column(db.Integer, nullable=False, default=0)
    estimated_reduction_kg = db.Column(db.Numeric(18, 6), nullable=True)
    created_at = db.Column(db.DateTime(timezone=True), nullable=False, default=_utcnow)

    def to_dict(self):
        return {
            "id": self.id,
            "assessment_id": self.assessment_id,
            "category": self.category,
            "title": self.title,
            "description": self.description,
            "priority": self.priority,
            "estimated_reduction_kg": (
                float(self.estimated_reduction_kg)
                if self.estimated_reduction_kg is not None
                else None
            ),
            "created_at": self.created_at.isoformat() if self.created_at else None,
        }
