# PranaSetu (प्राणसेतु) — Product Requirements Document (PRD)
**Odisha's Machine-First, Zero-Dependency Golden-Hour Emergency Orchestration Grid**
*Hackathon Theme 03: Emergency Care that Saves Crash Victims | Target Submission: 22 December 2026*

---

## 1. Executive Summary & Single-Line Framing

* **Problem Statement (1-Line):** Odisha's road crash severity has reached **50.7–52.1 deaths per 100 crashes** (vs. India's 36.7) because unconscious victims, 1,921 telecom dead-zone villages, 26% missed 108 calls, paper-"functional" closed trauma ICUs (e.g., DHH Bhadrak), and 12.3% e-DAR police delays break the Golden Hour.
* **Single-Line Solution:** **PranaSetu** is a pure-software, zero-dependency Golden-Hour orchestration layer that connects Odisha's existing sensors, 108 ambulances, 93,000 Rakshak volunteers, live trauma-capable hospitals, and Police e-DAR/PM-RAHAT systems—powered by **Mappls (MapmyIndia)** for live Indian highway intelligence and **offline-first fallbacks** so zero handovers break.
* **Design Philosophy ("The Glasses Principle"):** Unlike fragile "contact-lens" apps that fail without 4G or perfect conditions, PranaSetu works like spectacles—zero hard dependencies, with automatic fallback ladders at every stage.

---

## 2. Grounded Problem & Beneficiaries

### Who Faces the Problem & Who Benefits?
1. **Citizens of Odisha (Two-Wheeler Riders, Pedestrians, Rural & Tribal Families):**
   * 72.37% of fatal victims in coastal Odisha die pre-hospital or within 24 hours; tribal/KBK+ severity hits **60.1** (Nuapada: **83.6**).
   * Over 66% of fatalities are working-age earners (18–45); 49.1% are two-wheeler occupants.
2. **Government of Odisha (STA, Odisha Police, Health/NHM, District Collectors):**
   * Faces an **Accountability & Execution Paradox**: record budgets and idle funds (**>₹86 Cr** Road Safety Fund; **₹10,843.24 Cr** unspent DMF across 6 audited mining districts) coexist with rising fatalities (+27.6% in 2021–25; +9.4% early 2026).
   * Siloed portals (e-DAR, 108 CAD, TMS 2.0, i3MS) cause 12.3% PM-RAHAT claim drops and blind hospital referrals.
3. **108 Ambulance Fleet & Empanelled Hospitals:**
   * 26% missed 108 calls, 31.1% >30-min dispatches, and private hospital reluctance due to delayed PM-RAHAT reimbursements.
4. **Rakshak Volunteers & Good Samaritans:**
   * 30,000 Rakshak + 63,000 Junior Rakshak trained responders have zero live crash alerts; only 9%–31% citizen awareness of Good Samaritan immunity and ₹25,000 Rah-Veer rewards.

---

## 3. Core Innovation, USP & Why Government Procures ONLY PranaSetu

### Four Grounded Innovations
1. **Machine-First, Zero-Human Crash Detection:** Never waits for an unconscious 2 AM victim to dial 108. Primary triggers come from Highway CCTV/IEMS Vision AI, existing i3MS mining-truck AIS-140 GPS, and smartphone MEMS accelerometers (>4G + 10s check), with 112/SMS as secondary backup.
2. **Live Capability-Matched Trauma Routing (Mappls ETA + 6h TTL + Auto-IVR):** Combines **Mappls (MapmyIndia) live traffic ETA & 6-char Mappls Pin (eLoc)** with live hospital readiness (CT Scan + Blood + On-Duty Anesthetist + ICU). A 6-hour Redis TTL, passive 108 crew arrival rating, and 10-second Auto-IVR ER call prevent routing severe head trauma to closed/understaffed DHHs (e.g., DHH Bhadrak), automatically invoking Odisha's Dec 10, 2026 empanelled private-hospital rule.
3. **Zero-App Rakshak Activation + Auto ₹25k Rah-Veer Proof:** PostGIS 2 km radius search + Redis `SETNX` lock pings 3 nearest volunteers via WhatsApp (30s fallback to SMS/IVR); 1-tap ER QR scan issues a signed ₹25,000 Rah-Veer receipt.
4. **Outbox-Resilient e-DAR 18h SLA Engine:** Pre-fills police e-DAR drafts from 108 GPS + ER admission, enforces **0h IIC -> 12h SDPO -> 18h SP** auto-escalation, and survives govt portal downtime via Transactional Outbox + signed offline PDF+QR.

### USP (One-Liner)
> *"PranaSetu doesn't ask Odisha to buy new ambulance fleets or replace NIC portals—it is the sovereign, Mappls-powered horizontal orchestration glue that makes Odisha's existing 108 network, 93,000 Rakshaks, and PM-RAHAT funds save lives from Day 1."*

### Buyers & Revenue Model (Who Pays?)
* **Fastest Pilot Buyer — Mining District Collectors (DMF Board of Trustees):** 6-month 1-district software pilot (₹25–35L) funded legally under PMKKKY High-Priority Healthcare from ₹10,843 Cr idle DMF funds (via Startup Odisha / GeM Startup Runway).
* **Statewide B2G Buyer — STA & NHM Odisha:** ₹4–6 lakh/district/month B2G SaaS (₹14–21 Cr ARR across 30 districts) from the >₹86 Cr State Road Safety Fund, ₹27,019 Cr NHM/GJAY outlay, and World Bank ISSPRS (PforR) results tranches.
* **B2B & CSR Co-Financing:** Empanelled private hospitals (₹10k–15k/month SaaS to guarantee 10-day PM-RAHAT payouts) + Mining PSUs (OMC, MCL, NALCO, Tata Steel, JSW, JSPL) CSR for Phase-2 dead-zone hardware.

---

## 4. Full System Architecture & Flowchart Reference

* **Master Visual Flowchart:** Embedded in `PranaSetu_Master_Blueprint_Odisha.html` (16:9 Master System Flowchart + DFD + Access Control Map & 9:16 Machine-First Vertical Flow).
* **5-Stage End-to-End Flow:**
  1. **Inputs (0–15s):** CCTV/IEMS AI, i3MS Truck GPS, Phone MEMS (>4G), Phase-2 LoRaWAN | Backup: 112 Call (Cell-ID), 2G SMS/USSD, Web SOS.
  2. **Non-Blocking Triage (15–30s):** Direct 108 Human Queue (0ms wait) parallel with Shadow Odia/Tribal Voice AI (down/noisy -> instant bypass).
  3. **Parallel Execution (1–12m):**
     * *3A First-Aid:* PostGIS 2 km + Redis `SETNX` Lock -> WhatsApp Ping -> 30s SMS/IVR -> 45s 5 km cascade (108 never waits).
     * *3B Smart 108 Routing:* **Mappls Vector SDK + Live Traffic Route ETA + Mappls Pin (eLoc)** (with Offline PWA cached-route fallback) + 6h TTL Hospital Capability Check -> Auto-IVR -> Ready Public/Empanelled Private ER.
  4. **Zero-Wait ER Care (15–45m):** WebSocket Pre-Arrival Alarm + ₹1.5L PM-RAHAT Cashless Admit + 1-Tap QR Scan -> Signed ₹25k Rah-Veer Proof.
  5. **Auto Govt Sync (0h–Day 10):** Local DB + Outbox Queue -> Auto-Filled e-DAR Draft -> Police 1-Click Verify -> 0h/12h/18h SLA Escalation -> NHA TMS 2.0 10-Day Payout + Monthly District Lethality Scorecard.

---

## 5. Vision vs. Hackathon MVP / POC Scope Boundary

Because live NIC/e-DAR VPN access, physical LoRaWAN poles, and statewide hospital mandates require post-pilot government MoUs, the **Hackathon MVP** delivers a **100% working, pure-software end-to-end vertical slice** using only free/public APIs:

| Module | Full Production Vision | Hackathon MVP / POC (Built & Demoed Live) | Status |
| :--- | :--- | :--- | :--- |
| **Crash Detection** | Live IEMS/CCTV RTSP + i3MS Kafka + Phase-2 LoRaWAN poles | Browser **Phone Accelerometer (`DeviceMotionEvent` >4G + 10s check)** + **CCTV Crash Video YOLO/CV Trigger** + **SMS Webhook / Web SOS** | **100% Live** |
| **Maps & Routing Intelligence** | **Mappls (MapmyIndia)** Enterprise Vector SDK, Live Traffic ETA, eLoc/DIGIPIN + Offline PWA cache | **Mappls Web Vector SDK (`Static Key`) + Live Traffic + Mappls Route ETA API + Mappls Pin (eLoc)** + Offline IndexedDB cached-route fallback when Airplane Mode is toggled | **100% Live (Free Tier)** |
| **Shadow Voice AI** | 108/112 SIP Trunk + Bhashini IndicConformer | Odia/Hindi audio mic/file upload -> **Bhashini / Groq Whisper + Gemini Flash JSON Triage** + **"Kill AI" Chaos Switch** | **100% Live** |
| **Rakshak & Rah-Veer** | 93,000 STA volunteers + BSNL/Exotel IVR | Real **PostGIS 2 km query** (25 seeded Odisha volunteers) + **Redis `SETNX` Lock** + **WhatsApp Cloud API / SMS** + **Signed QR Rah-Veer PDF** | **100% Live** |
| **Hospital Capability** | All 30 districts' DHHs + private ERs + live IVR | Seeded real Odisha hospitals (DHH Bhadrak, SCB Cuttack, empanelled private ERs) + **6h Redis TTL** + **Simulated 10s Auto-IVR modal** | **100% Live** |
| **e-DAR & TMS 2.0** | Live NIC API Setu & NHA TMS 2.0 production | Real **Transactional Outbox + Retry Queue** + **Local Mock e-DAR/TMS Server** (real schema) + fast-forward **0h/12h/18h SLA** + **"Server Down" Offline PDF** | **Adapter + Mock** |
| **Phase-2 Hardware** | Physical Solar LoRaWAN poles & i3MS GPS | Ready `/api/v1/iot/webhook` ingestion stub + Chaos Panel simulator button | **API Stub** |

---

## 6. Exact Tech Stack & 100% Free APIs (Updated with Mappls)

| Layer | Technology / Free Service | Free Tier / Source | Exact Role in PranaSetu MVP |
| :--- | :--- | :--- | :--- |
| **Maps, Traffic & Routing (Primary)** | **Mappls (MapmyIndia) Web Vector SDK v3.0 + Route ETA API + Mappls Pin (eLoc)** | `auth.mappls.com/console` (₹1,000 free credit / 50k free req/mo, no credit card) | Live Odisha vector maps, real-time highway traffic layer, accurate Indian rural/highway ETA, 6-char Mappls Pin for unaddressed rural crash spots |
| **Offline Map Fallback** | **PWA Cached Route Polyline + Static Tile Cache (Serwist + Dexie.js)** | 100% Free Open Source | Activates automatically when `!navigator.onLine` (Airplane Mode / tribal dead zones) so 108 crew never sees a blank screen |
| **Frontend (4 Portals + PWA)** | **Next.js 15 (React 19, TypeScript) + Tailwind CSS + Shadcn UI** | Vercel Free Tier (`vercel.com`) | Hosts `/command`, `/ambulance` (Offline PWA), `/hospital`, and `/police` |
| **Backend Orchestrator** | **Python 3.12 + FastAPI + Pydantic v2 + WebSockets + APScheduler** | Render / Railway Free Tier | Modular Monolith FSM, Mappls OAuth2 ETA client, Circuit Breakers, Outbox Worker |
| **Spatial Database** | **PostgreSQL 16 + PostGIS** | Supabase / Neon Free Tier | `ST_DWithin(2000m)` Rakshak search, Hospitals, Incidents, `outbox_events` |
| **Real-Time Cache & Locks** | **Redis 7 (GEO, TTL, SETNX, Pub/Sub)** | Upstash Free Tier | Live 108 GPS, 6-hour Hospital TTL, Rakshak atomic lock, Mappls OAuth token cache |
| **Odia / Hindi Voice AI** | **Bhashini ULCA API** / **Groq Whisper + Gemini 2.5 Flash** | `bhashini.gov.in` / `aistudio.google.com` | Shadow-mode audio transcription + strict JSON trauma tagging |
| **WhatsApp & 2G SMS** | **Meta WhatsApp Cloud API** + **Twilio / Fast2SMS Trial** | `developers.facebook.com` / `twilio.com` | Zero-app Rakshak alerts + 160-byte offline SMS intake |
| **Govt Health Sandbox** | **ABDM Sandbox (HFR / ABHA QR)** | `sandbox.abdm.gov.in` | Real Indian govt sandbox for facility registry & QR registration flow |

---

## 7. Users, RBAC vs. Zero-Login Matrix & 3-Tier Admin Control

### 3-Tier Sovereign Admin Hierarchy
* **Tier 1 — State Super Admin (STA + Health Dept, Odisha):** Sovereign data owner (DPDP Act), hospital approvals, state SLA rules.
* **Tier 2 — District Admin (Collector + CDMO + SP):** Supreme district authority, monthly District Lethality Scorecard, DMF pilot owner.
* **Tier 3 — Local Node Admins (Hospital Nodal Officer / Thana IIC / 108 Fleet Manager):** Local shift rosters and crew PINs.
* **Platform Maintainer (Your Startup):** **Zero-PII Access** (server uptime, bug fixes, API adapters only).

### Access Control Matrix (Who Needs RBAC vs. Zero-Login)
| User Role | Login Requirement | Access Scope & Emergency Authority |
| :--- | :--- | :--- |
| **Bystander / Victim** | **Zero-Login** (Call / SMS / Web SOS) | Report crash, view own ambulance ETA link & ₹25k Rah-Veer receipt |
| **Rakshak Volunteer (93k)** | **Zero-Login** (Whitelisted WhatsApp/SMS + 30m signed token) | Active 2 km crash pin + audio first-aid; auto-expires on case close |
| **Hospital ER Shift Update** | **Zero-Login** (WhatsApp Quick-Reply / 10s Auto-IVR) | Update CT/Blood/Anesthetist/ICU status without opening a portal |
| **108 Ambulance Crew** | **RBAC: Device-Bound PIN** (Offline PWA) | Active case + **Clinical Override Authority** (divert if patient crashes) |
| **108 / 112 Dispatcher** | **RBAC: SSO + 2FA** | Live crashes, Mappls map, Shadow AI + **Final Dispatch Authority** |
| **Hospital ER Desk / Doctor** | **RBAC: Role Login + 2FA** | Pre-Arrival Alarm, **Cashless PM-RAHAT Admit Authority**, Rah-Veer QR scan |
| **Odisha Police (IIC/SDPO/SP)** | **RBAC: Govt SSO** | Jurisdiction e-DAR drafts + **1-Click Legal Verification & 12h/18h Escalation** |
| **District Collector** | **RBAC: Gov Email + 2FA** | Aggregated District Lethality Scorecard (no raw patient PII) |

---

## 8. Exact MVP Inputs, Outputs & Data Flows

### Input Contracts
1. **Machine-First Sensor JSON (`POST /api/v1/intake/sensor`):** `{ source: "PHONE_MEMS|CCTV_IEMS|I3MS_TRUCK|LORA_SOS", lat, lng, mappls_eloc, g_force, confidence, timestamp_utc }`
2. **2G Offline SMS Packet (`POST /api/v1/intake/sms-webhook`):** `PS1|21.0574,86.4963|HEAD|2|A7F2` (160-byte fallback)
3. **Odia/Hindi Voice Stream (`POST /api/v1/intake/voice`):** Audio -> Shadow AI JSON `{ is_genuine_emergency, trauma_type, victim_count, landmark }`

### Core Routing & Scoring Output
1. **Mappls Live ETA Call:** FastAPI fetches cached Mappls OAuth2 token from Redis -> calls `apis.mappls.com/advancedmaps/v1/{token}/route_eta/driving/{amb_lng},{amb_lat};{hosp_lng},{hosp_lat}` (fallback to straight-line/cached speed if offline).
2. **Hard Clinical Gate:** For `HEAD` injury, filter out hospitals where `ttl_expired` OR `ct_scan_active == False` OR `anesthetist_on_duty == False` OR `icu_beds < 1`. If none pass, trigger **10s Auto-IVR ER Confirm**.
3. **Deterministic Ranking Formula:**
   `Score(H) = 0.50 * (1 / mappls_eta_min) + 0.25 * capability_match + 0.15 * pm_rahat_empanelled + 0.10 * er_load_free`
4. **Outputs Dispatched in Parallel:**
   * **WhatsApp/SMS** -> 3 nearest Rakshaks (2 km PostGIS + Redis `SETNX` lock) with Mappls Pin navigation link.
   * **WebSocket (`WSS`)** -> Command Center Mappls map + 108 Crew PWA + Locked Hospital ER Pre-Arrival Alarm.
   * **Transactional Outbox** -> Auto-filled e-DAR draft -> Police 1-Click Verify -> NHA TMS 2.0 10-Day Payout + Signed ₹25k Rah-Veer PDF.

---

## 9. UI/UX Design System & Experience Guidelines

* **Visual Language:** High-contrast emergency command aesthetic (Zero clutter, 1-tap primary actions for high-stress ER/ambulance environments).
* **Color Palette:**
  * Deep Command Navy `#0B1221` (Command Center dark mode)
  * Golden-Hour Amber `#F5A623` (60-min live countdown timers & highway alerts)
  * Live Medical Teal `#00D4B6` (Verified Green hospitals, active routes, heartbeat)
  * Alert Coral `#FF4D4F` (High-severity crash, closed ICU strike-through, 12h/18h SLA breach)
* **4 Role-Based UX Rules:**
  * `/command`: Full-screen **Mappls Live Traffic Map** + top-right **Chaos Mode Switchboard** (4 red switches: *Kill 4G*, *Kill Voice AI*, *Close DHH Bhadrak ICU*, *Kill e-DAR Server*) + live event stream.
  * `/ambulance`: Oversized thumb-friendly buttons (48px+ targets), big offline status banner, 1-tap `HEAD`/`BLEEDING` tags, and live G-Force Phone Sensor demo tab.
  * `/hospital`: Audio buzzer + flashing Pre-Arrival ETA card, 4 giant ON/OFF shift toggles with visible `TTL: 5h 42m` badge, and 1-tap QR Scanner.
  * `/police`: Minimal inbox of pre-filled e-DAR cards with a single green **1-Click Verify** button and color-coded SLA escalation pills (`0h IIC` -> `12h SDPO` -> `18h SP`).

---

## 10. 8-Day Hackathon Execution Roadmap (14 Dec – 22 Dec 2026)

| Date | Day | Exact Deliverables |
| :--- | :--- | :--- |
| **14 Dec** | Day 1 | Finalize PRD & Figma wireframes; create Supabase (PostGIS) + Upstash (Redis) accounts; seed 15 real Odisha hospitals (Bhadrak, Keonjhar, Cuttack, Nuapada) + 25 Rakshak coordinates; initialize Next.js 15 & FastAPI repos. |
| **15 Dec** | Day 2 | Build FastAPI Modular Monolith core: Incident FSM, PostGIS 2 km Rakshak query, Redis `SETNX` lock, 6h Hospital TTL, and Deterministic Trauma Scoring Engine. |
| **16 Dec** | Day 3 | Integrate **Mappls (MapmyIndia) Web Vector SDK + Live Traffic + Route ETA API** (once credentials are generated) + build Offline PWA cached-route fallback (`Serwist` + `Dexie.js`). |
| **17 Dec** | Day 4 | Build Machine-First Layer 1 triggers: Phone `DeviceMotionEvent` (>4G + 10s cancel timer), CCTV Crash Video trigger, 160-byte SMS webhook, and Shadow Odia/Hindi Voice AI (Bhashini/Gemini Flash) with 0ms bypass. |
| **18 Dec** | Day 5 | Build `/hospital` ER Desk (WebSocket Pre-Arrival Alarm, 4-toggle TTL, Auto-IVR confirm modal, QR Rah-Veer PDF generator) and WhatsApp/SMS Rakshak simulator. |
| **19 Dec** | Day 6 | Build `/police` 1-Click e-DAR Verification portal, Transactional Outbox + DLQ retry worker, fast-forward 0h/12h/18h SLA escalation, offline signed PDF fallback, and District Collector Lethality Scorecard. |
| **20 Dec** | Day 7 | Wire the **Chaos Mode Switchboard** on `/command`; deploy Frontend to Vercel and Backend to Render/Railway; run end-to-end Airplane Mode + Server-Down stress tests. |
| **21 Dec** | Day 8 | Polish 12-slide Pitch Deck (with PranaSetu logo & Master Flowchart), record 3-minute Chaos Mode backup demo video, and rehearse tough Judge Q&A. |
| **22 Dec** | Submit | Final live URL check, GitHub README cleanup, and hackathon submission. |
