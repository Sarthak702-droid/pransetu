"use client";
import { useEffect, useId, useRef, useState } from "react";
import type { AmbulanceItem, HospitalCap, IncidentItem } from "@/lib/types";
interface SdkMap { addListener: (event: string, cb: () => void) => void; remove?: () => void; }
interface Sdk { Map: new (id: string, options: Record<string, unknown>) => SdkMap; Marker: new (options: Record<string, unknown>) => unknown; Polyline: new (options: Record<string, unknown>) => unknown; }
let sdkPromise: Promise<Sdk> | undefined;
function loadSdk(key: string): Promise<Sdk> {
  if (!sdkPromise) sdkPromise = new Promise((resolve, reject) => {
    const script = document.createElement("script");
    script.src = `https://sdk.mappls.com/map/sdk/web?v=3.0&access_token=${encodeURIComponent(key)}`;
    script.onload = () => { const sdk = (window as unknown as { mappls: Sdk }).mappls; sdk?.Map ? resolve(sdk) : reject(new Error("SDK unavailable")); };
    script.onerror = () => reject(new Error("Mappls SDK could not load"));
    document.head.appendChild(script);
  });
  return sdkPromise;
}
export function MapplsView({hospitals, ambulances, incidents, activeIncident, onFailure}: { hospitals: HospitalCap[]; ambulances: AmbulanceItem[]; incidents: IncidentItem[]; activeIncident?: IncidentItem | null; onFailure: () => void; }) {
  const id = `mappls-${useId().replaceAll(":", "")}`;
  const [ready, setReady] = useState(false);
  const fail = useRef(onFailure); fail.current = onFailure;
  useEffect(() => {
    let disposed = false; let map: SdkMap | undefined;
    const timer = setTimeout(() => { if (!disposed) fail.current(); }, 10000);
    loadSdk(process.env.NEXT_PUBLIC_MAPPLS_KEY || "").then(sdk => {
      if (disposed) return;
      const target = activeIncident || incidents[0];
      map = new sdk.Map(id, {center: {lat: target?.lat || 21.0574, lng: target?.lng || 86.4963}, zoom: 11, traffic: true, layerControl: true});
      map.addListener("load", () => {
        if (disposed) return;
        clearTimeout(timer); setReady(true);
        const points = [...hospitals.map(h=>({lat:h.lat,lng:h.lng,label:`ER: ${h.name}`,color:h.ttl_valid && h.ct_scan_active && h.anesthetist_on_duty && h.icu_beds_available > 0 ? "#00D4B6" : "#FF4D4F"})), ...ambulances.map(a=>({lat:a.lat,lng:a.lng,label:a.call_sign,color:"#F5A623"})), ...incidents.map(i=>({lat:i.lat,lng:i.lng,label:i.case_code,color:"#FF4D4F"}))];
        points.forEach(p => {
          const el = document.createElement("span"); el.textContent = p.label; el.style.cssText = `background:#0B1221;color:${p.color};padding:4px;border:1px solid ${p.color};border-radius:5px;font-size:11px`;
          new sdk.Marker({map, position:{lat:p.lat,lng:p.lng}, html:el.outerHTML});
        });
        if (target?.route_polyline?.length) new sdk.Polyline({map, paths:target.route_polyline.map(([lng,lat])=>({lat,lng})), strokeColor:"#00D4B6",strokeWeight:5,fitbounds:true});
      });
    }).catch(() => { if (!disposed) fail.current(); });
    return () => { disposed = true; clearTimeout(timer); map?.remove?.(); };
  }, [id, hospitals, ambulances, incidents, activeIncident]);
  return <div className="relative h-full"><div id={id} className="h-full w-full"/><span className="absolute left-3 top-3 rounded bg-[#0B1221] px-3 py-2 text-xs text-[#00D4B6]">{ready ? "Mappls vector map · Traffic layer available" : "Connecting to Mappls…"}</span></div>;
}
