"use client";
import { use, useEffect, useState } from "react";
import { apiFetch } from "@/lib/api";
import type { HospitalCap } from "@/lib/types";
export default function ShiftQuickReply({params}:{params:Promise<{token:string}>}){
  const {token}=use(params);const [hospital,setHospital]=useState<HospitalCap|null>(null);const [status,setStatus]=useState("");
  useEffect(()=>{apiFetch<HospitalCap>(`/api/v1/hospital-shift/${token}`).then(setHospital).catch(e=>setStatus(e.message));},[token]);
  return <main className="mx-auto max-w-lg space-y-5 p-6"><h1 className="text-2xl font-bold">ER shift quick reply</h1><p className="text-sm text-slate-400">Signed link with six-hour expiry. Updates only this ER readiness; no case records are accessible.</p>{hospital&&<><h2 className="text-lg">{hospital.name}</h2><div className="grid grid-cols-2 gap-3">{([['CT scan','ct_scan_active'],['Blood bank','blood_bank_active'],['Anesthetist','anesthetist_on_duty'],['ICU beds','icu_beds_available']] as const).map(([label,key])=><button key={key} className={`min-h-24 rounded-xl border-2 p-4 text-left ${hospital[key]?'border-[#00D4B6]':'border-[#FF4D4F]'}`} onClick={async()=>{const value=key==='icu_beds_available'?(hospital[key]?0:1):!hospital[key];try{const res=await apiFetch<{hospital:HospitalCap}>(`/api/v1/hospital-shift/${token}`,{method:'POST',body:JSON.stringify({...hospital,[key]:value})});setHospital(res.hospital);setStatus('Readiness saved; six-hour TTL renewed.');}catch(e){setStatus(e instanceof Error?e.message:'Update failed');}}}>{label}<br/>{hospital[key]?'Ready':'Unavailable'}</button>)}</div></>}<p role="status" className="text-sm text-[#F5A623]">{status}</p></main>;
}
