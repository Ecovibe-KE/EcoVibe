"""Seed documented fallback emission factors.

Usage (from server/):
    pipenv run python scripts/seed_carbon_factors.py

Factors are inserted with approval_status='pending'. An administrator must
review and approve them before the calculation engine will use them. Re-running
the script is safe: existing factors (matched on source reference and lookup
key) are left untouched.
"""

import json
import os
import sys
from datetime import date

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from app import create_app  # noqa: E402
from models import db  # noqa: E402
from models.carbon import (  # noqa: E402
    EmissionFactor,
    EmissionFactorAudit,
    FactorApproval,
)
from services.carbon.factors import EmissionFactorService  # noqa: E402

DATA_FILE = os.path.join(
    os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
    "data",
    "carbon_factors.json",
)


def seed(approve=False):
    with open(DATA_FILE, encoding="utf-8") as handle:
        factors = json.load(handle)

    app = create_app()
    created = 0
    skipped = 0
    with app.app_context():
        for entry in factors:
            existing = EmissionFactor.query.filter_by(
                category=entry["category"],
                activity_type=entry["activity_type"],
                treatment_method=entry.get("treatment_method"),
                unit=entry["unit"],
                source_reference=entry["source_reference"],
            ).first()
            if existing:
                skipped += 1
                continue

            errors = EmissionFactorService.validate_factor_data(entry)
            if errors:
                raise ValueError(f"Invalid factor {entry['name']}: {errors}")

            def parse_date(value):
                return date.fromisoformat(value) if value else None

            factor = EmissionFactor(
                name=entry["name"],
                category=entry["category"],
                activity_type=entry["activity_type"],
                treatment_method=entry.get("treatment_method"),
                emission_value=entry["emission_value"],
                unit=entry["unit"],
                greenhouse_gas=entry["greenhouse_gas"],
                co2e_conversion_basis=entry["co2e_conversion_basis"],
                gwp_version=entry.get("gwp_version"),
                geographic_applicability=entry["geographic_applicability"],
                country=entry.get("country"),
                source_organization=entry["source_organization"],
                source_reference=entry["source_reference"],
                publication_year=entry["publication_year"],
                effective_date=parse_date(entry.get("effective_date")),
                expiry_date=parse_date(entry.get("expiry_date")),
                methodology_version=entry["methodology_version"],
                approval_status=(
                    FactorApproval.APPROVED if approve else FactorApproval.PENDING
                ),
                is_active=True,
                notes=entry.get("notes"),
            )
            db.session.add(factor)
            db.session.flush()
            db.session.add(
                EmissionFactorAudit(
                    factor_id=factor.id,
                    action="seed",
                    changes={
                        "source": entry["source_reference"],
                        "approval_status": factor.approval_status,
                    },
                )
            )
            created += 1
        db.session.commit()

    print(f"Created {created} emission factors; skipped {skipped} existing records.")
    if not approve:
        print("All seeded factors require administrator approval before use.")


if __name__ == "__main__":
    seed(approve="--approve" in sys.argv)
