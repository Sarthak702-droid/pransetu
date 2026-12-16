"use client";
import { use, useEffect, useState } from "react";
import { apiFetch } from "@/lib/api";
export default function TrackingPage({params}:{params:Promise<{token:string}>}) {
  const {token}=use(params);
  const [data,setData]=useState<{case_code:string;state:string;ambulance:string|null;hospital_name:string|null;hospital_eta_min:number;admitted:boolean}|null>(null);
  const [error,setError]=useState("");
  useEffect(()=>{const load=()=>apiFetch<typeof data>(`/api/v1/track/${token}`).then(setData).catch(e=>setError(e.message));load();const t=setInterval(load,5000);return()=>clearInterval(t);},[token]);
  return <main className="mx-auto max-w-lg space-y-4 p-6"><h1 className="text-2xl font-bold">Your emergency response</h1>{error&&<p role="alert">{error}</p>}{data&&<div className="space-y-3 rounded-xl border border-[#00D4B6] p-6"><h2 className="text-xl">{data.case_code}</h2><p>Status: {data.state}</p><p>108 unit: {data.ambulance || "Awaiting dispatcher assignment"}</p><p>Trauma ER: {data.hospital_name || "Readiness confirmation pending"}</p><p>{data.admitted ? "Patient handed over to the ER" : `Crash-to-ER travel estimate: ${data.hospital_eta_min || "Pending"} min`}</p><p className="text-xs text-slate-400">This link expires after 24 hours. Travel estimate is distinct from ambulance pickup ETA.</p></div>}</main>;
}
