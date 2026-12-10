# Medisphere --- Hospital Management System (HMS)

**Documentation baseline:** v0.1  
**Status:** Prototype implementation in progress

## Purpose

Medisphere is a modular Hospital Management System prototype focused on patient flow, appointment coordination, urgent-request escalation, authorised family appointment coordination, and hospital resource visibility.

> **Clinical Safety Notice:** Medisphere is an operational coordination prototype. It does **not** perform autonomous medical diagnosis, clinical triage, prescribing, or emergency dispatch. Existing hospital emergency procedures always take precedence.

## Confirmed Technology Stack

- **Frontend:** React + TypeScript + Vite + Tailwind CSS
- **Backend:** Python 3.12 + FastAPI + Pydantic v2
- **Persistence:** SQLAlchemy 2.0 + Alembic migrations (SQLite locally, PostgreSQL-compatible schema)
- **Auth & Security:** PBKDF2/Argon2 password hashing (`passlib`/`pwdlib` or `hashlib` scrypt/argon2), JWT/bearer session tokens, backend RBAC + patient/grant-level checks
- **Testing:** `pytest` (backend unit, integration, API, and RBAC security tests) and `vitest` / TypeScript typecheck + production build (frontend)

## Core Modules

1. **AI Queue Predictor** --- Transparent baseline waiting-time estimates from queue position, schedule, and provider availability. Clearly labelled as approximate.
2. **Smart Doctor Match** --- Deterministic eligibility filtering and ranking by speciality, availability, and patient preferences with human-readable reasons.
3. **Emergency Priority Alerts** --- OPD/OT urgent-request submission and human clinical review queue (`New -> Acknowledged -> Under Review -> Resolved`, plus `Escalated` / `Unable to Contact`).
4. **Family Care Dashboard** --- Explicitly scoped, revocable patient-to-family/caregiver access grants.
5. **Hospital Resource Management** --- Rooms/beds status tracking, staff availability, medicine inventory batches, atomic stock transactions, and low-stock/expiry flags.

## Local Setup (after Phase 1+)

### Backend
```powershell
cd backend
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements-dev.txt
alembic upgrade head
python -m app.seed
uvicorn app.main:app --reload --port 8000
```

### Frontend
```powershell
cd frontend
npm install
npm run dev
```

## Synthetic Demo Data

All seeded users, patients, providers, appointments, alerts, rooms, and medicine batches are **100% synthetic demo data**. Never commit real patient records or secrets.

## License

This project is licensed under the [MIT License](LICENSE).
