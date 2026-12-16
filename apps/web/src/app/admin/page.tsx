"use client";
import { useEffect, useCallback, useState } from "react";
import { apiFetch, readSession } from "@/lib/api";
interface Overview { access:string; district?:string; circuit?:{state:string}; hospitals:{hospital_id:string;name:string;approved:boolean}[];rosters:{id:string;name:string;district:string;zone:string;is_active:boolean}[];units:{id:string;call_sign:string;status:string}[]; }
export default function GovernancePage(){
  const [data,setData]=useState<Overview|null>(null);
  const load=useCallback(()=>apiFetch<Overview>("/api/v1/admin/overview").then(setData),[]);
  useEffect(()=>{load();},[load]);
  return <main className="mx-auto max-w-5xl space-y-5 p-6"><h1 className="text-2xl font-bold">Sovereign governance</h1><p className="text-sm text-slate-400">State approvals, district rosters and local shifts. Patient records stay in the operational desks.</p>{data&&<>
    <p className="text-[#00D4B6]">{data.access} · {data.district || "Infrastructure only"}</p>
    {data.access==="ZERO_PII"?<p>Government mock circuit: {data.circuit?.state}. No patient, responder or hospital records are available to the platform maintainer.</p>:<>
      <section className="rounded-xl border border-[#233354] p-4"><h2 className="mb-3 font-bold">Hospital approval register</h2>{data.hospitals.map(h=><div key={h.hospital_id} className="flex flex-wrap items-center justify-between gap-3 border-t border-[#233354] py-3"><span>{h.name}</span>{readSession()?.role==="STATE_ADMIN"?<button className="min-h-12 rounded-lg border border-[#F5A623] px-3 text-sm" onClick={async()=>{const reason=window.prompt("Reason for approval change");if(!reason)return;await apiFetch(`/api/v1/admin/hospitals/${h.hospital_id}/approval`,{method:"POST",body:JSON.stringify({approved:!h.approved,reason})});load();}}>{h.approved?"Suspend routing":"Approve routing"}</button>:<span>{h.approved?"Approved":"Suspended"}</span>}</div>)}</section>
      <section className="rounded-xl border border-[#233354] p-4"><h2 className="mb-3 font-bold">Rakshak shift roster</h2>{data.rosters.map(r=><div key={r.id} className="flex flex-wrap items-center justify-between gap-3 border-t border-[#233354] py-3"><span>{r.name} · {r.zone}</span><button className="min-h-12 rounded-lg border border-[#00D4B6] px-3 text-sm" onClick={async()=>{await apiFetch(`/api/v1/admin/rakshaks/${r.id}/shift`,{method:"POST",body:JSON.stringify({is_active:!r.is_active})});load();}}>{r.is_active?"On shift · End shift":"Off shift · Check in"}</button></div>)}</section>
      <section className="rounded-xl border border-[#233354] p-4"><h2 className="font-bold">108 fleet</h2>{data.units.map(u=><p key={u.id} className="py-2">{u.call_sign}: {u.status}</p>)}</section>
    </>}
  </>}</main>;
}
