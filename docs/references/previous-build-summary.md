# PranaSetu (प्राणसेतु) — Build Walkthrough & Verification Summary

## What Was Built

### 1. Epics Division & Delivery Dashboard (Created First)
- Divided the specifications from [pranasetu_mvp_prd.md](file:///home/sarthaktripathy/Downloads/pranasetu_mvp_prd.md) and [PranaSetu_Master_Blueprint_Odisha.html](file:///home/sarthaktripathy/Downloads/PranaSetu_Master_Blueprint_Odisha.html) into **8 Epics and 32 Stories** in [epics.json](file:///home/sarthaktripathy/Documents/pransetu/docs/epics.json).
- Built the standalone interactive dashboard [epics-dashboard.html](file:///home/sarthaktripathy/Documents/pransetu/epics-dashboard.html) (Epic Cards, Kanban Board, 8-Day Roadmap, Architecture & Chaos Coverage Matrix, `localStorage` persistence + JSON export) and the live Next.js route `/epics` ([page.tsx](file:///home/sarthaktripathy/Documents/pransetu/apps/web/src/app/epics/page.tsx)).

### 2. Core Infrastructure, PostGIS Schema & Odisha Seed Grid (`EPIC-2`)
- Configured [docker-compose.yml](file:///home/sarthaktripathy/Documents/pransetu/docker-compose.yml) with `postgis/postgis:16-3.4` (`5435:5432`) and `redis:7-alpine` (`6385:6379`) plus [.env.example](file:///home/sarthaktripathy/Documents/pransetu/.env.example).
- Implemented SQLAlchemy/GeoAlchemy2 models (`Hospital`, `RakshakResponder`, `AmbulanceUnit`, `Incident`, `IncidentTimelineEvent`, `RahVeerReceipt`, `EdarRecord`, `OutboxEvent`) in [models.py](file:///home/sarthaktripathy/Documents/pransetu/apps/api/app/db/models.py) with GIST spatial indexes in [session.py](file:///home/sarthaktripathy/Documents/pransetu/apps/api/app/db/session.py).
- Seeded **15 Odisha hospitals** (including DHH Bhadrak, Salandi Empanelled Private Trauma ER, SCB Cuttack, Keonjhar, Sundargarh, Nuapada), **25 Rakshak volunteers**, and **6 108 ambulances** in [seed.py](file:///home/sarthaktripathy/Documents/pransetu/apps/api/app/db/seed.py).

### 3. Machine-First Layer 1 Intake, Rakshak Lock & Trauma Router (`EPIC-3`, `EPIC-4`, `EPIC-5`)
- **Layer 1 & Shadow Voice AI** ([intake.py](file:///home/sarthaktripathy/Documents/pransetu/apps/api/app/services/intake.py), [voice_ai.py](file:///home/sarthaktripathy/Documents/pransetu/apps/api/app/services/voice_ai.py)): Unified Sensor JSON (`PHONE_MEMS`, `CCTV_IEMS`, `I3MS_TRUCK`, `LORA_SOS`), 160-byte `PS1|lat,lng|HEAD|2|CRC16` SMS parser, Phase-2 `/api/v1/iot/webhook`, and non-blocking Odia/Hindi Voice AI with `0ms` bypass when `kill_voice_ai` is ON.
- **Rakshak 2 km `SETNX` & Rah-Veer** ([rakshak.py](file:///home/sarthaktripathy/Documents/pransetu/apps/api/app/services/rakshak.py), [crypto.py](file:///home/sarthaktripathy/Documents/pransetu/apps/api/app/core/crypto.py)): Real PostGIS `ST_DWithin(2000m)` query (with 5 km cascade), atomic Redis `SETNX` claim lock, zero-login 30-min signed token links, and HMAC-SHA256 signed ₹25,000 Rah-Veer QR + PDF receipt generator.
- **Trauma Router & Mappls/MapLibre** ([routing.py](file:///home/sarthaktripathy/Documents/pransetu/apps/api/app/services/routing.py), [hospital_truth.py](file:///home/sarthaktripathy/Documents/pransetu/apps/api/app/services/hospital_truth.py)): Mappls OAuth2 ETA + OSRM + offline Haversine fallback, 6-hour Redis TTL (`hosp:status:{id}`), `HEAD`/`GCS<8` clinical gate, 10s Auto-IVR trigger, and deterministic weighted scoring.

### 4. Transactional Outbox, 18h SLA & 4 Operational Portals + Offline PWA (`EPIC-6`, `EPIC-7`, `EPIC-8`)
- Built Transactional Outbox, Circuit Breaker, `0h IIC -> 12h SDPO -> 18h SP` escalation, offline signed PDF+QR, mock NIC e-DAR / NHA TMS 2.0 endpoints, and District Collector Lethality Scorecard in [outbox.py](file:///home/sarthaktripathy/Documents/pransetu/apps/api/app/services/outbox.py) and [edar_sla.py](file:///home/sarthaktripathy/Documents/pransetu/apps/api/app/services/edar_sla.py).
- Built all Next.js 15 portals + Serwist PWA (`/sw.js`) + Dexie.js IndexedDB offline queue:
  - `/command` ([command/page.tsx](file:///home/sarthaktripathy/Documents/pransetu/apps/web/src/app/command/page.tsx)) + [ChaosSwitchboard.tsx](file:///home/sarthaktripathy/Documents/pransetu/apps/web/src/components/chaos/ChaosSwitchboard.tsx) + [PranaMap.tsx](file:///home/sarthaktripathy/Documents/pransetu/apps/web/src/components/map/PranaMap.tsx)
  - `/ambulance` ([ambulance/page.tsx](file:///home/sarthaktripathy/Documents/pransetu/apps/web/src/app/ambulance/page.tsx))
  - `/hospital` ([hospital/page.tsx](file:///home/sarthaktripathy/Documents/pransetu/apps/web/src/app/hospital/page.tsx))
  - `/police` ([police/page.tsx](file:///home/sarthaktripathy/Documents/pransetu/apps/web/src/app/police/page.tsx))
  - `/rakshak/[token]` ([rakshak/[token]/page.tsx](file:///home/sarthaktripathy/Documents/pransetu/apps/web/src/app/rakshak/[token]/page.tsx)) & `/sos` ([sos/page.tsx](file:///home/sarthaktripathy/Documents/pransetu/apps/web/src/app/sos/page.tsx))

---

## Verification Results

1. **Backend Unit & Integration Tests (`apps/api/.venv/bin/pytest -v`):**
   - **10 passed in 0.51s** (`test_sms_and_voice.py`, `test_rakshak_and_routing.py`, `test_outbox_and_sla.py`) covering 160-byte CRC16 SMS parsing, Shadow Voice AI `0ms` bypass, concurrent Redis `SETNX` race lock, 6h TTL expiry, DHH Bhadrak closed-ICU reroute + Auto-IVR, deterministic scoring, Circuit Breaker + Outbox recovery, 0h/12h/18h SLA, and signed PDF generation.
2. **PostGIS Spatial Query Check (Real Docker PostgreSQL 16 + PostGIS & Redis 7):**
   - Seeded `{'hospitals_added': 15, 'rakshaks_added': 25, 'ambulances_added': 6}`.
   - Verified `ST_DWithin` 2 km query around Bhadrak NH-16 (`21.0574, 86.4963`) returned 3 nearest Rakshaks (`RAK-01` 298.4m, `RAK-02` 720.9m, `RAK-03` 857.5m).
3. **Frontend Typecheck & Production Build (`cd apps/web && npm run typecheck && npm run build`):**
   - `tsc --noEmit` passed with 0 errors.
   - Next.js 15.5.29 production build compiled cleanly and bundled Serwist `/sw.js` plus all 10 routes (`/`, `/epics`, `/command`, `/ambulance`, `/hospital`, `/police`, `/rakshak/[token]`, `/sos`).
4. **Live End-to-End Chaos Mode Verification (`E2E_CHAOS_MODE_VERIFICATION_PASSED`):**
   - Verified against live `uvicorn` (port 8000) + `next start` (port 3000): Demo 1 MEMS >4G + `SETNX` 200/409 race lock, Demo 2 `kill_voice_ai` (0ms bypass) + `close_bhadrak_icu` (rejected `HOSP-BHD-DHH`, triggered Auto-IVR, locked private ER), Demo 3 `kill_edar_server` (Circuit OPEN, offline signed PDF+QR `%PDF`, ₹25k Rah-Veer PDF `%PDF`, 12h/18h SLA escalation, restore -> Circuit CLOSED -> 1-Click Verify `LOCKED_10_DAY`, Collector Scorecard), and HTTP `200` on all Next.js routes and `/sw.js`.
