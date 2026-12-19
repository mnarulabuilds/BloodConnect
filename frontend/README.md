# BloodConnect Frontend

Expo / React Native client for BloodConnect. The same app runs on web, iOS, and Android.

## Run

From the repo root, Docker is the easiest path:

```bash
npm run dev:docker
```

Or start Expo directly:

```bash
cp .env.example .env
npm install
npm start
```

- Web: press `w`
- Android: press `a` or `npm run android`
- iOS: press `i` or `npm run ios`

Set `EXPO_PUBLIC_API_BASE_URL` to your API, for example `http://localhost:5001/api` in local Docker.

## Production web

The production image is built from `frontend/Dockerfile` and served by nginx.

## Mobile binaries

```bash
npx eas-cli login
npx eas-cli init
npx eas-cli build --profile preview --platform android
npx eas-cli build --profile production --platform all
```

Update the API URL in `eas.json` before a store or preview build. Preview Android builds produce an installable APK.
