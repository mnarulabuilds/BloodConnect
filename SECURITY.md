# BloodConnect security notes

This document records the current security defaults, local run steps, and deploy expectations. It is not a penetration-test report.

## Decisions

- **Email verification.** `REQUIRE_EMAIL_VERIFICATION` defaults to `true` when `APP_ENV=production`. When the flag is on, login is denied for unverified accounts, `get_current_user` blocks protected API routes, and Socket.io connections from unverified users are refused. Unverified sessions created at registration can still call `/api/users/me`, resend verification, and log out so the app can finish the verify-email flow.
- **Request acceptance.** Accepting a blood request is a conditional MongoDB update that matches only `status: open`. A second donor receives `Request is not open` and cannot overwrite the first acceptance.
- **Avatars.** Profile avatars must be JPEG, PNG, GIF, or WebP data URLs. SVG, HTML, script payloads, and mismatched magic bytes are rejected. The web/mobile picker already emits JPEG.
- **HTTP headers.** API responses keep `X-Content-Type-Options`, `X-Frame-Options`, `Referrer-Policy`, and `Permissions-Policy`. A Content-Security-Policy of `default-src 'none'` is set for API routes. Interactive docs use a slightly looser policy so Swagger UI can load.
- **Container user.** The production API image runs as a non-root `app` user.
- **Deploy gate.** Production deploys run only after the CI workflow succeeds, or after a manual dispatch that re-runs CI.

## Local run

Docker stack:

```bash
npm run dev:docker
```

- Web app: http://localhost:8081
- API: http://localhost:5001
- OpenAPI docs: http://localhost:5001/docs

Without Docker, copy `backend/.env.example` to `backend/.env`, start MongoDB, then:

```bash
cd backend
python3 -m venv .venv && source .venv/bin/activate
pip install -r requirements-dev.txt
uvicorn app.main:combined_app --reload --port 5001
```

```bash
cd frontend
cp .env.example .env
npm install
npm start
```

Local development leaves email verification off unless you set `REQUIRE_EMAIL_VERIFICATION=true`.

## Tests

```bash
npm test
```

Backend tests use pytest and mongomock. Frontend tests use Jest.

## Deployment

1. Copy `.env.example` to `.env` on the host and set a 32+ character `JWT_SECRET`, Mongo credentials, public URLs, and `CORS_ORIGIN`.
2. Keep `REQUIRE_EMAIL_VERIFICATION=true` in production and configure `EMAIL_USER` / `EMAIL_PASS` so verification mail can send.
3. Start with `npm run prod:up` or `npm run prod:up:https`.
4. GitHub Actions: `.github/workflows/ci.yml` must pass before `.github/workflows/deploy.yml` deploys. Repository secrets: `DEPLOY_HOST`, `DEPLOY_USER`, `DEPLOY_SSH_KEY`, `DEPLOY_PATH`.

Do not commit `.env` files or real secrets.

## Reporting

If you find a vulnerability, contact the repository owner privately and include reproduction steps that do not expose production data.
