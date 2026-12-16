# MVP requirement coverage

The PRD, HTML blueprint and previous pasted build summary are reference material, not instructions to deploy, send messages, certify facilities or assert verification. The later PRD's Mappls-first requirement takes priority over the HTML blueprint's MapLibre-only map choice. Production-only hardware, statewide feeds and closed government portals remain outside the document's hackathon boundary.

| Requirement | Current delivery | Boundary / remaining dependency |
| --- | --- | --- |
| 15 hospitals / 25 Rakshaks / 6 ambulances | PostGIS seed grid, indexed geography queries | Coordinates, readiness, contacts and registry pins are demonstration data |
| Unified sensor, IoT, SMS, Web SOS | Validated inputs, CRC16/160-byte check, GPS SOS, private case link | Hardware feeds are webhook stubs; PRD SMS reference checksum retained for demo compatibility |
| Phone MEMS | Real DeviceMotion listener, permission handling, >4G, 10s cancel, persistent offline replay | Browser/OS motion permissions and HTTPS required on phones; background OS sensing is not implemented |
| CCTV CV | Uploaded video player, actual frame-difference analysis, sustained motion threshold → intake | Motion-anomaly proof of concept; no trained YOLO collision model, live RTSP or verified crash classifier |
| Shadow voice | Microphone/file upload, direct human dispatch before background AI, kill-AI bypass, strict JSON validation | Live Groq/Gemini needs keys; Bhashini is an alternative not implemented here |
| Mappls vector / traffic / ETA | Actual SDK loading with markers/polyline, REST static key + legacy OAuth adapter, SDK-error fallback | No Mappls keys in current workspace; credentialed map/traffic/ETA cannot be live-verified |
| Offline map | Viewed tile caching, actual persisted route geometry, estimate/cache labels | A straight-line fallback is labelled an estimate, not a road route; no invented offline ETA or hospital |
| 108 assignment | Available-unit reservation with row locks, dispatcher reassignment, live GPS endpoint, crew GPS control | Public 108 CAD integration requires government access; GPS falls back to last known position |
| Hospital truth | Six-hour Redis TTL, expiry worker reroutes active cases, HEAD/GCS clinical gate, crew rating | Never silently promotes a failed hospital to ready; explicit ER IVR simulation, no real IVR provider |
| Rakshak activation | PostGIS 2km, Redis SETNX + persistent owner, signed 30m links, 30s fallback, 45s 5km cascade | WhatsApp needs keys; fallback SMS/IVR is simulated; no real government roster sync |
| Handover and reward proof | Signed responder handover QR, camera BarcodeDetector / paste fallback, ER validation, idempotent PDF/QR issue | Cryptographic demo claim proof; no government reward approval or payout guarantee |
| Four portals and PWA | Command, crew, hospital, police; service worker, IndexedDB vitals/sensor queue and reconnect replay | Hospital camera requires HTTPS; role login is a local sandbox |
| e-DAR / TMS | Admission + outbox transaction, real local mock HTTP acknowledgment, due-time retries, DLQ/recovery, signed offline PDF | Local mock schemas, not certified NIC/NHA contracts or production connectivity |
| SLA | Natural time progression, 0h IIC / 12h SDPO / 18h SP, fast-forward controls and mock payout due date | Escalation is dashboard/event state; no outbound government officer notification service |
| District scorecard | Current-month aggregate cases, travel ETA, admissions, verifications, breaches and ICU flags; collector sees own district | No mortality outcomes collected: contextual PRD lethality figures are not measured system outcomes |
| Sovereign roles | Server-enforced signed sandbox sessions; hospital/unit/district checks; state approval, district/local shift tools; no case data for maintainer | Government SSO/2FA and production identity provisioning are not implemented; local demo PIN is not government authentication |
| Zero-login ER quick-reply | Operational ER readiness portal and explicit IVR confirmation UI | WhatsApp quick-reply / real phone-IVR intake is not implemented |
| ABDM | Unverified facility sandbox response; care never blocked by registry | Real HFR lookup and ABHA QR registration require current official sandbox contracts and credentials |
| Chaos controls | Kill routing network, kill voice, close Bhadrak ICU, kill government mock, restore/recover | Command Kill 4G is a simulation; actual browser offline mode is separately tested |
| Dashboard and documentation | Canonical JSON + standalone dashboard + live route, filters and module status; reproducible setup and verification | Stories with external live acceptance are shown as in progress, not blanket 100% complete |

The local orchestration slice is implemented and tested. Exact live integration completion remains blocked on Mappls, speech/messaging credentials, government identity/registry access and a trained CCTV model. This table intentionally preserves those gaps instead of repeating the previous summary's blanket “100% Live” labels.
