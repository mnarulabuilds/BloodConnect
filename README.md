# BloodConnect

A full-stack blood donation platform that connects donors and recipients. Built with React Native (Expo) and FastAPI. The same Expo app runs on web, iOS, and Android.

## Architecture

```
BloodConnect/
├── backend/          # FastAPI API + Socket.io
├── frontend/         # Expo app (web, iOS, Android)
├── deploy/           # Caddy HTTPS config
├── docker-compose.yml
├── docker-compose.dev.yml
├── docker-compose.https.yml
└── package.json      # Repo-root scripts
```

## Tech stack

| Layer | Technology |
|-------|-----------|
| Frontend | React Native, Expo SDK 54, TypeScript, Expo Router |
| Backend | Python 3.12, FastAPI, Socket.io |
| Database | MongoDB |
| Auth | JWT access + refresh tokens, bcrypt |
| Real-time | Socket.io with Redis adapter in production |
| Deploy | Docker Compose + Caddy for web, EAS for mobile |

## Run from the repo root

### Prerequisites

- Docker Desktop
- Optional for native/manual runs: Node.js 20+, Python 3.12+, MongoDB 7

### 1. Start the full local stack

```bash
npm run dev:docker
```

This starts MongoDB, the API, and the Expo web app.

- Web app: [http://localhost:8081](http://localhost:8081)
- API: [http://localhost:5001](http://localhost:5001)
- OpenAPI docs: [http://localhost:5001/docs](http://localhost:5001/docs)

Stop:

```bash
npm run dev:docker:down
```

### 2. Seed demo accounts (optional)

With the Docker stack running:

```bash
npm run seed:docker
```

Or, if you have a local backend virtualenv:

```bash
npm run seed
```

Demo logins:

- `donor@demo.local` / `Password1`
- `hospital@demo.local` / `Password1`
- `admin@demo.local` / `Password1`

New donor accounts must complete the health checklist on Profile before they appear in search.

### 3. Run tests

```bash
npm test
```

## Manual setup without Docker

Backend:

```bash
cd backend
python3 -m venv .venv && source .venv/bin/activate
pip install -r requirements-dev.txt
cp .env.example .env
uvicorn app.main:combined_app --reload --port 5001
```

Frontend:

```bash
cd frontend
cp .env.example .env
npm install
npm start
```

## Mobile apps

The Expo project in `frontend/` is the mobile app for iOS and Android.

### Local development

```bash
npm run mobile:start
```

Then press `a` for Android or `i` for iOS. Simulators can use `http://localhost:5001/api`. A physical device needs your computer's LAN IP in `frontend/.env`:

```bash
EXPO_PUBLIC_API_BASE_URL=http://YOUR_LAN_IP:5001/api
```

### Installable and store builds

1. Create an Expo account and install the EAS CLI.
2. From `frontend/`, run `npx eas-cli login` and `npx eas-cli init`.
3. Put your hosted API URL in `frontend/eas.json` (`preview` and `production` profiles).
4. Build:

```bash
npm run mobile:build:preview
npm run mobile:build:prod
```

Preview Android builds produce an APK you can install directly. Production builds are the store artifacts. Submit with:

```bash
cd frontend
npx eas-cli submit --platform android
npx eas-cli submit --platform ios
```

iOS store builds need an Apple Developer account. Android store builds need a Google Play Console account.

## Host on the web

1. Point a Linux server with Docker at this repo. Open ports 80 and 443.
2. Copy `.env.example` to `.env` and set secrets, public URLs, and CORS.
3. Point DNS for `WEB_DOMAIN` and `API_DOMAIN` at the server.
4. Start production with HTTPS:

```bash
npm run prod:up:https
```

Without a domain, you can still start HTTP on the server IP:

```bash
npm run prod:up
```

- Web UI: `http://SERVER:8080`
- API: `http://SERVER:5000`

Set `CORS_ORIGIN` and `CLIENT_URL` to the public web origin, and `EXPO_PUBLIC_API_BASE_URL` to the public API URL before building the frontend image.

### GitHub deploy pipeline

`.github/workflows/ci.yml` runs lint, tests, and production image builds.

`.github/workflows/deploy.yml` deploys after CI succeeds on `main`/`master` (or after a manual dispatch that re-runs CI) when these repository secrets exist:

- `DEPLOY_HOST`
- `DEPLOY_USER`
- `DEPLOY_SSH_KEY`
- `DEPLOY_PATH` (directory of the cloned repo on the server)

The server should already have Docker, this repo cloned at `DEPLOY_PATH`, and a production `.env`.

## Security

See [SECURITY.md](./SECURITY.md) for email-verification enforcement, avatar restrictions, container defaults, and the deploy gate.

## API notes

Donor and request lists require login. Public donor cards hide phone numbers and exact GPS. Request contact details are visible to the request owner and the accepted donor.

Request lifecycle:

1. Recipient creates a request
2. Compatible donor accepts
3. Donor confirms donation
4. Recipient marks the request completed

Licensed hospital accounts stay pending until an admin verifies them. Their requests stay private until that review is complete.

## License

ISC
