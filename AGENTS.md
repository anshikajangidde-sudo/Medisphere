# AGENTS.md --- Coding Agent Instructions for Medisphere

## 1. Reference Documentation

The product and architecture baseline is defined in:
- `../hospital_management_system_documentation_v0.1/` (source specifications v0.1)
- `docs/00_DECISIONS.md` (confirmed project decisions)
- `docs/ROADMAP_TASKS.md` (phased implementation tracker)

## 2. Confirmed Stack & Conventions

- **Backend:** Python + FastAPI modular monolith under `backend/app/modules/` (`auth`, `users`, `patients`, `providers`, `appointments`, `queue`, `matching`, `alerts`, `family_access`, `resources`, `inventory`, `audit`).
- **Database:** SQLAlchemy 2.0 + Alembic migrations (`backend/alembic/`). UUID primary keys stored portably (SQLite local dev, PostgreSQL-compatible). UTC timestamps everywhere.
- **Frontend:** React + TypeScript + Tailwind CSS under `frontend/src/`. Business logic stays in the backend and typed API/domain helpers, never inside UI presentation components.

## 3. Product & Safety Boundaries

- Build only the five core modules and supporting foundation defined in the specifications.
- Use deterministic rules for doctor matching and a transparent baseline for queue wait estimates.
- Emergency alerts are requests for human review, never automated clinical triage or diagnosis.
- Never silently alter queue priority or clinical urgency.
- Enforce authentication, RBAC, and patient/family-grant scoping on the backend for every protected endpoint.
- Use synthetic demo data only. Never commit secrets or real patient data.

## 4. Verification Discipline

- Add/update tests for every implemented module (`pytest` for backend, `tsc` + `vitest` + `vite build` for frontend).
- Never claim tests pass unless actually executed after the final edit.
