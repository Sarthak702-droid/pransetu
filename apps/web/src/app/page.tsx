"use client";
import Link from "next/link";
import { useCallback, useEffect, useState } from "react";
import { PranaMap } from "@/components/map/PranaMap";
import { ChaosSwitchboard } from "@/components/chaos/ChaosSwitchboard";
import { apiFetch } from "@/lib/api";
import { usePranaSocket } from "@/lib/ws";
import type { HospitalCap, IncidentItem, AmbulanceItem, ChaosSwitches } from "@/lib/types";

export default function Console() {
  const [hospitals, setHospitals] = useState<HospitalCap[]>([]);
  const [incidents, setIncidents] = useState<IncidentItem[]>([]);
  const [ambulances, setAmbulances] = useState<AmbulanceItem[]>([]);
  const [switches, setSwitches] = useState<ChaosSwitches>({kill_4g:false,kill_voice_ai:false,close_bhadrak_icu:false,kill_edar_server:false});
  const [sms, setSms] = useState("PS1|21.0574,86.4963|HEAD|2|A7F2");
  const [message, setMessage] = useState("");
  const [busy, setBusy] = useState(false);
  const [pin, setPin] = useState("");
  const [handover, setHandover] = useState("");
  const [events, setEvents] = useState<string[]>([]);
  const refresh = useCallback(async () => {
    try {
      const [h,i,a,c] = await Promise.all([
        apiFetch<{hospitals:HospitalCap[]}>("/api/v1/hospitals"),
        apiFetch<{incidents:IncidentItem[]}>("/api/v1/incidents"),
        apiFetch<{ambulances:AmbulanceItem[]}>("/api/v1/ambulances"),
        apiFetch<{switches:ChaosSwitches}>("/api/v1/chaos")]);
      setHospitals(h.hospitals);setIncidents(i.incidents);setAmbulances(a.ambulances);setSwitches(c.switches);
    } catch(e) {setMessage(e instanceof Error ? e.message : "Connection unavailable");}
  },[]);
  useEffect(()=>{void refresh();},[refresh]);
  usePranaSocket(useCallback(ev=>{setEvents(v=>[ev.type,...v].slice(0,6));void refresh();},[refresh]));
  const active = incidents[0];
  async function intake(isSms:boolean) {
    setBusy(true);setMessage("");setHandover("");
    try {
      await apiFetch(isSms?"/api/v1/intake/sms-webhook":"/api/v1/intake/sensor",{method:"POST",body:JSON.stringify(isSms?{body:sms}:{request_id:crypto.randomUUID(),source:"PHONE_MEMS",lat:21.0574,lng:86.4963,g_force:5.4,trauma_type:"HEAD",gcs_score:7})});
      setMessage("Crash received. Dispatch and ER readiness updated.");await refresh();
    } catch(e){setMessage(e instanceof Error?e.message:"Intake failed");}finally{setBusy(false);}
  }
  async function admit() {
    if(!active?.hospital)return;
    setBusy(true);setHandover("");
    try {
      const session=await apiFetch<{access_token:string}>("/api/v1/auth/demo-session",{method:"POST",body:JSON.stringify({role:"HOSPITAL_ER",pin,facility_id:active.hospital.id})});
      const result=await apiFetch<{edar_id:string;outbox?:{deferred:number}}>(`/api/v1/incidents/${active.id}/handover`,{method:"POST",headers:{Authorization:`Bearer ${session.access_token}`}});
      setHandover(`ER handover recorded. e-DAR draft ${result.edar_id || "already created"}. ${result.outbox?.deferred ? "Government mock unavailable. Draft queued for retry." : "Government sync is sandbox simulated."}`);setPin("");await refresh();
    }catch(e){setHandover(e instanceof Error?e.message:"Handover failed");}finally{setBusy(false);}
  }
  return <main className="mx-auto max-w-[1600px] space-y-5 p-5">
    <header className="flex flex-wrap items-end justify-between gap-4"><div><h1 className="text-3xl font-bold">PranaSetu response console</h1><p className="mt-2 text-slate-300">NH-16, Bhadrak · Seeded emergency response demonstration</p></div><Link className="rounded-lg bg-blue-700 px-5 py-3 font-bold" href="/ambulance">Open ambulance PWA</Link></header>
    <div className="grid gap-5 xl:grid-cols-[.8fr_1.6fr_1fr]">
      <section className="rounded-xl border border-slate-600 bg-slate-900 p-5 space-y-5"><h2 className="text-xl font-bold">Crash intake</h2><p className="text-sm text-slate-300">Send a 5.4G phone impact near Bhadrak. Severe head trauma requires a ready ICU and CT scanner.</p><button disabled={busy} onClick={()=>intake(false)} className="w-full rounded-lg bg-red-700 p-4 font-bold disabled:opacity-50">Trigger demo crash</button><label className="block text-sm">2G SMS packet<textarea className="mt-2 min-h-28 w-full rounded-lg border border-slate-600 bg-slate-800 p-3" value={sms} onChange={e=>setSms(e.target.value)}/></label><button disabled={busy} onClick={()=>intake(true)} className="w-full rounded-lg border border-blue-400 p-3">Receive SMS</button><p role="status" className="text-sm text-blue-200">{message}</p><Link href="/command" className="block underline">Advanced dispatch tools</Link></section>
      <section className="rounded-xl border border-slate-600 bg-slate-900 p-5 space-y-4"><h2 className="text-xl font-bold">Dispatch and hospital readiness</h2><PranaMap hospitals={hospitals} ambulances={ambulances} incidents={incidents} activeIncident={active} offlineMode={switches.kill_4g} heightClass="h-[320px]"/><p className="text-sm text-slate-300">Rakshak activation searches within 2 km. Map and route fallbacks show their source.</p><ChaosSwitchboard switches={switches} onRefresh={refresh} onLog={setMessage}/><div className="max-h-40 overflow-auto space-y-2">{hospitals.map(h=><div className="flex justify-between gap-3 text-sm" key={h.hospital_id}><span>{h.name}</span><span>{h.ttl_valid && h.icu_beds_available>0 && h.anesthetist_on_duty ? `${h.icu_beds_available} ICU beds` : "Readiness unavailable"}</span></div>)}</div></section>
      <section className="rounded-xl border border-blue-500 bg-slate-900 p-5 space-y-5"><h2 className="text-xl font-bold">ER pre-arrival and handover</h2>{active?<><p className="text-lg font-bold text-blue-200">{active.case_code}</p><p>{active.hospital?.name || "No safe hospital. Dispatcher escalation required."}</p><p className="text-sm text-slate-300">{active.trauma_type} · GCS {active.gcs_score} · {active.state}</p>{active.hospital && <><p>{active.route_eta_min} min · {active.route_source}</p><label className="block text-sm">Receiving ER demo PIN<input type="password" autoComplete="off" value={pin} onChange={e=>setPin(e.target.value)} className="mt-2 w-full rounded-lg border border-slate-600 bg-slate-800 p-3"/></label><button disabled={busy||!pin||active.pm_rahat_admitted} onClick={admit} className="w-full rounded-lg bg-blue-700 p-4 font-bold disabled:opacity-50">{active.pm_rahat_admitted?"Handover recorded":"Confirm ER handover"}</button></>}<p role="status" className="text-sm text-blue-200">{handover}</p><Link href="/hospital" className="block underline">Scan Rah-Veer handover QR and issue receipt</Link></>:<p className="text-slate-300">Waiting for crash intake. The receiving ER appears here after dispatch.</p>}<div aria-live="polite" className="space-y-2 border-t border-slate-600 pt-4 text-xs text-slate-300">{events.map((e,i)=><p key={i}>{e.replaceAll("_"," ")}</p>)}</div></section>
    </div>
  </main>;
}
