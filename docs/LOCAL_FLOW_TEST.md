# Local flow verification

Verified on 16 December 2026 using the production Next.js build and FastAPI at localhost ports 3000 and 8000. PostGIS database `pranasetu_flow_test` and Redis database 14 kept the test records separate from the normal local dataset.

## Findings and fixes

- Ambulance offline reloads sorted cases by cache-write time. Refreshing several cases could put an older case first and attach queued vitals to it. Cache loading now sorts by incident creation time. The browser regression checks the case code after an offline reload and checks vitals on that same incident after reconnect.
- The offline map labelled a straight-line estimate as saved road geometry with a cached ETA. It now explicitly identifies a straight-line estimate and estimated travel time.
- The console described government sync as simulated even during an outage. It now reports that the draft is queued for retry when the outbox defers delivery.
- Police test actions now target the current case's article instead of the first record. The synthetic CCTV fixture changes at the detector's sampling interval to avoid repeatedly sampling identical frames.

## Covered flows

The console regression checks signed Dispatcher access, all four chaos flags, severe-head-trauma sensor intake, exclusion of DHH Bhadrak while its ICU is closed, estimated-route labelling, invalid ER PIN rejection, authenticated handover, e-DAR draft creation, retrying outbox entries during government failure, and recovery to `SANDBOX_SIMULATED`.

The cross-portal browser regression checks public SOS, private case tracking, Rakshak assignment and signed QR, airplane-mode reload, vitals queue and reconnect replay, hospital admission and Rah-Veer receipt issuance, police verification, 12h/18h SLA escalation and government mock recovery. Other checks cover mobile sign-in, MEMS cancellation, offline crash replay and synthetic CCTV motion intake.

## Reproduce

Run the API against a dedicated seeded test database and Redis namespace, and start a production frontend build. Then run `npm --prefix apps/web run test:e2e`. Install the matching Playwright browser with `npx playwright install chromium` from `apps/web`, or set `PLAYWRIGHT_CHROMIUM_EXECUTABLE` to an installed Chromium executable. Tests use one worker and should run serially against the shared test dataset.

Browser screenshots, console video and failure traces are generated under `apps/web/test-results`, which is ignored by Git. Phone hardware drops and real provider/government connections were not exercised.

## Final results

- Production build and TypeScript validation passed.
- Backend pytest suite passed all 30 tests.
- Browser suite passed all 4 tests in 48.3 seconds against the rebuilt application.
- All chaos switches were restored to false after verification. The API and frontend remained available locally.
