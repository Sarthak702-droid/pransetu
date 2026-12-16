# PranaSetu (प्राणसेतु)

Odisha Golden-Hour orchestration MVP: crash intake → 108 assignment → capability-matched ER → Rakshak handover → cashless admission demo → police verification → resilient government sandbox sync.

This is a hackathon sandbox with seeded people, facility capabilities, eLoc/HFR identifiers and government adapters. It is not connected to Odisha 108, NIC e-DAR or NHA production. See [MVP coverage](docs/MVP_STATUS.md) for exact boundaries.

## Run locally

Requirements: Python 3.12+, Node 20+, Docker Compose.

```bash
cp .env.example .env
cp apps/web/.env.example apps/web/.env.local
python3 -m venv apps/api/.venv
apps/api/.venv/bin/pip install -e './apps/api[dev]'
npm --prefix apps/web ci
docker compose up -d
```

Start the API in one terminal:

```bash
apps/api/.venv/bin/uvicorn app.main:app --app-dir apps/api --reload --port 8000
```

Start the frontend in another:

```bash
npm --prefix apps/web run dev
```

Open [the app](http://localhost:3000), [delivery dashboard](http://localhost:3000/epics) or [API docs](http://localhost:8000/docs). For offline verification use a production build (`npm --prefix apps/web run build` then `npm --prefix apps/web start`); the development server does not enable the service worker.

## Access

Operational portals show a role selector and demo PIN form. The seeded demo PIN is **1080**. Sessions are signed; arbitrary `x-prana-role` headers do not grant access. Hospital and crew sessions are scoped to a facility/unit; police sessions to a district. Browser tabs keep separate sessions, making the jury demo possible across four tabs. Use **Switch role** to sign out.

| Portal | Purpose |
| --- | --- |
| `/command` | Dispatcher map, readiness matrix, dispatch override, CCTV/video and microphone/file intake, event feed, four chaos switches |
| `/ambulance` | Assigned case, live GPS sharing, MEMS >4G with 10s cancellation, vitals queue, clinical diversion, road blockage reporting |
| `/hospital` | Own ER readiness and six-hour TTL, pre-arrival alarm, explicit IVR simulation, admission and handover QR scanner |
| `/police` | Jurisdiction e-DAR drafts, natural and accelerated 12h/18h SLA, signed offline PDF and mock payout due date |
| `/admin` | State hospital approvals, district/local shift rosters, fleet view; maintainer view contains no case data |
| `/sos` | Zero-login GPS report, labelled Bhadrak demo location and private 24h tracking link |
| `/rakshak/[token]` | Signed 30m alert, accept/decline, navigation, arrival, audio first-aid and handover QR |
| `/epics` | Canonical requirements manifest and actual module configuration status |

Collector sessions show aggregate district metrics on `/command`. Public SOS and Rakshak links require no operational login. Government SSO/2FA remains an integration requirement; the PIN selector is explicitly a demo facility. `DEMO_MODE=false` disables demo session issuance.

## External integrations

All external credentials are empty by default. Configure `.env` for API keys and `apps/web/.env.local` for public browser settings; never commit either file.

- **Mappls:** `MAPPLS_STATIC_KEY` enables the current Route ETA REST adapter. The legacy client-ID/client-secret adapter remains available. `NEXT_PUBLIC_MAPPLS_KEY` enables the actual vector SDK; MapLibre/OSRM is the keyless fallback. Seeded eLocs are demo identifiers, not verified Mappls addresses.
- **Speech:** `GROQ_API_KEY` enables Whisper transcription and `GEMINI_API_KEY` enables validated JSON shadow triage. Without keys, dispatcher text uses a keyword simulator and untranscribed audio requires human review. Human intake never waits for the speech provider.
- **Messaging:** `WHATSAPP_ACCESS_TOKEN` + `WHATSAPP_PHONE_NUMBER_ID` enable the WhatsApp adapter. The 30s SMS/IVR and 45s radius cascade run locally as labelled simulators; Twilio delivery is not enabled merely by setting its placeholder variables.
- **Government:** `/api/mock-govt/edar` and `/api/mock-govt/tms` validate documented local schemas. The outbox sends actual HTTP requests and requires acknowledgment. These schemas are not NIC/NHA-certified contracts. Empty `GOVT_MOCK_URL` uses in-process ASGI HTTP transport; set it to another **mock** service if needed.
- **ABDM:** seeded HFR data is explicitly unverified. A successful auth response alone does not certify a hospital.

Mappls integration references: [vector SDK](https://developer.mappls.com/documentation/sdk/Web/Web%20JS/), [Route ETA](https://developer.mappls.com/documentation/sdk/rest-apis/mappls-routing-api/readme/).

## Verification

```bash
cd apps/api
.venv/bin/pytest -q
```

```bash
npm --prefix apps/web run typecheck
npm --prefix apps/web run build
npm --prefix apps/web audit
```

For browser tests, start the production frontend and API against a **dedicated seeded test database and Redis database**, then run:

```bash
cd apps/web
npx playwright install chromium
npm run test:e2e
```

Browser tests create/admit demo incidents, toggle chaos and exercise actual offline mode. They intentionally modify their test data. `PRANA_API_URL`, `PRANA_WEB_URL` and `PLAYWRIGHT_CHROMIUM_EXECUTABLE` can override endpoints/browser location.

## Repository hygiene

`.gitignore` excludes `.env`, Python environments/bytecode/egg metadata, node dependencies, builds, generated service workers, test artifacts and runtime databases. Lockfiles, example environments, source code, tests, reference documents and PWA icons remain versioned. Previously tracked `.env`/`.venv`/egg metadata have been removed from the index while preserving local files. This does not rewrite the original Git commit; replace any historically exposed signing keys before connecting real records.

## Simplified MVP console

The home page now provides crash and SMS intake, a live dispatch map with hospital readiness and chaos switches, and ER pre-arrival with authenticated handover. Use a Dispatcher demo session with PIN `1080`. The receiving ER PIN authorizes handover for the selected hospital. Rah-Veer QR scanning and receipt issue remain available in the hospital workspace.

Compatibility endpoints include `POST /api/v1/chaos/{flag}` with `{ "enabled": true }` (`kill_ai` and `kill_edar` are accepted aliases), `POST /api/v1/hospitals/{id}/toggle` with the full capability payload, `POST /api/v1/incidents/{id}/handover`, and authenticated `WS /ws/live`. Existing routes remain available. Hospital updates and handover enforce the receiving hospital role and scope.

Successful government mock delivery uses `SANDBOX_SIMULATED`. ABDM responses remain unverified and explicitly identify the sandbox. When no hospital passes the safety gate, hospital selection returns `NO_SAFE_HOSPITAL_ESCALATE` without choosing an unsafe destination.

## Physical road validation and demo recording

Automated checks cover intake thresholds, closed-hospital exclusion, signed access, routing fallback and outbox recovery. Physical phone validation is pending. No measured Indian-road accuracy, phone-drop result or airplane-mode result is claimed. No measured pothole CSV was supplied. For device validation, use HTTPS, grant motion permission, test five controlled motion scenarios, cancellation and reconnect replay, then record the device, browser and observations here. Never drop a phone or drive while operating the test.

A three-minute demonstration can show the home console, close Bhadrak ICU, trigger the crash, inspect the selected ready ER and pre-arrival event, enter the receiving ER PIN to create the e-DAR draft, then disable the government mock and restore it. Record the resulting sandbox status. The screen recording has not yet been captured.

Removing `.env` from the current Git index does not revoke credentials or remove historical copies. Rotate any exposed provider credentials in their provider dashboards. This workspace has no credential-management access to perform that rotation.
