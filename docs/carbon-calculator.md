# Carbon Footprint Calculator (backend)

This document describes the backend carbon accounting foundation (Phases 1–3).
The calculator is part of the existing EcoVibe Flask application: it reuses the
current JWT authentication, role model, PostgreSQL database, response envelope
and API contract process. No separate service or database is introduced.

## Calculation methodology

- Core formula: `emissions (kg CO2e) = activity data × emission factor`.
- Emission factors are **never hardcoded** in routes or the engine. They are
  administrator-managed records in `emission_factors` and must be `approved`
  and `active` before the engine will resolve them.
- Every calculated activity stores a `factor_snapshot` containing the exact
  factor value, unit, source, publication year, geography and GWP basis used.
  Historical results remain reproducible after factors are updated.
- Decimal arithmetic is used throughout to avoid floating-point drift in
  unit conversion and aggregation.
- Scope classification uses GHG Protocol conventions for organisational
  assessments (`scope1`, `scope2`, `scope3`). Personal assessments deliberately
  do not force an organisational scope.
- Unmapped or unsupported activities produce a warning and a `partial` result;
  the engine does **not** invent a factor or silently guess a value.
- Waste recycling, composting and digestion are assigned their documented
  treatment factors rather than being treated as zero-emission. Waste metrics
  are calculated from reported mass independently of factor availability.
- Transport fuel-based and distance-based methods are mutually exclusive to
  prevent double counting the same journey.
- Spend-based inputs (for example KES) are rejected unless an administrator has
  configured a monetary factor; physical activity units are required otherwise.
- Recommendations are derived from the calculated hotspot shares. Their
  reduction estimates are explicitly labelled as illustrative planning
  estimates, not verified savings.

## Seeded factor sources

`server/data/carbon_factors.json` contains only factors copied from official
published sources. Seed records are inserted as **pending** and require
administrator approval before use. Re-running the seed script is idempotent.

```bash
cd server
pipenv run python scripts/seed_carbon_factors.py
# After reviewing provenance, approve factors via /api/admin/carbon/emission-factors/{id}/approve
```

Sources:

- **Kenya grid electricity**: Energy and Petroleum Regulatory Authority (EPRA),
  *Bi-Annual Energy & Petroleum Statistics Report FY 2024/2025*, section 2.4
  (0.04927 tCO2/MWh, July–December 2024). The source publishes **CO2 only**, on
  a generation basis for a half-year; it is not a full CO2e or market-based
  Scope 2 factor and is disclosed as such in the factor record.
- **International fallbacks**: UK Government (DESNZ/Defra) *Greenhouse gas
  reporting: conversion factors for company reporting 2024*, flat file v1.1.
  Fallback records explicitly state that their geography is the UK and must be
  replaced with local factors where these are available. Landfill factors are
  especially sensitive to local gas-capture practice.

## Data model

`server/models/carbon.py` adds:

| Table | Purpose |
| --- | --- |
| `emission_factors` | Provenance-rich, approved emission factors with validity dates |
| `emission_factor_audits` | Immutable trail of administrative factor changes |
| `carbon_assessments` | Owner-scoped assessment metadata and reported period |
| `carbon_activities` | Submitted activity data plus the resolved factor snapshot |
| `carbon_results` | Persisted totals, breakdowns, hotspots and waste metrics |
| `carbon_recommendations` | Prioritised, result-driven recommendations |

The migration `c4f2a1e8b6d9_add_carbon_calculator_tables.py` is additive and
reversible; it does not alter existing tables.

## API

Contracts and response examples live in `server/api_design/contracts/carbon.json`
and `server/api_design/examples/carbon/`. Main endpoints:

- `POST /api/carbon/calculate` — calculate (optionally save with `save: true`)
- `GET|POST /api/carbon/assessments` — list owned assessments / create
- `GET|DELETE /api/carbon/assessments/{id}` — detail / soft-delete
- `GET /api/carbon/assessments/{id}/results`
- `GET /api/carbon/assessments/{id}/report.csv` — authenticated CSV with factor provenance
- `GET /api/carbon/recommendations/{id}`
- `GET /api/carbon/categories`
- `GET /api/carbon/emission-factors` — approved, active factors with provenance
- `GET /api/admin/carbon/assessments`
- `GET|POST /api/admin/carbon/emission-factors`
- `PUT|DELETE /api/admin/carbon/emission-factors/{id}`
- `POST /api/admin/carbon/emission-factors/{id}/approve`

Private assessments are scoped to their owner; admins may view all
assessments. Factor management endpoints require an admin role.

## Frontend

The calculator is part of the authenticated dashboard, not a standalone app:

| Route | Purpose |
| --- | --- |
| `/dashboard/carbon` | Assessment setup, six activity categories, preview and save |
| `/dashboard/carbon/history` | Owner-scoped assessment list with filters and deletion |
| `/dashboard/carbon/assessments/{id}` | Results dashboard, recommendations and report downloads |
| `/dashboard/carbon/factors` | Admin-only factor catalogue and approval workflow |

Categories and unit suggestions are fetched from the API. Emission factor
values are never embedded in client code. The dashboard shows the resolved
factor snapshot (source, publication year and geography) for every activity,
plus warnings where no approved factor was available. Saved assessments can be
downloaded as CSV through the authenticated endpoint or as a PDF generated
locally from API data. No report is written to a public or static directory.

## Validation

```bash
cd server
FLASK_TEST_SQLALCHEMY_DATABASE_URI=sqlite:///:memory: \
  PIPENV_IGNORE_VIRTUALENVS=1 pipenv run pytest -q tests/test_carbon_calculator.py
PIPENV_IGNORE_VIRTUALENVS=1 pipenv run python api_design/validate_contracts.py
```

Tests cover unit conversion, factor selection and approval gating, decimal
accuracy, scope classification, missing-factor handling, waste metrics,
double-count prevention, reproducibility after factor changes, owner/admin
authorisation, audit logging and API response envelopes.

Client checks (from `client/`):

```bash
npm test -- --run tests/api/services/carbon.test.js tests/components/carbon
npm run build
npx eslint src/components/carbon src/api/services/carbon.js src/utils/carbonReport.js \
  src/utils/carbonResults.js tests/api/services/carbon.test.js tests/components/carbon
```

The full client suite has two pre-existing failures in
`tests/components/Partnerships.test.jsx` unrelated to the calculator.
