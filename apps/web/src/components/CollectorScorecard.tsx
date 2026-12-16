"use client";
import { useEffect, useState } from "react";
import { apiFetch } from "@/lib/api";
interface Score { period:string; districts:{district:string;live_incidents:number;avg_eta_min:number;pm_rahat_admitted:number;edar_verified:number;sla_breaches_18h:number;closed_icu_flags:number}[]; }
export function CollectorScorecard(){
  const [data,setData]=useState<Score|null>(null);
  useEffect(()=>{const load=()=>apiFetch<Score>("/api/v1/police/scorecard").then(setData);load();const t=setInterval(load,20000);return()=>clearInterval(t);},[]);
  return <main className="mx-auto max-w-5xl space-y-5 p-6"><h1 className="text-2xl font-bold">District performance scorecard</h1><p className="text-sm text-slate-400">{data?.period} · Aggregated cases only. Lethality is not inferred from ETA; mortality outcomes are not collected by this demo.</p><div className="overflow-x-auto"><table className="w-full text-left text-sm"><thead><tr>{["District","Cases","ER travel estimate","Admitted","e-DAR verified","18h breaches","Closed ICU"].map(h=><th key={h} className="border-b border-[#233354] p-3">{h}</th>)}</tr></thead><tbody>{data?.districts.map(d=><tr key={d.district}>{[d.district,d.live_incidents,`${d.avg_eta_min} min`,d.pm_rahat_admitted,d.edar_verified,d.sla_breaches_18h,d.closed_icu_flags].map((c,i)=><td key={i} className="border-b border-[#233354] p-3">{c}</td>)}</tr>)}</tbody></table></div></main>;
}
