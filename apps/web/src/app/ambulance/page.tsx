"use client";

import { useCallback, useEffect, useState, useRef } from "react";
import {
  Activity,
  AlertOctagon,
  CloudOff,
  Navigation,
  RefreshCw,
  Smartphone,
  Wifi,
} from "lucide-react";
import { PranaMap } from "@/components/map/PranaMap";
import { apiFetch, readSession } from "@/lib/api";
import { offlineDb, sensorDb } from "@/lib/db";
import type { AmbulanceItem, HospitalCap, IncidentItem } from "@/lib/types";

export default function AmbulancePwaPage() {
  const gpsWatch = useRef<number | null>(null);
  const [gpsActive,setGpsActive]=useState(false);
  useEffect(()=>()=>{if(gpsWatch.current!==null)navigator.geolocation.clearWatch(gpsWatch.current);},[]);
  const syncing = useRef(false);
  const [chaosOffline, setChaosOffline] = useState(false);
  const [online, setOnline] = useState(true);
  const [incidents, setIncidents] = useState<IncidentItem[]>([]);
  const [hospitals, setHospitals] = useState<HospitalCap[]>([]);
  const [ambulances, setAmbulances] = useState<AmbulanceItem[]>([]);
  const [queuedCount, setQueuedCount] = useState(0);
  const [statusMsg, setStatusMsg] = useState("108 Crew PWA Active — Route & Vitals IndexedDB Cached");

  // Vitals form
  const [traumaType, setTraumaType] = useState("HEAD");
  const [gcs, setGcs] = useState(7);
  const [bp, setBp] = useState("90/60");
  const [spo2, setSpo2] = useState(91);
  const [rating, setRating] = useState(4);
  const [overrideHospitalId, setOverrideHospitalId] = useState("");

  // Phone MEMS Accelerometer (>4G + 10s cancel timer)
  const [gForce, setGForce] = useState(1.0);
  const [countdown, setCountdown] = useState<number | null>(null);
  const [sensorArmed, setSensorArmed] = useState(false);

  const syncOfflineQueue = useCallback(async () => {
    if (syncing.current || chaosOffline) return;
    syncing.current = true;
    try {
    const sensors = await sensorDb.sensors.toArray();
    if (navigator.onLine) for (const item of sensors) {
      try { await apiFetch("/api/v1/intake/sensor", {method:"POST", body:JSON.stringify(item.payload)}); if(item.id) await sensorDb.sensors.delete(item.id); }
      catch { break; }
    }
    const pending = await offlineDb.offlineMutations.where("synced").equals(0).toArray();
    setQueuedCount(pending.length);
    if (!navigator.onLine || pending.length === 0) return;

    let syncedNow = 0;
    for (const item of pending) {
      try {
        await apiFetch(`/api/v1/incidents/${item.incident_id}/vitals`, {
          method: "POST",
          body: JSON.stringify(item.payload),
        });
        if (item.id) await offlineDb.offlineMutations.update(item.id, { synced: 1 });
        syncedNow += 1;
      } catch {
        break;
      }
    }
    const rem = await offlineDb.offlineMutations.where("synced").equals(0).count();
    setQueuedCount(rem);
    if (syncedNow > 0) {
      setStatusMsg(`Auto-synced ${syncedNow} offline vitals update(s) to Command Grid!`);
    }
    } finally { syncing.current = false; }
  }, [chaosOffline]);

  const loadData = useCallback(async () => {
    try {
      const [iRes, hRes, aRes] = await Promise.all([
        apiFetch<{ incidents: IncidentItem[] }>("/api/v1/incidents"),
        apiFetch<{ hospitals: HospitalCap[] }>("/api/v1/hospitals"),
        apiFetch<{ ambulances: AmbulanceItem[] }>("/api/v1/ambulances"),
      ]);
      setIncidents(iRes.incidents);
      setHospitals(hRes.hospitals);
      setAmbulances(aRes.ambulances);

      // Persist active incident into Dexie IndexedDB for Airplane Mode survival
      for (const inc of iRes.incidents.slice(0, 5)) {
        await offlineDb.cachedIncidents.put({
          id: inc.id,
          snapshot: inc,
          case_code: inc.case_code,
          district: inc.district,
          lat: inc.lat,
          lng: inc.lng,
          trauma_type: inc.trauma_type,
          state: inc.state,
          route_eta_min: inc.route_eta_min,
          route_source: inc.route_source,
          route_polyline: inc.route_polyline,
          hospital_name: inc.hospital?.name || "Salandi Trauma ER",
          hospital_lat: inc.hospital?.lat,
          hospital_lng: inc.hospital?.lng,
          updated_at: Date.now(),
        });
      }
    } catch {
      const cached = await offlineDb.cachedIncidents.toArray();
      // Cache writes refresh older cases too. Preserve dispatch order across offline reloads.
      cached.sort((a, b) =>
        (b.snapshot?.created_at ? Date.parse(b.snapshot.created_at) : b.updated_at) -
        (a.snapshot?.created_at ? Date.parse(a.snapshot.created_at) : a.updated_at));
      if (cached.length) {
        setIncidents(
          cached.filter(c => c.snapshot?.ambulance?.id === readSession()?.unit_id).map((c) => (c.snapshot || {
            id: c.id,
            case_code: c.case_code,
            source: "OFFLINE_DEXIE",
            device_id: "108-TAB",
            district: c.district,
            lat: c.lat,
            lng: c.lng,
            mappls_eloc: "BHD108",
            g_force: 5.2,
            trauma_type: c.trauma_type,
            gcs_score: 7,
            victim_count: 1,
            state: c.state,
            voice_transcript: "",
            voice_ai_bypassed: false,
            route_eta_min: c.route_eta_min,
            route_source: "OFFLINE_CACHE",
            route_polyline: c.route_polyline,
            routing_notes: ["Loaded from Dexie.js IndexedDB Offline Store"],
            pm_rahat_admitted: false,
            pm_rahat_amount_inr: 150000,
            hospital: {
              id: "CACHED",
              name: c.hospital_name,
              tier: "PRIVATE_EMPANELLED",
              lat: c.hospital_lat || 21.0845,
              lng: c.hospital_lng || 86.548,
              mappls_eloc: "BHD204",
              abdm_hfr_id: "",
            },
            rakshak_pings: [],
            rah_veer_receipts: [],
            timeline: [],
          }))
        );
      }
    }
    setQueuedCount(await offlineDb.offlineMutations.where("synced").equals(0).count());
  }, []);

  useEffect(() => {
    setOnline(navigator.onLine);
    const onUp = () => {
      setOnline(true);
      syncOfflineQueue().then(loadData);
    };
    const onDown = () => setOnline(false);
    window.addEventListener("online", onUp);
    window.addEventListener("offline", onDown);
    loadData();
    syncOfflineQueue();
    const poll = setInterval(() => { if (navigator.onLine) { loadData(); syncOfflineQueue(); } }, 10000);
    return () => {
      clearInterval(poll);
      window.removeEventListener("online", onUp);
      window.removeEventListener("offline", onDown);
    };
  }, [loadData, syncOfflineQueue]);

  // DeviceMotionEvent > 4G real sensor listener
  useEffect(() => {
    if (!sensorArmed) return;
    const handler = (e: DeviceMotionEvent) => {
      const acc = e.accelerationIncludingGravity;
      if (!acc) return;
      const total = Math.sqrt((acc.x || 0) ** 2 + (acc.y || 0) ** 2 + (acc.z || 0) ** 2) / 9.81;
      setGForce(Number(total.toFixed(2)));
      if (total > 4.0 && countdown === null) {
        setCountdown(10);
      }
    };
    window.addEventListener("devicemotion", handler);
    return () => window.removeEventListener("devicemotion", handler);
  }, [sensorArmed, countdown]);

  const impact = useRef(4.6);
  useEffect(() => { if (gForce > impact.current) impact.current = gForce; }, [gForce]);

  // 10s false-alarm countdown
  useEffect(() => {
    if (countdown === null) return;
    if (countdown <= 0) {
      setCountdown(null);
      setSensorArmed(false);
      const sensorPayload = {request_id:crypto.randomUUID(),source:"PHONE_MEMS", device_id:`PHONE-${crypto.randomUUID()}`, lat:21.0574, lng:86.4963, g_force:impact.current, confidence:0.95, trauma_type:"HEAD", gcs_score:6};
      apiFetch<{ case_code: string }>("/api/v1/intake/sensor", {
        method: "POST",
        body: JSON.stringify(sensorPayload),
      })
        .then((res) => {
          setStatusMsg(`MEMS >4G Auto-Dispatched ${res.case_code} after 10s check!`);
          loadData();
        })
        .catch(async () => { await sensorDb.sensors.add({payload:sensorPayload, created_at:Date.now()}); setStatusMsg("Offline crash saved locally. It will be sent when connectivity returns."); });
      return;
    }
    const t = setTimeout(() => setCountdown((c) => (c !== null ? c - 1 : null)), 1000);
    return () => clearTimeout(t);
  }, [countdown, loadData]);

  const active = incidents[0] || null;

  const submitVitals = async () => {
    if (!active) return;
    const payload = {
      mutation_id: crypto.randomUUID(),
      trauma_type: traumaType,
      gcs_score: gcs,
      bp,
      spo2,
      hospital_rating: rating,
      notes: "108 Paramedic En-Route Update",
    };

    if (!navigator.onLine || chaosOffline) {
      await offlineDb.offlineMutations.add({
        incident_id: active.id,
        payload,
        created_at: Date.now(),
        synced: 0,
      });
      setQueuedCount(await offlineDb.offlineMutations.where("synced").equals(0).count());
      setStatusMsg("AIRPLANE MODE: Vitals saved to IndexedDB queue — will auto-sync on 4G return!");
      return;
    }

    try {
      await apiFetch(`/api/v1/incidents/${active.id}/vitals`, {
        method: "POST",
        body: JSON.stringify(payload),
      });
      setStatusMsg("Vitals & 2-sec hospital arrival rating synced live!");
      loadData();
    } catch {
      await offlineDb.offlineMutations.add({
        incident_id: active.id,
        payload,
        created_at: Date.now(),
        synced: 0,
      });
      setQueuedCount(await offlineDb.offlineMutations.where("synced").equals(0).count());
      setStatusMsg("Network unreachable — vitals queued safely in IndexedDB!");
    }
  };

  const triggerClinicalOverride = async () => {
    if (!active) return;
    await apiFetch(`/api/v1/incidents/${active.id}/reroute`, {
      method: "POST",
      body: JSON.stringify({
        target_hospital_id: overrideHospitalId || null,
        reason: "108 Crew Clinical Override — Patient Crashed En-Route",
      }),
    });
    setStatusMsg("Clinical Override executed — ER pre-arrival alarm re-targeted!");
    loadData();
  };

  return (
    <main className="mx-auto max-w-5xl space-y-4 px-4 py-5">
      {/* Big Offline / Online Status Banner */}
      <div
        className={`flex flex-wrap items-center justify-between gap-3 rounded-2xl border-2 p-4 ${
          online
            ? "border-[#00D4B6]/50 bg-[#00D4B6]/10"
            : "border-[#F5A623] bg-[#F5A623]/15"
        }`}
      >
        <div className="flex items-center gap-3">
          {online ? (
            <Wifi className="h-6 w-6 text-[#00D4B6]" />
          ) : (
            <CloudOff className="h-6 w-6 text-[#F5A623]" />
          )}
          <div>
            <div className="text-sm font-black text-white">
              {online
                ? "108 AMBULANCE PWA — ONLINE (OD-108-BHD-01)"
                : "AIRPLANE / DEAD-ZONE MODE — OFFLINE INDEXEDDB ACTIVE"}
            </div>
            <div className="text-xs text-slate-300">{statusMsg}</div>
          </div>
        </div>
        <div className="flex items-center gap-2">
          <span className="rounded-lg bg-[#0B1221] px-3 py-1.5 text-xs font-bold text-[#F5A623]">
            Queued Sync: {queuedCount}
          </span>
          <button
            onClick={() => syncOfflineQueue().then(loadData)}
            className="flex min-h-[48px] items-center gap-1.5 rounded-xl bg-[#00D4B6] px-4 text-xs font-black text-[#0B1221]"
          >
            <RefreshCw className="h-4 w-4" /> Sync Now
          </button>
        </div>
      </div>

      <div className="flex flex-wrap gap-3">
        <button className="min-h-12 rounded-xl border border-[#00D4B6] px-4 text-sm" onClick={()=>{
          if(gpsWatch.current!==null){navigator.geolocation.clearWatch(gpsWatch.current);gpsWatch.current=null;setGpsActive(false);return;}
          let last=0;
          const unit=readSession()?.unit_id;
          if(!unit){setStatusMsg("Sign in as an assigned crew unit to share GPS.");return;}
          gpsWatch.current=navigator.geolocation.watchPosition(p=>{if(Date.now()-last<10000)return;last=Date.now();apiFetch(`/api/v1/ambulances/${unit}/gps`,{method:"POST",body:JSON.stringify({lat:p.coords.latitude,lng:p.coords.longitude})}).catch(()=>setStatusMsg("GPS update could not reach command. Last known position retained."));},e=>{setStatusMsg(e.message);setGpsActive(false);},{enableHighAccuracy:true});setGpsActive(true);
        }}>{gpsActive?"Stop sharing crew GPS":"Share live crew GPS"}</button>
        <button className="min-h-12 rounded-xl border border-[#F5A623] px-4 text-sm text-[#F5A623]" onClick={() => setChaosOffline(v=>!v)}>{chaosOffline ? "Restore demo connectivity" : "Simulate offline crew tablet"}</button>
        <button disabled={!active} className="min-h-12 rounded-xl border border-[#FF4D4F] px-4 text-sm" onClick={async()=>{if(active){await apiFetch(`/api/v1/incidents/${active.id}/road-blocked`,{method:"POST"});setStatusMsg("Road blockage reported to dispatcher");}}}>Road blocked</button>
      </div>
      {/* Cached Map / Offline Vector HUD */}
      <PranaMap
        hospitals={hospitals}
        ambulances={ambulances}
        incidents={incidents}
        activeIncident={active}
        offlineMode={!online || chaosOffline}
        heightClass="h-[320px]"
      />

      <div className="grid gap-4 md:grid-cols-2">
        {/* Oversized 1-Tap Vitals & Clinical Override */}
        <section className="space-y-3 rounded-2xl border border-[#233354] bg-[#111B2E] p-4">
          <div className="flex items-center justify-between">
            <h2 className="flex items-center gap-2 text-sm font-extrabold text-white">
              <Activity className="h-4 w-4 text-[#00D4B6]" /> 1-Tap Paramedic Vitals &amp; Override
            </h2>
            <span className="font-mono text-xs text-[#F5A623]">
              {active?.case_code || "No Active Case"}
            </span>
          </div>

          <div className="grid grid-cols-3 gap-2">
            {["HEAD", "BLEEDING", "POLYTRAUMA"].map((tag) => (
              <button
                key={tag}
                onClick={() => setTraumaType(tag)}
                className={`min-h-[48px] rounded-xl border text-xs font-black ${
                  traumaType === tag
                    ? "border-[#FF4D4F] bg-[#FF4D4F] text-white"
                    : "border-[#233354] bg-[#17233B] text-slate-200"
                }`}
              >
                {tag}
              </button>
            ))}
          </div>

          <div className="grid grid-cols-3 gap-2 text-xs">
            <label className="rounded-lg bg-[#17233B] p-2">
              <span className="text-slate-400">GCS (3-15)</span>
              <input
                type="number"
                value={gcs}
                onChange={(e) => setGcs(Number(e.target.value))}
                className="mt-1 w-full bg-transparent text-base font-black text-white outline-none"
              />
            </label>
            <label className="rounded-lg bg-[#17233B] p-2">
              <span className="text-slate-400">BP</span>
              <input
                value={bp}
                onChange={(e) => setBp(e.target.value)}
                className="mt-1 w-full bg-transparent text-base font-black text-white outline-none"
              />
            </label>
            <label className="rounded-lg bg-[#17233B] p-2">
              <span className="text-slate-400">SpO2 %</span>
              <input
                type="number"
                value={spo2}
                onChange={(e) => setSpo2(Number(e.target.value))}
                className="mt-1 w-full bg-transparent text-base font-black text-white outline-none"
              />
            </label>
          </div>

          <div className="flex items-center justify-between rounded-lg bg-[#17233B] p-2.5 text-xs">
            <span className="font-bold text-slate-300">2-Sec ER Readiness Rating:</span>
            <div className="flex gap-1.5">
              {[1, 2, 3, 4, 5].map((star) => (
                <button
                  key={star}
                  onClick={() => setRating(star)}
                  className={`h-8 w-8 rounded-lg font-black ${
                    rating >= star ? "bg-[#F5A623] text-[#0B1221]" : "bg-[#0B1221] text-slate-400"
                  }`}
                >
                  {star}
                </button>
              ))}
            </div>
          </div>

          <button
            onClick={submitVitals}
            className="min-h-[52px] w-full rounded-xl bg-[#00D4B6] text-sm font-black text-[#0B1221] hover:brightness-110"
          >
            {online ? "SYNC VITALS TO LOCKED ER" : "QUEUE VITALS OFFLINE (DEXIE.JS)"}
          </button>

          <div className="border-t border-[#233354] pt-3">
            <div className="mb-2 text-xs font-bold text-[#FF4D4F]">
              Clinical Override Authority (Divert En-Route)
            </div>
            <div className="flex gap-2">
              <select
                value={overrideHospitalId}
                onChange={(e) => setOverrideHospitalId(e.target.value)}
                className="min-h-[48px] flex-1 rounded-xl border border-[#233354] bg-[#17233B] px-3 text-xs font-bold text-white"
              >
                <option value="">Auto-Select Best Ready Trauma ER</option>
                {hospitals.map((h) => (
                  <option key={h.hospital_id} value={h.hospital_id}>
                    {h.name}
                  </option>
                ))}
              </select>
              <button
                onClick={triggerClinicalOverride}
                className="flex min-h-[48px] items-center gap-1 rounded-xl bg-[#FF4D4F] px-4 text-xs font-black text-white"
              >
                <Navigation className="h-4 w-4" /> DIVERT
              </button>
            </div>
          </div>
        </section>

        {/* Real Phone MEMS Accelerometer (>4G + 10s check) */}
        <section className="space-y-3 rounded-2xl border border-[#233354] bg-[#111B2E] p-4">
          <div className="flex items-center justify-between">
            <h2 className="flex items-center gap-2 text-sm font-extrabold text-white">
              <Smartphone className="h-4 w-4 text-[#F5A623]" /> Machine-First Phone MEMS (&gt;4G)
            </h2>
            <span className="font-mono text-sm font-black text-[#00D4B6]">{gForce} G</span>
          </div>
          <p className="text-xs text-slate-400">
            Uses browser <code>DeviceMotionEvent</code> accelerometer. Any impact &gt;4.0G starts a
            10-second false-alarm check before automatically triggering Odisha 108 orchestration.
          </p>

          {countdown !== null ? (
            <div className="rounded-xl border-2 border-[#FF4D4F] bg-[#FF4D4F]/20 p-4 text-center">
              <div className="text-xs font-extrabold uppercase text-[#FF4D4F]">
                HIGH-G IMPACT DETECTED! AUTO-SOS IN
              </div>
              <div className="my-2 text-4xl font-black text-white">{countdown}s</div>
              <button
                onClick={() => setCountdown(null)}
                className="min-h-[48px] w-full rounded-xl bg-white text-sm font-black text-[#0B1221]"
              >
                I AM SAFE — CANCEL FALSE ALARM
              </button>
            </div>
          ) : (
            <div className="space-y-2.5">
              <button
                onClick={async () => {
                  if (sensorArmed) { setSensorArmed(false); return; }
                  if (!("DeviceMotionEvent" in window)) {setStatusMsg("Motion sensor unavailable on this device; use the labelled demo impact."); return;}
                  const motion = DeviceMotionEvent as typeof DeviceMotionEvent & {requestPermission?: () => Promise<string>};
                  if (motion.requestPermission && await motion.requestPermission() !== "granted") {setStatusMsg("Motion permission denied");return;}
                  setSensorArmed(true);
                }}
                className={`min-h-[48px] w-full rounded-xl border text-xs font-black ${
                  sensorArmed
                    ? "border-[#00D4B6] bg-[#00D4B6]/15 text-[#00D4B6]"
                    : "border-[#233354] bg-[#17233B] text-white"
                }`}
              >
                {sensorArmed ? "ARMED: SHAKE PHONE >4G TO TRIGGER" : "ARM LIVE DEVICE ACCELEROMETER"}
              </button>
              <button
                onClick={() => {
                  setGForce(5.4);
                  setCountdown(10);
                }}
                className="flex min-h-[52px] w-full items-center justify-center gap-2 rounded-xl bg-[#F5A623] text-sm font-black text-[#0B1221]"
              >
                <AlertOctagon className="h-5 w-5" /> SIMULATE 5.4G CRASH IMPACT (10s CHECK)
              </button>
            </div>
          )}
        </section>
      </div>
    </main>
  );
}
