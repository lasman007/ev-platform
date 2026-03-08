# ⚡ Intelligent Electric Taxi Platform — Phase 1

## Overview
Fleet management platform for electric vehicle operations in Nigeria. Phase 1 covers the foundational infrastructure: vehicle registration, driver management, real-time GPS tracking, RBAC, and an operational dashboard.

## Tech Stack
- **Backend**: Python 3.11+ / FastAPI
- **Database**: PostgreSQL 15+
- **Frontend**: React (Next.js 14) + Tailwind CSS
- **Hosting**: AWS (ECS/Fargate, RDS, S3)
- **Real-time**: WebSockets (FastAPI native)
- **Auth**: JWT + RBAC

## Phase 1 Architecture

```
┌─────────────────────────────────────────────────────────┐
│                    Next.js Dashboard                     │
│         (Vehicle Map, Fleet Overview, Driver Mgmt)       │
└─────────────────────┬───────────────────────────────────┘
                      │ HTTPS / WSS
┌─────────────────────▼───────────────────────────────────┐
│                   API Gateway (FastAPI)                   │
│  ┌──────────┐ ┌──────────┐ ┌──────────┐ ┌────────────┐ │
│  │  Auth &   │ │ Vehicle  │ │  Driver  │ │  Tracking  │ │
│  │  RBAC     │ │ Module   │ │  Module  │ │  Module    │ │
│  └──────────┘ └──────────┘ └──────────┘ └────────────┘ │
└─────────────────────┬───────────────────────────────────┘
                      │
┌─────────────────────▼───────────────────────────────────┐
│                  PostgreSQL Database                      │
│  users, roles, vehicles, drivers, gps_tracking,          │
│  assets, audit_logs                                      │
└─────────────────────────────────────────────────────────┘
```

## Project Structure
```
ev-platform/
├── backend/
│   ├── app/
│   │   ├── api/v1/endpoints/    # Route handlers
│   │   ├── core/                # Config, security, deps
│   │   ├── models/              # SQLAlchemy models
│   │   ├── schemas/             # Pydantic schemas
│   │   ├── services/            # Business logic
│   │   └── middleware/          # Custom middleware
│   ├── migrations/              # Alembic migrations
│   ├── tests/                   # Test suite
│   ├── main.py                  # App entry point
│   └── requirements.txt
├── frontend/                    # Next.js dashboard
└── docs/                        # API & architecture docs
```

## Getting Started

### Backend
```bash
cd backend
python -m venv venv
source venv/bin/activate
pip install -r requirements.txt
# Set up .env (copy from .env.example)
alembic upgrade head
uvicorn main:app --reload
```

### Frontend
```bash
cd frontend
npm install
npm run dev
```

## Phase 1 Modules
1. **Auth & RBAC** — JWT authentication, role-based permissions (Admin, Fleet Manager, Supervisor, Viewer)
2. **Vehicle Management** — Registration, specs, asset binding, status tracking
3. **Driver Management** — Onboarding, profiles, document uploads, contract tracking
4. **GPS Tracking** — Real-time positioning, geofencing, trajectory history
5. **Dashboard** — Fleet overview, vehicle map, KPIs, alerts

## Environment Variables
See `backend/.env.example` for required configuration.
