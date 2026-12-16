"use client";

import { use, useCallback, useEffect, useState } from "react";
import { CheckCircle2, MapPin, ShieldAlert, Volume2 } from "lucide-react";
import { apiFetch } from "@/lib/api";

interface RakshakAssignment {
  volunteer: { id: string; full_name: string; zone: string };
  incident: {
    id: string;
    case_code: string;
    district: string;
    lat: number;
    lng: number;
    trauma_type: string;
    victim_count: number;
    already_claimed_by?: string | null;
  };
  first_aid_steps: string[];
}

export default function RakshakTokenPage({
  params,
}: {
  params: Promise<{ token: string }>;
}) {
  const { token } = use(params);
  const [data, setData] = useState<RakshakAssignment | null>(null);
  const [handover, setHandover] = useState<{qr_png_base64:string;handover_text:string}|null>(null);
  const [status, setStatus] = useState("");
  const [error, setError] = useState("");

  const load = useCallback(async () => {
    try {
      const res = await apiFetch<RakshakAssignment>(`/api/v1/rakshak/token/${token}`);
      setData(res);
    } catch (e) {
      setError(e instanceof Error ? e.message : "Expired or invalid 30m Rakshak link");
    }
  }, [token]);

  useEffect(() => {
    load();
  }, [load]);

  const claimLock = async () => {
    setError("");
    try {
      const res = await apiFetch<{ full_name: string }>("/api/v1/rakshak/claim", {
        method: "POST",
        body: JSON.stringify({ token }),
      });
      setStatus(`LOCK WON (${res.full_name}): You are the verified first responder!`);
      load();
    } catch (e) {
      setError(e instanceof Error ? e.message : "Already claimed");
    }
  };

  const markArrived = async () => {
    await apiFetch("/api/v1/rakshak/arrived", {
      method: "POST",
      body: JSON.stringify({ token }),
    });
    setStatus("Marked ARRIVED AT SCENE — ER will issue ₹25,000 Rah-Veer QR at handover.");
  };

  const speakGuide = () => {
    if (!data || typeof window === "undefined" || !("speechSynthesis" in window)) return;
    const u = new SpeechSynthesisUtterance(data.first_aid_steps.join(" "));
    u.rate = 0.95;
    window.speechSynthesis.speak(u);
  };

  if (error && !data) {
    return (
      <main className="mx-auto max-w-lg px-4 py-12">
        <div className="rounded-2xl border border-[#FF4D4F] bg-[#111B2E] p-6 text-center text-sm text-[#FF4D4F]">
          {error}
        </div>
      </main>
    );
  }

  return (
    <main className="mx-auto max-w-lg space-y-4 px-4 py-6">
      <div className="rounded-2xl border border-[#00D4B6]/40 bg-[#111B2E] p-5">
        <div className="text-xs font-extrabold uppercase text-[#00D4B6]">
          Zero-Login Rakshak Responder (30m Signed Link)
        </div>
        <h1 className="mt-1 text-xl font-black text-white">
          {data?.volunteer.full_name || "Loading..."}
        </h1>
        <p className="text-xs text-slate-400">Zone: {data?.volunteer.zone}</p>
      </div>

      {data && (
        <div className="space-y-4 rounded-2xl border border-[#233354] bg-[#111B2E] p-5">
          <div className="flex items-center justify-between">
            <span className="rounded bg-[#FF4D4F] px-2.5 py-1 text-xs font-black text-white">
              {data.incident.case_code}
            </span>
            <span className="text-xs font-bold text-[#F5A623]">
              Trauma: {data.incident.trauma_type} ({data.incident.victim_count} victims)
            </span>
          </div>

          <div className="flex items-center gap-2 text-xs text-slate-300">
            <MapPin className="h-4 w-4 text-[#00D4B6]" />
            {data.incident.district}: {data.incident.lat.toFixed(4)}, {data.incident.lng.toFixed(4)}
          </div>

          <div className="rounded-xl border border-[#233354] bg-[#17233B] p-3">
            <div className="mb-2 flex items-center justify-between">
              <span className="text-xs font-extrabold text-[#F5A623]">
                3-Step Golden-Hour First-Aid Guide
              </span>
              <button
                onClick={speakGuide}
                className="flex items-center gap-1 rounded bg-[#0B1221] px-2 py-1 text-[11px] font-bold text-[#00D4B6]"
              >
                <Volume2 className="h-3.5 w-3.5" /> Audio Play
              </button>
            </div>
            <ul className="space-y-1.5 text-xs text-slate-200">
              {data.first_aid_steps.map((st, idx) => (
                <li key={idx}>{st}</li>
              ))}
            </ul>
          </div>

          {status && (
            <div className="flex items-center gap-2 rounded-xl bg-[#00D4B6]/15 p-3 text-xs font-bold text-[#00D4B6]">
              <CheckCircle2 className="h-4 w-4" /> {status}
            </div>
          )}
          {error && (
            <div className="flex items-center gap-2 rounded-xl bg-[#FF4D4F]/15 p-3 text-xs font-bold text-[#FF4D4F]">
              <ShieldAlert className="h-4 w-4" /> {error}
            </div>
          )}

          <a className="block rounded-lg border border-[#00D4B6] p-3 text-center text-sm" href={`https://maps.mappls.com/?lat=${data.incident.lat}&lng=${data.incident.lng}`} target="_blank" rel="noreferrer">Navigate to crash location</a>
          <button className="min-h-12 w-full rounded-lg border border-[#233354]" onClick={async()=>{await apiFetch("/api/v1/rakshak/decline",{method:"POST",body:JSON.stringify({token})});setStatus("Assignment declined");}}>Decline alert</button>
          <div className="grid grid-cols-2 gap-2.5">
            <button
              onClick={claimLock}
              className="min-h-[48px] rounded-xl bg-[#00D4B6] text-xs font-black text-[#0B1221]"
            >
              Accept assignment
            </button>
            <button
              onClick={markArrived}
              className="min-h-[48px] rounded-xl bg-[#F5A623] text-xs font-black text-[#0B1221]"
            >
              REACHED CRASH SPOT
            </button>
          </div>
          <button className="min-h-12 w-full rounded-xl border border-[#00D4B6] text-sm" onClick={async()=>{const result=await apiFetch<{qr_png_base64:string;handover_text:string}>("/api/v1/rakshak/handover",{method:"POST",body:JSON.stringify({token})});setHandover(result);}}>Show ER handover QR</button>
          {handover&&<div className="space-y-2"><img src={`data:image/png;base64,${handover.qr_png_base64}`} alt="Signed responder handover QR" className="mx-auto h-56 w-56 bg-white p-2"/><label className="grid gap-2 text-xs">Handover text (camera fallback)<textarea readOnly value={handover.handover_text} className="h-24 rounded bg-[#17233B] p-2"/></label></div>}
        </div>
      )}
    </main>
  );
}
