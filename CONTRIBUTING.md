# Contributing to BloodConnect

## Prerequisites

- Python 3.12+
- Node.js 20+
- MongoDB 7 (local or Docker)

## Setup

```bash
cd backend
python3 -m venv .venv && source .venv/bin/activate
pip install -r requirements-dev.txt
cp .env.example .env

cd ../frontend
cp .env.example .env
npm install
```

Optional demo data, with Docker already running:

```bash
npm run seed:docker
```

## Tests

From repo root:

```bash
npm test
```

## Conventions

- Backend: FastAPI routers under `backend/app/routers`, shared logic in `backend/app/services`
- Frontend: Expo Router screens in `frontend/app`, shared types in `frontend/types`
- API role `hospital` is labeled **Recipient** in the mobile UI
- Donor and request browsing requires authentication
