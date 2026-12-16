"use client";

import { useCallback, useEffect, useState } from "react";
import { BellRing, CheckCircle2, PhoneCall, QrCode, ShieldCheck } from "lucide-react";
import { HandoverScanner } from "@/components/HandoverScanner";
import { API_BASE, apiFetch, downloadPdf, readSession } from "@/lib/api";
import type { HospitalCap, IncidentItem } from "@/lib/types";
import { usePranaSocket } from "@/lib/ws";

export default function HospitalErPage() {
  const [hospitals, setHospitals] = useState<(HospitalCap & {fetched_at?:number})[]>([]);
  const [selectedId, setSelectedId] = useState("HOSP-BHD-DHH");
  const [incidents, setIncidents] = useState<IncidentItem[]>([]);
  const [alarmBanner, setAlarmBanner] = useState<string | null>(null);
  const [ivrModal, setIvrModal] = useState(false);
  const [shiftUrl,setShiftUrl]=useState("");
  const [scannerOpen, setScannerOpen] = useState(false);
  const [ivrSeconds, setIvrSeconds] = useState(10);
  const [now, setNow] = useState(0);
  useEffect(()=>{const t=setInterval(()=>setNow(Date.now()),1000);return()=>clearInterval(t);},[]);
  useEffect(()=>{if(!ivrModal){setIvrSeconds(10);return;} const t=setInterval(()=>setIvrSeconds(s=>Math.max(0,s-1)),1000);return()=>clearInterval(t);},[ivrModal]);
  const [qrResult, setQrResult] = useState<{
    receipt_id: string;
    responder_name: string;
    qr_png_base64: string;
    pdf_url: string;
  } | null>(null);

  const load = useCallback(async () => {
    try {
      const [hRes, iRes] = await Promise.all([
        apiFetch<{ hospitals: HospitalCap[] }>("/api/v1/hospitals"),
        apiFetch<{ incidents: IncidentItem[] }>("/api/v1/incidents"),
      ]);
      setHospitals(hRes.hospitals.map(h=>({...h, fetched_at:Date.now()})));
      const own = readSession()?.facility_id;
      if (own) setSelectedId(own);
      setIncidents(iRes.incidents);
    } catch {
      // ignore
    }
  }, []);

  const playSirenBeep = () => {
    try {
      const ctx = new AudioContext();
      const osc = ctx.createOscillator();
      const gain = ctx.createGain();
      osc.type = "triangle";
      osc.frequency.setValueAtTime(880, ctx.currentTime);
      gain.gain.setValueAtTime(0.08, ctx.currentTime);
      osc.connect(gain);
      gain.connect(ctx.destination);
      osc.start();
      osc.stop(ctx.currentTime + 0.28);
    } catch {
      // audio policy
    }
  };

  useEffect(() => {
    load();
  }, [load]);

  usePranaSocket(
    useCallback(
      (ev) => {
        if (ev.type === "AUTO_IVR_REQUIRED" && ev.payload.confirmation_required) setIvrModal(true);
        if (ev.type === "ER_PRE_ARRIVAL_ALARM") {
          const p = ev.payload as {
            case_code?: string;
            hospital_name?: string;
            eta_min?: number;
            trauma_type?: string;
            auto_ivr_triggered?: boolean;
          };
          setAlarmBanner(
            `PRE-ARRIVAL ALARM: ${p.case_code} (${p.trauma_type}) arriving at ${p.hospital_name} in ${p.eta_min} min!`
          );
          if (p.auto_ivr_triggered) setIvrModal(true);
          playSirenBeep();
        }
        load();
      },
      [load]
    )
  );

  const hosp = hospitals.find((h) => h.hospital_id === selectedId) || hospitals[0];
  const activeInc =
    incidents.find((i) => i.hospital?.id === hosp?.hospital_id) || incidents[0] || null;

  const toggleCap = async (
    field: "ct_scan_active" | "blood_bank_active" | "anesthetist_on_duty" | "icu"
  ) => {
    if (!hosp) return;
    const next = {
      ct_scan_active: field === "ct_scan_active" ? !hosp.ct_scan_active : hosp.ct_scan_active,
      blood_bank_active: field === "blood_bank_active" ? !hosp.blood_bank_active : hosp.blood_bank_active,
      anesthetist_on_duty:
        field === "anesthetist_on_duty" ? !hosp.anesthetist_on_duty : hosp.anesthetist_on_duty,
      icu_beds_available:
        field === "icu" ? (hosp.icu_beds_available > 0 ? 0 : 4) : hosp.icu_beds_available,
      er_load_pct: hosp.er_load_pct,
    };
    await apiFetch(`/api/v1/hospitals/${hosp.hospital_id}/capabilities`, {
      method: "POST",
      body: JSON.stringify(next),
    });
    load();
  };

  const confirmAutoIvr = async () => {
    if (!hosp) return;
    await apiFetch(`/api/v1/hospitals/${hosp.hospital_id}/ivr-confirm`, { method: "POST" });
    setIvrModal(false);
    load();
  };

  const admitPmRahat = async () => {
    if (!activeInc) return;
    await apiFetch(`/api/v1/incidents/${activeInc.id}/admit`, { method: "POST" });
    load();
  };

  const scanRahVeerQr = async (handoverToken: string) => {
    if (!activeInc) return;
    const res = await apiFetch<{
      receipt_id: string;
      responder_name: string;
      qr_png_base64: string;
      pdf_url: string;
    }>(`/api/v1/incidents/${activeInc.id}/rah-veer`, {
      method: "POST",
      body: JSON.stringify({
        handover_token: handoverToken,
        responder_name: activeInc.assigned_rakshak?.full_name || "Subrat Mohanty (Rakshak)",
        responder_phone: activeInc.assigned_rakshak?.phone || "+919437000101",
      }),
    });
    setQrResult(res);
    setScannerOpen(false);
    load();
  };

  const remaining = hosp ? Math.max(0,hosp.ttl_remaining_sec-Math.floor((now-(hosp.fetched_at||now))/1000)) : 0;
  const ttlHours = Math.floor(remaining/3600);
  const ttlMins = Math.floor((remaining%3600)/60);

  return (
    <main className="mx-auto max-w-6xl space-y-5 px-4 py-6">
      {alarmBanner && (
        <div className="flex items-center justify-between gap-3 rounded-2xl border-2 border-[#FF4D4F] bg-[#FF4D4F]/20 p-4">
          <div className="flex items-center gap-3 text-sm font-black text-white">
            <BellRing className="h-6 w-6 animate-bounce text-[#FF4D4F]" />
            {alarmBanner}
          </div>
          <button
            onClick={() => setAlarmBanner(null)}
            className="rounded-lg bg-[#0B1221] px-3 py-1.5 text-xs font-bold text-white"
          >
            Acknowledge
          </button>
        </div>
      )}

      {/* Hospital Selector + Live 6h TTL Badge */}
      <div className="flex flex-wrap items-center justify-between gap-3 rounded-2xl border border-[#233354] bg-[#111B2E] p-5">
        <div>
          <h1 className="text-xl font-black text-white">Hospital ER Trauma Desk</h1>
          <p className="text-xs text-slate-400">
            Zero-clutter 4-toggle shift truth + ₹1.5L PM-RAHAT Cashless Admit + ₹25k Rah-Veer QR
          </p>
        </div>
        <div className="flex flex-wrap items-center gap-3">
          <select
            value={selectedId}
            onChange={(e) => setSelectedId(e.target.value)}
            className="rounded-xl border border-[#233354] bg-[#17233B] px-3 py-2 text-xs font-bold text-white"
          >
            {hospitals.map((h) => (
              <option key={h.hospital_id} value={h.hospital_id}>
                {h.name} ({h.district})
              </option>
            ))}
          </select>
          <span
            className={`rounded-full px-3 py-1.5 font-mono text-xs font-black ${
              hosp?.ttl_valid
                ? "bg-[#00D4B6]/15 text-[#00D4B6]"
                : "bg-[#FF4D4F]/20 text-[#FF4D4F]"
            }`}
          >
            {hosp?.ttl_valid ? `TTL: ${ttlHours}h ${ttlMins}m` : "TTL EXPIRED"}
          </span>
          <button
            onClick={() => setIvrModal(true)}
            className="flex items-center gap-1 rounded-xl border border-[#F5A623] bg-[#F5A623]/15 px-3 py-2 text-xs font-bold text-[#F5A623]"
          >
            <PhoneCall className="h-3.5 w-3.5" /> 10s Auto-IVR Modal
          </button>
        </div>
      </div>

      <div className="flex flex-wrap gap-3 text-sm"><button className="min-h-12 rounded-lg border border-[#00D4B6] px-4" onClick={async()=>{if(hosp){const r=await apiFetch<{shift_url:string}>(`/api/v1/hospitals/${hosp.hospital_id}/shift-link`,{method:"POST"});setShiftUrl(r.shift_url);}}}>Create zero-login shift quick-reply link</button>{shiftUrl&&<a className="self-center text-[#00D4B6] underline" target="_blank" rel="noreferrer" href={shiftUrl}>Open signed shift reply</a>}</div>
      {/* 4 Giant Shift Toggles */}
      {hosp && (
        <div className="grid grid-cols-2 gap-3 lg:grid-cols-4">
          {[
            { label: "CT Scan Machine", on: hosp.ct_scan_active, field: "ct_scan_active" as const },
            { label: "Blood Bank Stock", on: hosp.blood_bank_active, field: "blood_bank_active" as const },
            { label: "On-Duty Anesthetist", on: hosp.anesthetist_on_duty, field: "anesthetist_on_duty" as const },
            { label: `Trauma ICU (${hosp.icu_beds_available} beds)`, on: hosp.icu_beds_available > 0, field: "icu" as const },
          ].map((btn) => (
            <button
              key={btn.field}
              onClick={() => toggleCap(btn.field)}
              className={`min-h-[96px] rounded-2xl border-2 p-4 text-left transition ${
                btn.on
                  ? "border-[#00D4B6] bg-[#00D4B6]/15"
                  : "border-[#FF4D4F] bg-[#FF4D4F]/15"
              }`}
            >
              <div className="text-xs font-bold uppercase text-slate-300">{btn.label}</div>
              <div className={`mt-2 text-2xl font-black ${btn.on ? "text-[#00D4B6]" : "text-[#FF4D4F]"}`}>
                {btn.on ? "ON / READY" : "OFF / CLOSED"}
              </div>
            </button>
          ))}
        </div>
      )}

      {/* Pre-Arrival Card + PM-RAHAT + Rah-Veer QR */}
      <div className="grid gap-4 md:grid-cols-2">
        <section className="space-y-3 rounded-2xl border border-[#233354] bg-[#111B2E] p-5">
          <h2 className="text-sm font-extrabold uppercase text-[#F5A623]">
            Incoming / Active Golden-Hour Case
          </h2>
          {activeInc ? (
            <>
              <div className="rounded-xl border border-[#233354] bg-[#17233B] p-4">
                <div className="flex items-center justify-between">
                  <span className="text-lg font-black text-white">{activeInc.case_code}</span>
                  <span className="rounded-full bg-[#00D4B6]/15 px-3 py-0.5 text-xs font-bold text-[#00D4B6]">
                    {activeInc.state}
                  </span>
                </div>
                <div className="mt-2 text-xs text-slate-300">
                  Trauma: <strong>{activeInc.trauma_type}</strong> &bull; GCS:{" "}
                  <strong>{activeInc.gcs_score}</strong> &bull; Ambulance:{" "}
                  <strong>{activeInc.ambulance?.call_sign || "OD-108"}</strong> (ETA{" "}
                  {activeInc.route_eta_min}m)
                </div>
                <div className="mt-1 text-xs text-slate-400">
                  Locked ER: {activeInc.hospital?.name} (HFR: {activeInc.hospital?.abdm_hfr_id})
                </div>
              </div>

              <div className="grid gap-2.5 sm:grid-cols-2">
                <button
                  onClick={admitPmRahat}
                  disabled={activeInc.pm_rahat_admitted}
                  className="flex min-h-[52px] items-center justify-center gap-2 rounded-xl bg-[#00D4B6] px-4 text-xs font-black text-[#0B1221] disabled:opacity-60"
                >
                  <ShieldCheck className="h-4 w-4" />
                  {activeInc.pm_rahat_admitted
                    ? "PM-RAHAT ₹1.5L ADMITTED"
                    : "1-TAP ₹1.5L PM-RAHAT ADMIT"}
                </button>
                <button
                  onClick={() => setScannerOpen(true)}
                  disabled={!activeInc.pm_rahat_admitted}
                  className="flex min-h-[52px] items-center justify-center gap-2 rounded-xl bg-[#F5A623] px-4 text-xs font-black text-[#0B1221]"
                >
                  <QrCode className="h-4 w-4" /> ISSUE ₹25K RAH-VEER QR
                </button>
              </div>
            </>
          ) : (
            <p className="text-xs text-slate-400">
              No active crash incident yet. Trigger one from /command or /ambulance.
            </p>
          )}
        </section>

        {/* Signed ₹25k Rah-Veer Certificate */}
        <section className="rounded-2xl border border-[#233354] bg-[#111B2E] p-5">
          <h2 className="mb-3 text-sm font-extrabold uppercase text-[#00D4B6]">
            Signed ₹25,000 Rah-Veer Good Samaritan Receipt
          </h2>
          {qrResult ? (
            <div className="flex flex-wrap items-center gap-4 rounded-xl border border-[#00D4B6]/40 bg-[#17233B] p-4">
              <img
                src={`data:image/png;base64,${qrResult.qr_png_base64}`}
                alt="Signed Rah-Veer QR"
                className="h-32 w-32 rounded-lg bg-white p-1.5"
              />
              <div className="space-y-1.5 text-xs">
                <div className="flex items-center gap-1 font-black text-[#00D4B6]">
                  <CheckCircle2 className="h-4 w-4" /> {qrResult.receipt_id}
                </div>
                <div className="text-white">Responder: {qrResult.responder_name}</div>
                <div className="font-bold text-[#F5A623]">Reward: ₹25,000 (PranaSetu demo proof)</div>
                <a
                  href="#" onClick={e => { e.preventDefault(); downloadPdf(qrResult.pdf_url); }}
                  target="_blank"
                  rel="noreferrer"
                  className="mt-2 inline-block rounded-lg bg-[#00D4B6] px-3 py-1.5 font-black text-[#0B1221]"
                >
                  Download Signed PDF Receipt
                </a>
              </div>
            </div>
          ) : (
            <div className="rounded-xl border border-dashed border-[#233354] p-6 text-center text-xs text-slate-400">
              Click <strong>ISSUE ₹25K RAH-VEER QR</strong> when Rakshak or bystander hands over the
              victim to mint an HMAC-SHA256 signed QR &amp; PDF receipt.
            </div>
          )}
        </section>
      </div>

      {scannerOpen && <HandoverScanner onScan={scanRahVeerQr} onClose={()=>setScannerOpen(false)}/>}
      {/* 10s Auto-IVR Confirmation Modal */}
      {ivrModal && (
        <div className="fixed inset-0 z-50 grid place-items-center bg-black/75 p-4">
          <div className="max-w-md rounded-2xl border-2 border-[#F5A623] bg-[#111B2E] p-6">
            <div className="text-xs font-extrabold uppercase text-[#F5A623]">
              Auto-IVR simulation · {ivrSeconds > 0 ? `${ivrSeconds}s response window` : "No response — dispatcher follow-up required"}
            </div>
            <h3 className="mt-1 text-lg font-black text-white">
              &ldquo;Namaskar! Head Trauma Ambulance arriving in 8 min. Press 1 to Confirm CT + Anesthetist + ICU Ready.&rdquo;
            </h3>
            <p className="mt-2 text-xs text-slate-400">
              Triggered automatically when primary DHH ICU is closed/expired to guarantee zero blind
              referrals under Odisha&apos;s Dec 10, 2026 empanelled private hospital rule.
            </p>
            <div className="mt-5 flex gap-3">
              <button
                onClick={confirmAutoIvr} disabled={ivrSeconds === 0}
                className="flex-1 rounded-xl bg-[#00D4B6] py-3 text-xs font-black text-[#0B1221]"
              >
                PRESS 1: CONFIRM ER READY
              </button>
              <button
                onClick={() => setIvrModal(false)}
                className="rounded-xl border border-[#233354] px-4 py-3 text-xs font-bold text-slate-300"
              >
                Dismiss
              </button>
            </div>
          </div>
        </div>
      )}
    </main>
  );
}
