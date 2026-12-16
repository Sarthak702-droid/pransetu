"use client";

import Link from "next/link";
import { useState } from "react";
import { Ambulance, CheckCircle2, Radio } from "lucide-react";
import { apiFetch } from "@/lib/api";

export default function BystanderSosPage() {
  const [location, setLocation] = useState<{lat:number;lng:number}|null>(null);
  const [locationMessage, setLocationMessage] = useState("Share GPS or choose the labelled demo location.");
  const [trauma, setTrauma] = useState("HEAD");
  const [victims, setVictims] = useState(1);
  const [result, setResult] = useState<{
    case_code: string;
    ambulance: string | null;
    hospital: { name: string; eta_min: number } | null; tracking_url: string;
  } | null>(null);
  const [busy, setBusy] = useState(false);

  const sendSos = async () => {
    if (!location) {setLocationMessage("Choose your location before sending SOS.");return;}
    setBusy(true);
    try {
      const res = await apiFetch<{
        case_code: string;
        ambulance: string | null;
        hospital: { name: string; eta_min: number } | null; tracking_url: string;
      }>("/api/v1/intake/web-sos", {
        method: "POST",
        body: JSON.stringify({
          ...location,
          trauma_type: trauma,
          victim_count: victims,
          note: "Bystander Zero-Login Web SOS",
        }),
      });
      setResult(res);
    } finally {
      setBusy(false);
    }
  };

  return (
    <main className="mx-auto max-w-lg space-y-5 px-4 py-8">
      <div className="rounded-2xl border border-[#FF4D4F]/50 bg-[#111B2E] p-6 text-center">
        <div className="mx-auto mb-3 grid h-14 w-14 place-items-center rounded-full bg-[#FF4D4F]/20 text-[#FF4D4F]">
          <Radio className="h-7 w-7" />
        </div>
        <h1 className="text-2xl font-black text-white">Zero-Login Highway Web SOS</h1>
        <p className="mt-1 text-xs text-slate-400">
          Report a crash without an account. This sandbox uses seeded emergency units.
        </p>

        <div className="mt-5 space-y-3 text-sm">
          <p role="status">{locationMessage}</p>
          <button className="min-h-12 w-full rounded-xl border border-[#00D4B6]" onClick={()=>navigator.geolocation?.getCurrentPosition(p=>{setLocation({lat:p.coords.latitude,lng:p.coords.longitude});setLocationMessage(`GPS: ${p.coords.latitude.toFixed(4)}, ${p.coords.longitude.toFixed(4)}`);},e=>setLocationMessage(`GPS unavailable: ${e.message}. Choose the demo location to test.`),{enableHighAccuracy:true,timeout:10000})}>Use my GPS location</button>
          <button className="min-h-12 w-full rounded-xl border border-[#F5A623]" onClick={()=>{setLocation({lat:21.0574,lng:86.4963});setLocationMessage("Demo location: Bhadrak NH-16 (21.0574, 86.4963)");}}>Use Bhadrak demo location</button>
        </div>
        <div className="mt-5 grid grid-cols-3 gap-2">
          {["HEAD", "BLEEDING", "POLYTRAUMA"].map((t) => (
            <button
              key={t}
              onClick={() => setTrauma(t)}
              className={`min-h-[48px] rounded-xl border text-xs font-black ${
                trauma === t
                  ? "border-[#FF4D4F] bg-[#FF4D4F] text-white"
                  : "border-[#233354] bg-[#17233B] text-slate-200"
              }`}
            >
              {t}
            </button>
          ))}
        </div>

        <div className="mt-4 flex items-center justify-between rounded-xl bg-[#17233B] px-4 py-3 text-xs">
          <span className="font-bold text-slate-300">Victims Injured:</span>
          <div className="flex gap-2">
            {[1, 2, 3, 4].map((n) => (
              <button
                key={n}
                onClick={() => setVictims(n)}
                className={`h-8 w-8 rounded-lg font-black ${
                  victims === n ? "bg-[#F5A623] text-[#0B1221]" : "bg-[#0B1221] text-slate-300"
                }`}
              >
                {n}
              </button>
            ))}
          </div>
        </div>

        <button
          disabled={busy}
          onClick={sendSos}
          className="mt-5 min-h-[56px] w-full rounded-2xl bg-[#FF4D4F] text-base font-black text-white shadow-[0_0_24px_rgba(255,77,79,0.4)] hover:brightness-110 disabled:opacity-50"
        >
          {busy ? "DISPATCHING 108 & RAKSHAK..." : "TRIGGER INSTANT GOLDEN-HOUR SOS"}
        </button>
      </div>

      {result && (
        <div className="space-y-2 rounded-2xl border border-[#00D4B6] bg-[#00D4B6]/10 p-5 text-xs">
          <div className="flex items-center gap-2 text-sm font-black text-[#00D4B6]">
            <CheckCircle2 className="h-5 w-5" /> DISPATCH CONFIRMED: {result.case_code}
          </div>
          <div className="flex items-center gap-2 text-white">
            <Ambulance className="h-4 w-4 text-[#F5A623]" />
            108 Ambulance: <strong>{result.ambulance || "Awaiting available unit"}</strong> (Crash-to-ER estimate{" "}
            {result.hospital?.eta_min || "Pending"} min)
          </div>
          <Link className="block text-[#00D4B6] underline" href={result.tracking_url}>Open your private case tracking link</Link>
          <div className="text-slate-300">Locked Trauma ER: {result.hospital?.name || "Awaiting readiness confirmation"}</div>
        </div>
      )}
    </main>
  );
}
