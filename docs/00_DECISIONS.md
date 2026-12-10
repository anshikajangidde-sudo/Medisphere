# 00 --- Confirmed Decisions for Medisphere

This file records decisions resolved from the `TBD` items in `hospital_management_system_documentation_v0.1`.

| Decision | Confirmed Choice | Notes |
| --- | --- | --- |
| Project Name | **Medisphere** | Working HMS prototype |
| Frontend Stack | **React + TypeScript + Vite + Tailwind CSS** | Supports reusable components & responsive 5-card dashboard |
| Backend Stack | **Python 3.12 + FastAPI** | Modular monolith with clear module boundaries |
| Local Database | **SQLite** via SQLAlchemy 2.0 + Alembic | Portable UUIDs and standard SQL so PostgreSQL can be dropped in via `DATABASE_URL` |
| Auth Mechanism | **JWT Bearer Token + Argon2/PBKDF2 password hashing** | Enforced on all protected API routes |
| Real-time Updates | **Controlled polling + explicit refresh + timestamps** | Simple, reliable for prototype without implication of hard real-time guarantees |
| Demo Data | **Synthetic seed script (`app/seed.py`)** | Synthetic accounts for all 7 roles |
