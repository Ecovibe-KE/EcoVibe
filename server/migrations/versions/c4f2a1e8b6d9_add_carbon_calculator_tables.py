"""add carbon calculator tables

Revision ID: c4f2a1e8b6d9
Revises: 44336df75e28
Create Date: 2026-11-28

Additive migration. Downgrade drops only the new carbon tables and preserves
all pre-existing EcoVibe data.
"""

from alembic import op
import sqlalchemy as sa


revision = "c4f2a1e8b6d9"
down_revision = "44336df75e28"
branch_labels = None
depends_on = None


def upgrade():
    op.create_table(
        "emission_factors",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("name", sa.String(length=255), nullable=False),
        sa.Column("category", sa.String(length=80), nullable=False),
        sa.Column("activity_type", sa.String(length=120), nullable=False),
        sa.Column("treatment_method", sa.String(length=60), nullable=True),
        sa.Column("emission_value", sa.Numeric(precision=18, scale=6), nullable=False),
        sa.Column("unit", sa.String(length=40), nullable=False),
        sa.Column("greenhouse_gas", sa.String(length=40), nullable=False),
        sa.Column("co2e_conversion_basis", sa.String(length=120), nullable=False),
        sa.Column("gwp_version", sa.String(length=40), nullable=True),
        sa.Column("geographic_applicability", sa.String(length=120), nullable=False),
        sa.Column("country", sa.String(length=2), nullable=True),
        sa.Column("source_organization", sa.String(length=255), nullable=False),
        sa.Column("source_reference", sa.String(length=500), nullable=False),
        sa.Column("publication_year", sa.Integer(), nullable=False),
        sa.Column("effective_date", sa.Date(), nullable=True),
        sa.Column("expiry_date", sa.Date(), nullable=True),
        sa.Column("methodology_version", sa.String(length=80), nullable=False),
        sa.Column("approval_status", sa.String(length=20), nullable=False),
        sa.Column("is_active", sa.Boolean(), nullable=False),
        sa.Column("notes", sa.Text(), nullable=True),
        sa.Column("created_by", sa.Integer(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["created_by"], ["users.id"], ondelete="SET NULL"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(
        op.f("ix_emission_factors_category"),
        "emission_factors",
        ["category"],
        unique=False,
    )
    op.create_index(
        op.f("ix_emission_factors_activity_type"),
        "emission_factors",
        ["activity_type"],
        unique=False,
    )
    op.create_index(
        op.f("ix_emission_factors_country"),
        "emission_factors",
        ["country"],
        unique=False,
    )
    op.create_index(
        "ix_emission_factor_lookup",
        "emission_factors",
        ["category", "activity_type", "unit"],
        unique=False,
    )
    op.create_index(
        op.f("ix_emission_factors_approval_status"),
        "emission_factors",
        ["approval_status"],
        unique=False,
    )

    op.create_table(
        "emission_factor_audits",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("factor_id", sa.Integer(), nullable=False),
        sa.Column("action", sa.String(length=30), nullable=False),
        sa.Column("changes", sa.JSON(), nullable=False),
        sa.Column("changed_by", sa.Integer(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["changed_by"], ["users.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(
            ["factor_id"], ["emission_factors.id"], ondelete="CASCADE"
        ),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(
        op.f("ix_emission_factor_audits_factor_id"),
        "emission_factor_audits",
        ["factor_id"],
        unique=False,
    )

    op.create_table(
        "carbon_assessments",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("owner_id", sa.Integer(), nullable=False),
        sa.Column("assessment_type", sa.String(length=30), nullable=False),
        sa.Column("subject_name", sa.String(length=255), nullable=False),
        sa.Column("country", sa.String(length=2), nullable=False),
        sa.Column("county", sa.String(length=120), nullable=True),
        sa.Column("industry", sa.String(length=120), nullable=True),
        sa.Column("organization_name", sa.String(length=255), nullable=True),
        sa.Column("organization_size", sa.String(length=60), nullable=True),
        sa.Column("start_date", sa.Date(), nullable=True),
        sa.Column("end_date", sa.Date(), nullable=True),
        sa.Column("reporting_period", sa.String(length=60), nullable=True),
        sa.Column("status", sa.String(length=20), nullable=False),
        sa.Column("methodology_version", sa.String(length=80), nullable=True),
        sa.Column("engine_version", sa.String(length=40), nullable=True),
        sa.Column("total_kg_co2e", sa.Numeric(precision=18, scale=6), nullable=True),
        sa.Column(
            "total_tonnes_co2e", sa.Numeric(precision=18, scale=6), nullable=True
        ),
        sa.Column("is_deleted", sa.Boolean(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["owner_id"], ["users.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(
        op.f("ix_carbon_assessments_owner_id"),
        "carbon_assessments",
        ["owner_id"],
        unique=False,
    )
    op.create_index(
        op.f("ix_carbon_assessments_status"),
        "carbon_assessments",
        ["status"],
        unique=False,
    )

    op.create_table(
        "carbon_activities",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("assessment_id", sa.Integer(), nullable=False),
        sa.Column("category", sa.String(length=80), nullable=False),
        sa.Column("activity_type", sa.String(length=120), nullable=False),
        sa.Column("description", sa.String(length=255), nullable=True),
        sa.Column("quantity", sa.Numeric(precision=18, scale=6), nullable=False),
        sa.Column("unit", sa.String(length=40), nullable=False),
        sa.Column("raw_data", sa.JSON(), nullable=False),
        sa.Column("factor_id", sa.Integer(), nullable=True),
        sa.Column("factor_snapshot", sa.JSON(), nullable=True),
        sa.Column("scope", sa.String(length=20), nullable=True),
        sa.Column(
            "emissions_kg_co2e", sa.Numeric(precision=18, scale=6), nullable=True
        ),
        sa.Column("calculation_note", sa.Text(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(
            ["assessment_id"], ["carbon_assessments.id"], ondelete="CASCADE"
        ),
        sa.ForeignKeyConstraint(
            ["factor_id"], ["emission_factors.id"], ondelete="SET NULL"
        ),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(
        op.f("ix_carbon_activities_assessment_id"),
        "carbon_activities",
        ["assessment_id"],
        unique=False,
    )
    op.create_index(
        op.f("ix_carbon_activities_category"),
        "carbon_activities",
        ["category"],
        unique=False,
    )

    op.create_table(
        "carbon_results",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("assessment_id", sa.Integer(), nullable=False),
        sa.Column("total_kg_co2e", sa.Numeric(precision=18, scale=6), nullable=False),
        sa.Column(
            "total_tonnes_co2e", sa.Numeric(precision=18, scale=6), nullable=False
        ),
        sa.Column("by_category", sa.JSON(), nullable=False),
        sa.Column("by_gas", sa.JSON(), nullable=False),
        sa.Column("by_scope", sa.JSON(), nullable=False),
        sa.Column("hotspots", sa.JSON(), nullable=False),
        sa.Column("waste_metrics", sa.JSON(), nullable=False),
        sa.Column("period_label", sa.String(length=120), nullable=True),
        sa.Column("status", sa.String(length=20), nullable=False),
        sa.Column("methodology_version", sa.String(length=80), nullable=False),
        sa.Column("engine_version", sa.String(length=40), nullable=False),
        sa.Column("calculated_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(
            ["assessment_id"], ["carbon_assessments.id"], ondelete="CASCADE"
        ),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("assessment_id"),
    )

    op.create_table(
        "carbon_recommendations",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("assessment_id", sa.Integer(), nullable=False),
        sa.Column("category", sa.String(length=80), nullable=False),
        sa.Column("title", sa.String(length=255), nullable=False),
        sa.Column("description", sa.Text(), nullable=False),
        sa.Column("priority", sa.Integer(), nullable=False),
        sa.Column(
            "estimated_reduction_kg", sa.Numeric(precision=18, scale=6), nullable=True
        ),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(
            ["assessment_id"], ["carbon_assessments.id"], ondelete="CASCADE"
        ),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(
        op.f("ix_carbon_recommendations_assessment_id"),
        "carbon_recommendations",
        ["assessment_id"],
        unique=False,
    )


def downgrade():
    op.drop_index(
        op.f("ix_carbon_recommendations_assessment_id"),
        table_name="carbon_recommendations",
    )
    op.drop_table("carbon_recommendations")
    op.drop_table("carbon_results")
    op.drop_index(op.f("ix_carbon_activities_category"), table_name="carbon_activities")
    op.drop_index(
        op.f("ix_carbon_activities_assessment_id"), table_name="carbon_activities"
    )
    op.drop_table("carbon_activities")
    op.drop_index(op.f("ix_carbon_assessments_status"), table_name="carbon_assessments")
    op.drop_index(
        op.f("ix_carbon_assessments_owner_id"), table_name="carbon_assessments"
    )
    op.drop_table("carbon_assessments")
    op.drop_index(
        op.f("ix_emission_factor_audits_factor_id"), table_name="emission_factor_audits"
    )
    op.drop_table("emission_factor_audits")
    op.drop_index("ix_emission_factor_lookup", table_name="emission_factors")
    op.drop_index(
        op.f("ix_emission_factors_approval_status"), table_name="emission_factors"
    )
    op.drop_index(op.f("ix_emission_factors_country"), table_name="emission_factors")
    op.drop_index(
        op.f("ix_emission_factors_activity_type"), table_name="emission_factors"
    )
    op.drop_index(op.f("ix_emission_factors_category"), table_name="emission_factors")
    op.drop_table("emission_factors")
