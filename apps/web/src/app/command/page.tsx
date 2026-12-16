"use client";

import Link from "next/link";
import { useCallback, useEffect, useState } from "react";
import { Activity, AlertCircle, BarChart3, Clock, ExternalLink, Mic, Video } from "lucide-react";
import { ChaosSwitchboard } from "@/components/chaos/ChaosSwitchboard";
import { PranaMap } from "@/components/map/PranaMap";
import { CollectorScorecard } from "@/components/CollectorScorecard";
import { MediaIntake } from "@/components/intake/MediaIntake";
import { apiFetch, readSession } from "@/lib/api";
import type { AmbulanceItem, ChaosSwitches, HospitalCap, IncidentItem } from "@/lib/types";
import { usePranaSocket } from "@/lib/ws";

interface ScorecardData {
  baseline_state_lethality_2025: number;
  baseline_state_lethality_2026_ytd: number;
  india_avg_lethality: number;
  nuapada_peak_lethality: number;
  idle_dmf_eligible_cr: number;
  road_safety_fund_cr: number;
  districts: {
    district: string;
    live_incidents: number;
    avg_eta_min: number;
    pm_rahat_admitted: number;
    edar_verified: number;
    sla_breaches_18h: number;
    closed_icu_flags: number;
  }[];
}

export default function CommandCenterPage() {
  if (readSession()?.role === "COLLECTOR") return <CollectorScorecard/>;
  return <OperationalCommand/>;
}

function OperationalCommand() {
  const [hospitals, setHospitals] = useState<HospitalCap[]>([]);
  const [ambulances, setAmbulances] = useState<AmbulanceItem[]>([]);
  const [incidents, setIncidents] = useState<IncidentItem[]>([]);
  const [switches, setSwitches] = useState<ChaosSwitches>({
    kill_4g: false,
    kill_voice_ai: false,
    close_bhadrak_icu: false,
    kill_edar_server: false,
  });
  const [scorecard, setScorecard] = useState<ScorecardData | null>(null);
  const [logs, setLogs] = useState<string[]>([
    "PranaSetu Command Grid initialized — Odisha NH-16/NH-55 corridors monitored.",
  ]);
  const [dispatchUnit,setDispatchUnit]=useState("");
  const [cctvActive, setCctvActive] = useState(false);

  const pushLog = useCallback((msg: string) => {
    const ts = new Date().toLocaleTimeString();
    setLogs((prev) => [`[${ts}] ${msg}`, ...prev].slice(0, 25));
  }, []);

  const refreshAll = useCallback(async () => {
    try {
      const [hRes, aRes, iRes, cRes, sRes] = await Promise.all([
        apiFetch<{ hospitals: HospitalCap[] }>("/api/v1/hospitals"),
        apiFetch<{ ambulances: AmbulanceItem[] }>("/api/v1/ambulances"),
        apiFetch<{ incidents: IncidentItem[] }>("/api/v1/incidents"),
        apiFetch<{ switches: ChaosSwitches }>("/api/v1/chaos"),
        apiFetch<ScorecardData>("/api/v1/police/scorecard"),
      ]);
      setHospitals(hRes.hospitals);
      setAmbulances(aRes.ambulances);
      setIncidents(iRes.incidents);
      setSwitches(cRes.switches);
      setScorecard(sRes);
    } catch {
      // ignore offline
    }
  }, []);

  useEffect(() => {
    refreshAll();
  }, [refreshAll]);

  usePranaSocket(
    useCallback(
      (ev) => {
        pushLog(`WS ${ev.type}: ${JSON.stringify(ev.payload).slice(0, 110)}`);
        refreshAll();
      },
      [pushLog, refreshAll]
    )
  );

  const activeIncident = incidents[0] || null;

  const triggerCctvCvCrash = async () => {
    setCctvActive(true);
    setTimeout(async () => {
      await apiFetch("/api/v1/intake/sensor", {
        method: "POST",
        body: JSON.stringify({
          source: "CCTV_IEMS",
          device_id: "OD-NH16-CAM-042",
          lat: 21.0574,
          lng: 86.4963,
          mappls_eloc: "BHD108",
          g_force: 6.1,
          confidence: 0.97,
          trauma_type: "HEAD",
          gcs_score: 6,
          victim_count: 2,
        }),
      });
      setCctvActive(false);
      pushLog("CCTV simulator event sent to orchestration.");
      refreshAll();
    }, 900);
  };

  return (
    <main className="mx-auto max-w-[1560px] space-y-4 px-4 py-4">
      <h1 className="text-xl font-bold">Odisha emergency command</h1>
      <ChaosSwitchboard switches={switches} onRefresh={refreshAll} onLog={pushLog} />

      <div className="grid gap-4 lg:grid-cols-12">
        {/* Left: Live Map + Hospital Capability Matrix */}
        <div className="space-y-4 lg:col-span-8">
          <PranaMap
            hospitals={hospitals}
            ambulances={ambulances}
            incidents={incidents}
            activeIncident={activeIncident}
            offlineMode={switches.kill_4g}
            heightClass="h-[440px]"
          />

          {activeIncident && <div className="flex flex-wrap items-center gap-3 rounded-xl border border-[#233354] p-4"><label className="text-sm">Dispatcher assignment <select className="min-h-12 rounded bg-[#17233B] px-3" value={dispatchUnit} onChange={e=>setDispatchUnit(e.target.value)}><option value="">Select available unit</option>{ambulances.filter(a=>a.status==="AVAILABLE").map(a=><option value={a.id} key={a.id}>{a.call_sign}</option>)}</select></label><button disabled={!dispatchUnit || activeIncident.pm_rahat_admitted} className="min-h-12 rounded-lg bg-[#F5A623] px-4 text-sm font-bold text-[#0B1221] disabled:opacity-40" onClick={async()=>{await apiFetch(`/api/v1/incidents/${activeIncident.id}/dispatch`,{method:"POST",body:JSON.stringify({unit_id:dispatchUnit,reason:"Dispatcher final assignment"})});setDispatchUnit("");refreshAll();}}>Assign / reassign 108</button></div>}
          {/* Active Incident & Routing Decision Breakdown */}
          {activeIncident && (
            <div className="rounded-xl border border-[#233354] bg-[#111B2E] p-4">
              <div className="flex flex-wrap items-center justify-between gap-2">
                <div className="flex items-center gap-2">
                  <span className="rounded bg-[#FF4D4F] px-2 py-0.5 text-xs font-black text-white">
                    {activeIncident.case_code}
                  </span>
                  <span className="text-sm font-extrabold text-white">
                    {activeIncident.district} ({activeIncident.source}) &bull; {activeIncident.trauma_type}
                  </span>
                </div>
                <span className="rounded-full bg-[#00D4B6]/15 px-3 py-0.5 text-xs font-bold text-[#00D4B6]">
                  STATE: {activeIncident.state} &bull; ETA {activeIncident.route_eta_min}m ({activeIncident.route_source})
                </span>
              </div>

              <div className="mt-3 grid gap-3 md:grid-cols-2">
                <div className="rounded-lg border border-[#233354] bg-[#17233B] p-3">
                  <div className="text-[11px] font-bold uppercase text-[#F5A623]">
                    Deterministic Trauma Routing Audit
                  </div>
                  <ul className="mt-1.5 space-y-1 text-xs">
                    {activeIncident.routing_notes.map((n, i) => (
                      <li
                        key={i}
                        className={n.startsWith("REJECTED") ? "text-[#FF4D4F] line-through" : "text-[#00D4B6]"}
                      >
                        {n}
                      </li>
                    ))}
                  </ul>
                </div>

                <div className="rounded-lg border border-[#233354] bg-[#17233B] p-3">
                  <div className="text-[11px] font-bold uppercase text-[#00D4B6]">
                    Zero-App Rakshak 2 km Pings (Redis SETNX Ready)
                  </div>
                  <div className="mt-1.5 space-y-1.5">
                    {activeIncident.rakshak_pings.map((p) => (
                      <div
                        key={p.volunteer_id}
                        className="flex items-center justify-between text-xs text-slate-200"
                      >
                        <span>
                          {p.full_name} ({Math.round(p.distance_m)}m · {p.channel})
                        </span>
                        <Link
                          href={p.magic_link}
                          className="flex items-center gap-1 font-bold text-[#F5A623] hover:underline"
                        >
                          Open Link <ExternalLink className="h-3 w-3" />
                        </Link>
                      </div>
                    ))}
                    {activeIncident.assigned_rakshak && (
                      <div className="mt-1 rounded bg-[#00D4B6]/15 px-2 py-1 text-[11px] font-bold text-[#00D4B6]">
                        LOCKED BY: {activeIncident.assigned_rakshak.full_name}
                      </div>
                    )}
                  </div>
                </div>
              </div>
            </div>
          )}

          {/* Hospital Capability Matrix */}
          <div className="rounded-xl border border-[#233354] bg-[#111B2E] p-4">
            <div className="mb-3 flex items-center justify-between">
              <h2 className="text-sm font-extrabold text-white">
                Odisha Live Hospital Capability Matrix (6h Redis TTL)
              </h2>
              <span className="text-xs text-slate-400">{hospitals.length} Seeded Facilities</span>
            </div>
            <div className="grid gap-2 sm:grid-cols-2 xl:grid-cols-3">
              {hospitals.slice(0, 6).map((h) => {
                const closed = !h.anesthetist_on_duty || h.icu_beds_available < 1 || !h.ttl_valid;
                const ttlHours = Math.floor(h.ttl_remaining_sec / 3600);
                const ttlMins = Math.floor((h.ttl_remaining_sec % 3600) / 60);
                return (
                  <div
                    key={h.hospital_id}
                    className={`rounded-lg border p-3 text-xs ${
                      closed
                        ? "border-[#FF4D4F]/70 bg-[#FF4D4F]/10"
                        : "border-[#233354] bg-[#17233B]"
                    }`}
                  >
                    <div className={`font-extrabold ${closed ? "text-[#FF4D4F] line-through" : "text-white"}`}>
                      {h.name}
                    </div>
                    <div className="mt-1 flex items-center justify-between text-[11px] text-slate-400">
                      <span>{h.district} &bull; {h.tier}</span>
                      <span className="font-mono text-[#F5A623]">
                        TTL {ttlHours}h {ttlMins}m
                      </span>
                    </div>
                    <div className="mt-2 flex flex-wrap gap-1 text-[10px] font-bold">
                      <span className={h.ct_scan_active ? "text-[#00D4B6]" : "text-[#FF4D4F]"}>
                        CT:{h.ct_scan_active ? "ON" : "OFF"}
                      </span>
                      <span>&bull;</span>
                      <span className={h.anesthetist_on_duty ? "text-[#00D4B6]" : "text-[#FF4D4F]"}>
                        Anesth:{h.anesthetist_on_duty ? "ON" : "OFF"}
                      </span>
                      <span>&bull;</span>
                      <span className={h.icu_beds_available > 0 ? "text-[#00D4B6]" : "text-[#FF4D4F]"}>
                        ICU:{h.icu_beds_available}
                      </span>
                    </div>
                  </div>
                );
              })}
            </div>
          </div>
        </div>

        {/* Right: CCTV Vision Simulator, Shadow Voice AI, WS Stream & Collector Scorecard */}
        <div className="space-y-4 lg:col-span-4">
          <MediaIntake onRefresh={refreshAll}/>
          {/* CCTV Vision Simulator */}
          <div className="rounded-xl border border-[#233354] bg-[#111B2E] p-4">
            <div className="mb-2 flex items-center justify-between">
              <div className="flex items-center gap-1.5 text-xs font-extrabold uppercase text-[#F5A623]">
                <Video className="h-4 w-4" /> CCTV event simulator (NH-16 CAM-042)
              </div>
              <span className="rounded bg-[#FF4D4F]/20 px-2 py-0.5 text-[10px] font-bold text-[#FF4D4F]">
                MANUAL SIMULATOR
              </span>
            </div>
            <div className="relative flex h-32 flex-col items-center justify-center overflow-hidden rounded-lg border border-[#233354] bg-[#070C17] p-3 text-center">
              <div className="absolute left-2 top-2 font-mono text-[10px] text-[#00D4B6]">
                DEMO · 21.0574°N 86.4963°E | BHADRAK NH-16
              </div>
              <div className="text-xs font-bold text-slate-300">
                {cctvActive
                  ? "Submitting simulated CCTV intake…"
                  : "Use uploaded video above for actual frame analysis."}
              </div>
              <button
                onClick={triggerCctvCvCrash}
                className="mt-3 rounded-lg bg-[#F5A623] px-3 py-1.5 text-xs font-black text-[#0B1221] hover:brightness-110"
              >
                Send manual CCTV demo event
              </button>
            </div>
          </div>

          {/* Shadow Voice AI Monitor */}
          <div className="rounded-xl border border-[#233354] bg-[#111B2E] p-4">
            <div className="mb-2 flex items-center justify-between">
              <div className="flex items-center gap-1.5 text-xs font-extrabold uppercase text-[#00D4B6]">
                <Mic className="h-4 w-4" /> Non-Blocking Shadow Voice AI
              </div>
              <span
                className={`rounded px-2 py-0.5 text-[10px] font-black ${
                  switches.kill_voice_ai
                    ? "bg-[#FF4D4F] text-white"
                    : "bg-[#00D4B6]/20 text-[#00D4B6]"
                }`}
              >
                {switches.kill_voice_ai ? "BYPASSED (0ms HUMAN)" : "ACTIVE (ODIA/HINDI)"}
              </span>
            </div>
            <p className="rounded-lg border border-[#233354] bg-[#17233B] p-2.5 text-xs text-slate-200">
              {activeIncident?.voice_transcript ||
                "Waiting for 108/112 audio call or Odia Chaos trigger..."}
            </p>
          </div>

          {/* District Collector Lethality Scorecard */}
          {scorecard && (
            <div className="rounded-xl border border-[#233354] bg-[#111B2E] p-4">
              <div className="mb-2 flex items-center gap-1.5 text-xs font-extrabold uppercase text-white">
                <BarChart3 className="h-4 w-4 text-[#F5A623]" /> District Collector Lethality Scorecard
              </div>
              <div className="grid grid-cols-2 gap-2 text-xs">
                <div className="rounded-lg bg-[#17233B] p-2.5">
                  <div className="text-[10px] text-slate-400">Odisha Lethality</div>
                  <div className="font-black text-[#FF4D4F]">
                    {scorecard.baseline_state_lethality_2026_ytd} / 100
                  </div>
                </div>
                <div className="rounded-lg bg-[#17233B] p-2.5">
                  <div className="text-[10px] text-slate-400">Unspent DMF Eligible</div>
                  <div className="font-black text-[#00D4B6]">
                    ₹{scorecard.idle_dmf_eligible_cr.toLocaleString()} Cr
                  </div>
                </div>
              </div>
              <div className="mt-2 space-y-1.5">
                {scorecard.districts.map((d) => (
                  <div
                    key={d.district}
                    className="flex items-center justify-between rounded bg-[#17233B] px-2.5 py-1.5 text-[11px]"
                  >
                    <span className="font-bold text-white">{d.district}</span>
                    <span className="text-slate-300">
                      Cases:{d.live_incidents} · PM-RAHAT:{d.pm_rahat_admitted} · ICU Flags:
                      <strong className={d.closed_icu_flags ? "text-[#FF4D4F]" : "text-[#00D4B6]"}>
                        {d.closed_icu_flags}
                      </strong>
                    </span>
                  </div>
                ))}
              </div>
            </div>
          )}

          {/* Live WebSocket Event Stream */}
          <div className="rounded-xl border border-[#233354] bg-[#111B2E] p-4">
            <div className="mb-2 flex items-center gap-1.5 text-xs font-extrabold uppercase text-slate-300">
              <Activity className="h-4 w-4 text-[#00D4B6]" /> Real-Time Orchestration Log
            </div>
            <div className="max-h-56 space-y-1.5 overflow-y-auto font-mono text-[11px]">
              {logs.map((l, idx) => (
                <div key={idx} className="rounded bg-[#0B1221] px-2.5 py-1.5 text-slate-300">
                  {l}
                </div>
              ))}
            </div>
          </div>
        </div>
      </div>
    </main>
  );
}
