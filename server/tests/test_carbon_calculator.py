"""Tests for the carbon calculator engine, factor governance and API."""

from datetime import date
from itertools import count

import pytest
from flask_jwt_extended import create_access_token

from models.carbon import (
    AssessmentStatus,
    CarbonAssessment,
    EmissionFactor,
    EmissionFactorAudit,
    FactorApproval,
)
from models.user import AccountStatus, Role, User
from services.carbon import (
    CarbonCalculator,
    EmissionFactorService,
    MissingFactorError,
    UnitConversionError,
    normalize_quantity,
)
from services.carbon.scope import classify_scope
from services.carbon.units import canonical_unit


def make_factor(db, **overrides):
    defaults = dict(
        name="Test factor",
        category="energy",
        activity_type="electricity",
        treatment_method=None,
        emission_value=0.5,
        unit="kWh",
        greenhouse_gas="CO2e",
        co2e_conversion_basis="IPCC AR5 GWP100",
        gwp_version="IPCC AR5",
        geographic_applicability="Test geography",
        country="GB",
        source_organization="Test authority",
        source_reference="Test reference v1",
        publication_year=2024,
        effective_date=date(2024, 1, 1),
        expiry_date=None,
        methodology_version="Test v1",
        approval_status=FactorApproval.APPROVED,
        is_active=True,
    )
    defaults.update(overrides)
    factor = EmissionFactor(**defaults)
    db.add(factor)
    db.commit()
    return factor


_phone_numbers = count(0)


def make_user(db, email, role):
    user = User(
        full_name="Carbon Test User",
        email=email,
        phone_number=f"+2547{next(_phone_numbers):08d}",
        role=role,
        industry="Test Industry",
        account_status=AccountStatus.ACTIVE,
    )
    user.set_password("TestPass123")
    db.add(user)
    db.commit()
    return user


def auth_header(user):
    return {"Authorization": f"Bearer {create_access_token(identity=str(user.id))}"}


class TestUnitConversion:
    def test_canonical_units(self):
        assert canonical_unit("kilograms") == "kg"
        assert canonical_unit("MWH") == "mwh"
        assert canonical_unit("litres") == "litre"

    def test_physical_conversions(self):
        assert normalize_quantity(1, "tonne", "kg") == pytest.approx(1000)
        assert normalize_quantity(1000, "kg", "tonne") == pytest.approx(1)
        assert normalize_quantity(1, "MWh", "kWh") == pytest.approx(1000)
        assert normalize_quantity(1000, "litre", "m3") == pytest.approx(1)

    def test_incompatible_units_rejected(self):
        with pytest.raises(UnitConversionError):
            normalize_quantity(10, "litre", "kWh")

    def test_negative_and_invalid_quantities_rejected(self):
        with pytest.raises(UnitConversionError):
            normalize_quantity(-1, "kg", "kg")
        with pytest.raises(UnitConversionError):
            normalize_quantity("abc", "kg", "kg")


class TestFactorResolution:
    def test_exact_country_factor_preferred(self, session):
        fallback = make_factor(session)
        local = make_factor(
            session,
            name="Local factor",
            country="KE",
            geographic_applicability="Kenya",
            emission_value=0.05,
        )
        resolved = EmissionFactorService.resolve("energy", "electricity", country="KE")
        assert resolved.id == local.id
        assert resolved.id != fallback.id

    def test_pending_and_expired_factors_ignored(self, session):
        make_factor(session, approval_status=FactorApproval.PENDING)
        make_factor(session, name="Expired", expiry_date=date(2020, 1, 1))
        with pytest.raises(MissingFactorError):
            EmissionFactorService.resolve("energy", "electricity")

    def test_treatment_specific_factor_selected(self, session):
        generic = make_factor(session)
        landfill = make_factor(
            session,
            name="Landfill factor",
            category="waste",
            activity_type="organic",
            treatment_method="landfill",
            emission_value=700,
            unit="tonne",
        )
        resolved = EmissionFactorService.resolve(
            "waste", "organic", treatment_method="landfill"
        )
        assert resolved.id == landfill.id
        assert resolved.id != generic.id

    def test_snapshot_contains_provenance(self, session):
        factor = make_factor(session)
        snapshot = EmissionFactorService.snapshot(factor)
        assert snapshot["id"] == factor.id
        assert snapshot["source_reference"] == "Test reference v1"
        assert snapshot["co2e_conversion_basis"] == "IPCC AR5 GWP100"
        assert snapshot["emission_value"] == 0.5


class TestCalculationEngine:
    def test_electricity_calculation_uses_factor_and_records_provenance(self, session):
        factor = make_factor(session, emission_value=0.04927, greenhouse_gas="CO2")
        payload = {
            "assessment_type": "personal",
            "subject_name": "Test household",
            "country": "KE",
            "activities": [
                {
                    "category": "energy",
                    "activity_type": "electricity",
                    "quantity": 1000,
                    "unit": "kWh",
                }
            ],
        }
        result = CarbonCalculator().calculate(payload)
        assert result["status"] == AssessmentStatus.COMPLETED
        assert result["totals"]["kg_co2e"] == pytest.approx(49.27)
        assert result["totals"]["tonnes_co2e"] == pytest.approx(0.04927)
        assert result["by_category"]["energy"] == pytest.approx(49.27)
        assert result["by_gas"]["CO2"] == pytest.approx(49.27)
        assert result["activities"][0]["factor_snapshot"]["id"] == factor.id
        assert result["warnings"] == []

    def test_decimal_conversion_and_scope_classification(self, session):
        make_factor(
            session,
            name="Diesel per litre",
            category="energy",
            activity_type="diesel",
            unit="litre",
            emission_value=2.51279,
        )
        payload = {
            "assessment_type": "business",
            "subject_name": "Test company",
            "country": "KE",
            "activities": [
                {
                    "category": "energy",
                    "activity_type": "diesel",
                    "quantity": 0.1,
                    "unit": "m3",
                }
            ],
        }
        result = CarbonCalculator().calculate(payload)
        assert result["totals"]["kg_co2e"] == pytest.approx(251.279)
        assert result["activities"][0]["quantity"] == pytest.approx(100)
        assert result["by_scope"]["scope1"] == pytest.approx(251.279)
        assert classify_scope("energy", "electricity", "business") == "scope2"
        assert classify_scope("energy", "electricity", "personal") is None

    def test_missing_factor_is_reported_not_estimated(self, session):
        result = CarbonCalculator().calculate(
            {
                "subject_name": "Missing factors",
                "activities": [
                    {
                        "category": "agriculture",
                        "activity_type": "fertilizer",
                        "quantity": 10,
                        "unit": "kg",
                    }
                ],
            }
        )
        assert result["status"] == AssessmentStatus.PARTIAL
        assert result["totals"]["kg_co2e"] == 0
        assert result["activities"][0]["emissions_kg_co2e"] is None
        assert "No approved emission factor" in result["warnings"][0]
        assert result["recommendations"] == []

    def test_waste_metrics_and_treatment_selection(self, session):
        make_factor(
            session,
            name="Organic landfill",
            category="waste",
            activity_type="organic",
            treatment_method="landfill",
            unit="tonne",
            emission_value=700,
        )
        make_factor(
            session,
            name="Plastic recycling",
            category="waste",
            activity_type="plastic",
            treatment_method="recycling",
            unit="tonne",
            emission_value=6.41061,
        )
        result = CarbonCalculator().calculate(
            {
                "subject_name": "Waste test",
                "activities": [
                    {
                        "category": "waste",
                        "activity_type": "organic",
                        "waste_method": "landfill",
                        "quantity": 1000,
                        "unit": "kg",
                    },
                    {
                        "category": "waste",
                        "activity_type": "plastic",
                        "waste_method": "recycling",
                        "quantity": 1000,
                        "unit": "kg",
                    },
                ],
            }
        )
        assert result["totals"]["kg_co2e"] == pytest.approx(706.41061)
        assert result["waste_metrics"]["total_waste_tonnes"] == pytest.approx(2)
        assert result["waste_metrics"]["recycling_rate_percent"] == pytest.approx(50)
        assert result["waste_metrics"]["waste_recovery_rate_percent"] == pytest.approx(
            50
        )

    def test_transport_fuel_method_prevents_double_counting(self, session):
        make_factor(
            session, activity_type="diesel", unit="litre", emission_value=2.51279
        )
        result = CarbonCalculator().calculate(
            {
                "subject_name": "Transport test",
                "activities": [
                    {
                        "category": "transport",
                        "activity_type": "private_vehicle",
                        "fuel_type": "diesel",
                        "fuel_litres": 10,
                        "distance_km": 100,
                    }
                ],
            }
        )
        assert result["totals"]["kg_co2e"] == pytest.approx(25.1279)
        assert "double counting" in result["activities"][0]["calculation_note"]

    def test_spend_based_input_requires_configured_factor(self, session):
        result = CarbonCalculator().calculate(
            {
                "subject_name": "Spend test",
                "activities": [
                    {
                        "category": "operations",
                        "activity_type": "purchased_materials",
                        "quantity": 1000,
                        "unit": "KES",
                    }
                ],
            }
        )
        assert result["totals"]["kg_co2e"] == 0
        assert "monetary" in result["warnings"][0]

    def test_recommendations_are_result_driven(self, session):
        make_factor(session)
        result = CarbonCalculator().calculate(
            {
                "subject_name": "Recommendation test",
                "activities": [
                    {
                        "category": "energy",
                        "activity_type": "electricity",
                        "quantity": 1000,
                        "unit": "kWh",
                    }
                ],
            }
        )
        assert result["recommendations"][0]["category"] == "energy"
        assert result["recommendations"][0]["priority"] == 1
        assert (
            "illustrative planning estimate"
            in result["recommendations"][0]["description"]
        )

    def test_reproducibility_from_snapshots_after_factor_change(self, session):
        user = make_user(session, "reproduce@example.com", Role.CLIENT)
        factor = make_factor(session)
        payload = {
            "subject_name": "Reproducibility test",
            "activities": [
                {
                    "category": "energy",
                    "activity_type": "electricity",
                    "quantity": 100,
                    "unit": "kWh",
                }
            ],
        }
        result = CarbonCalculator().calculate(payload)
        assessment = CarbonCalculator().persist(payload, result, user.id)
        session.add(assessment)
        session.commit()
        original = CarbonCalculator().reproduce(assessment)

        factor.emission_value = 5
        factor.source_reference = "Revised reference"
        session.commit()

        reproduced = CarbonCalculator().reproduce(assessment)
        assert reproduced == original
        assert reproduced["total_kg_co2e"] == pytest.approx(50)
        assert (
            assessment.activities[0].factor_snapshot["source_reference"]
            == "Test reference v1"
        )


class TestCarbonAPI:
    def test_calculate_requires_authentication(self, client, session):
        response = client.post("/api/carbon/calculate", json={})
        assert response.status_code == 401

    def test_calculate_and_save_assessment(self, client, session):
        make_factor(session)
        user = make_user(session, "carbon-owner@example.com", Role.CLIENT)
        payload = {
            "save": True,
            "assessment_type": "personal",
            "subject_name": "My home",
            "country": "KE",
            "activities": [
                {
                    "category": "energy",
                    "activity_type": "electricity",
                    "quantity": 100,
                    "unit": "kWh",
                }
            ],
        }
        response = client.post(
            "/api/carbon/calculate", json=payload, headers=auth_header(user)
        )
        assert response.status_code == 200, response.get_json()
        body = response.get_json()
        assert body["status"] == "success"
        assert body["data"]["results"]["totals"]["kg_co2e"] == pytest.approx(50)
        assert body["data"]["assessment"]["owner_id"] == user.id
        assert CarbonAssessment.query.count() == 1

    def test_authenticated_csv_report_scopes_access_and_includes_provenance(
        self, client, session
    ):
        make_factor(session)
        owner = make_user(session, "report-owner@example.com", Role.CLIENT)
        other = make_user(session, "report-other@example.com", Role.CLIENT)
        created = client.post(
            "/api/carbon/assessments",
            json={
                "assessment_type": "personal",
                "subject_name": "Report test",
                "activities": [
                    {
                        "category": "energy",
                        "activity_type": "electricity",
                        "quantity": 100,
                        "unit": "kWh",
                    }
                ],
            },
            headers=auth_header(owner),
        )
        assert created.status_code == 201, created.get_json()
        assessment_id = created.get_json()["data"]["assessment"]["id"]
        url = f"/api/carbon/assessments/{assessment_id}/report.csv"

        assert client.get(url).status_code == 401
        assert client.get(url, headers=auth_header(other)).status_code == 403

        response = client.get(url, headers=auth_header(owner))
        assert response.status_code == 200
        assert response.headers["Content-Type"].startswith("text/csv")
        assert "attachment" in response.headers["Content-Disposition"]
        assert response.headers["Cache-Control"] == "no-store"
        body = response.get_data(as_text=True)
        assert "Report test" in body
        assert "Test reference v1" in body
        assert "Factor value" in body

    def test_owner_cannot_access_another_users_assessment(self, client, session):
        owner = make_user(session, "owner@example.com", Role.CLIENT)
        other = make_user(session, "other@example.com", Role.CLIENT)
        admin = make_user(session, "carbon-admin@example.com", Role.ADMIN)
        assessment = CarbonAssessment(
            owner_id=owner.id,
            assessment_type="personal",
            subject_name="Private footprint",
            country="KE",
            status=AssessmentStatus.COMPLETED,
        )
        session.add(assessment)
        session.commit()

        assert (
            client.get(
                f"/api/carbon/assessments/{assessment.id}", headers=auth_header(other)
            ).status_code
            == 403
        )
        assert (
            client.get(
                f"/api/carbon/assessments/{assessment.id}", headers=auth_header(owner)
            ).status_code
            == 200
        )
        assert (
            client.get(
                "/api/admin/carbon/assessments", headers=auth_header(admin)
            ).status_code
            == 200
        )
        assert (
            client.get(
                "/api/admin/carbon/assessments", headers=auth_header(other)
            ).status_code
            == 403
        )

    def test_results_and_recommendations_endpoints(self, client, session):
        make_factor(session)
        user = make_user(session, "results@example.com", Role.CLIENT)
        created = client.post(
            "/api/carbon/assessments",
            json={
                "assessment_type": "personal",
                "subject_name": "Results test",
                "activities": [
                    {
                        "category": "energy",
                        "activity_type": "electricity",
                        "quantity": 100,
                        "unit": "kWh",
                    }
                ],
            },
            headers=auth_header(user),
        )
        assert created.status_code == 201, created.get_json()
        assessment_id = created.get_json()["data"]["assessment"]["id"]
        results = client.get(
            f"/api/carbon/assessments/{assessment_id}/results",
            headers=auth_header(user),
        )
        assert results.status_code == 200
        assert results.get_json()["data"]["total_kg_co2e"] == pytest.approx(50)
        recommendations = client.get(
            f"/api/carbon/recommendations/{assessment_id}", headers=auth_header(user)
        )
        assert recommendations.status_code == 200
        assert recommendations.get_json()["data"][0]["category"] == "energy"

    def test_public_factor_catalogue_excludes_pending_factors(self, client, session):
        make_factor(session)
        make_factor(
            session, name="Pending factor", approval_status=FactorApproval.PENDING
        )
        user = make_user(session, "catalogue@example.com", Role.CLIENT)
        response = client.get("/api/carbon/emission-factors", headers=auth_header(user))
        assert response.status_code == 200
        factors = response.get_json()["data"]["emission_factors"]
        assert len(factors) == 1
        assert factors[0]["source_reference"] == "Test reference v1"

    def test_admin_factor_workflow_records_audit_trail(self, client, session):
        admin = make_user(session, "factor-admin@example.com", Role.ADMIN)
        client_user = make_user(session, "factor-client@example.com", Role.CLIENT)
        factor_data = {
            "name": "Documented factor",
            "category": "energy",
            "activity_type": "generator",
            "emission_value": 2.0,
            "unit": "litre",
            "greenhouse_gas": "CO2e",
            "co2e_conversion_basis": "IPCC AR5 GWP100",
            "geographic_applicability": "Kenya (test)",
            "country": "KE",
            "source_organization": "Test authority",
            "source_reference": "Official reference",
            "publication_year": 2024,
            "methodology_version": "Test v1",
        }
        denied = client.post(
            "/api/admin/carbon/emission-factors",
            json=factor_data,
            headers=auth_header(client_user),
        )
        assert denied.status_code == 403

        created = client.post(
            "/api/admin/carbon/emission-factors",
            json=factor_data,
            headers=auth_header(admin),
        )
        assert created.status_code == 201, created.get_json()
        factor_id = created.get_json()["data"]["id"]
        assert created.get_json()["data"]["approval_status"] == FactorApproval.PENDING

        invalid = client.put(
            f"/api/admin/carbon/emission-factors/{factor_id}",
            json={"emission_value": -1},
            headers=auth_header(admin),
        )
        assert invalid.status_code == 400

        invalid_unit = client.put(
            f"/api/admin/carbon/emission-factors/{factor_id}",
            json={"unit": "lightyears"},
            headers=auth_header(admin),
        )
        assert invalid_unit.status_code == 400

        approved = client.post(
            f"/api/admin/carbon/emission-factors/{factor_id}/approve",
            headers=auth_header(admin),
        )
        assert approved.status_code == 200
        assert approved.get_json()["data"]["approval_status"] == FactorApproval.APPROVED
        actions = [a.action for a in EmissionFactorAudit.query.all()]
        assert "create" in actions and "approve" in actions

        deactivated = client.delete(
            f"/api/admin/carbon/emission-factors/{factor_id}",
            headers=auth_header(admin),
        )
        assert deactivated.status_code == 200
        assert EmissionFactor.query.get(factor_id).is_active is False

    def test_categories_endpoint_describes_supported_activities(self, client, session):
        user = make_user(session, "categories@example.com", Role.CLIENT)
        response = client.get("/api/carbon/categories", headers=auth_header(user))
        assert response.status_code == 200
        categories = response.get_json()["data"]["categories"]
        keys = {item["key"] for item in categories}
        assert {
            "energy",
            "transport",
            "waste",
            "water",
            "operations",
            "agriculture",
        } <= keys
