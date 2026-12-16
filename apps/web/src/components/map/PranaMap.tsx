"use client";

import { useEffect, useRef, useState } from "react";
import { MapplsView } from "./MapplsView";
import maplibregl from "maplibre-gl";
import type { AmbulanceItem, HospitalCap, IncidentItem } from "@/lib/types";

interface PranaMapProps {
  hospitals: HospitalCap[];
  ambulances: AmbulanceItem[];
  incidents: IncidentItem[];
  activeIncident?: IncidentItem | null;
  offlineMode?: boolean;
  heightClass?: string;
}

export function PranaMap({
  hospitals,
  ambulances,
  incidents,
  activeIncident,
  offlineMode = false,
  heightClass = "h-[460px]",
}: PranaMapProps) {
  const containerRef = useRef<HTMLDivElement | null>(null);
  const mapRef = useRef<maplibregl.Map | null>(null);
  const markersRef = useRef<maplibregl.Marker[]>([]);
  const [providerLabel, setProviderLabel] = useState("MapLibre + OSM/OSRM (Mappls Ready)");

  const [mapplsFailed, setMapplsFailed] = useState(false);
  const mapplsKey = process.env.NEXT_PUBLIC_MAPPLS_KEY || "";

  useEffect(() => {
    if (!containerRef.current || offlineMode || (mapplsKey && !mapplsFailed)) return;
    if (mapRef.current) return;

    setProviderLabel(mapplsFailed ? "Mappls unavailable · MapLibre / OSM fallback" : "MapLibre / OSM · OSRM routes");

    const map = new maplibregl.Map({
      container: containerRef.current,
      style: {
        version: 8,
        sources: {
          osm: {
            type: "raster",
            tiles: ["https://tile.openstreetmap.org/{z}/{x}/{y}.png"],
            tileSize: 256,
            attribution: "&copy; OpenStreetMap | PranaSetu Mappls/MapLibre Fallback",
          },
        },
        layers: [{ id: "osm", type: "raster", source: "osm" }],
      },
      center: [86.4963, 21.0574], // Bhadrak NH-16 Corridor
      zoom: 11,
    });

    map.addControl(new maplibregl.NavigationControl(), "bottom-right");
    mapRef.current = map;

    return () => {
      map.remove();
      mapRef.current = null;
    };
  }, [mapplsKey, offlineMode, mapplsFailed]);

  useEffect(() => {
    const map = mapRef.current;
    if (!map || offlineMode) return;

    markersRef.current.forEach((m) => m.remove());
    markersRef.current = [];

    // Hospital markers
    hospitals.forEach((h) => {
      const closed = !h.anesthetist_on_duty || h.icu_beds_available < 1 || !h.ttl_valid;
      const el = document.createElement("div");
      el.className = "cursor-pointer";
      el.innerHTML = `<div style="padding:3px 7px;border-radius:6px;font-size:11px;font-weight:800;border:2px solid ${
        closed ? "#FF4D4F" : "#00D4B6"
      };background:#0B1221;color:${closed ? "#FF4D4F" : "#00D4B6"};text-decoration:${
        closed ? "line-through" : "none"
      };box-shadow:0 2px 8px rgba(0,0,0,0.5);">H · ${h.name.slice(0, 18)}</div>`;
      const m = new maplibregl.Marker({ element: el })
        .setLngLat([h.lng, h.lat])
        .setPopup(
          new maplibregl.Popup({ offset: 16 }).setHTML(
            `<div style="color:#0B1221;font-size:12px;"><strong>${h.name}</strong><br/>Tier: ${h.tier} | eLoc: ${h.mappls_eloc}<br/>CT: ${h.ct_scan_active ? "ON" : "OFF"} | Anesth: ${h.anesthetist_on_duty ? "ON" : "OFF"} | ICU: ${h.icu_beds_available}</div>`
          )
        )
        .addTo(map);
      markersRef.current.push(m);
    });

    // Ambulance markers
    ambulances.forEach((a) => {
      const el = document.createElement("div");
      el.innerHTML = `<div style="padding:2px 6px;border-radius:999px;font-size:10px;font-weight:800;background:#F5A623;color:#0B1221;border:2px solid #0B1221;">108 · ${a.call_sign.slice(-6)}</div>`;
      markersRef.current.push(
        new maplibregl.Marker({ element: el }).setLngLat([a.lng, a.lat]).addTo(map)
      );
    });

    // Crash markers
    incidents.slice(0, 8).forEach((inc) => {
      const el = document.createElement("div");
      el.innerHTML = `<div style="width:18px;height:18px;border-radius:50%;background:#FF4D4F;border:3px solid #fff;box-shadow:0 0 14px #FF4D4F;"></div>`;
      markersRef.current.push(
        new maplibregl.Marker({ element: el })
          .setLngLat([inc.lng, inc.lat])
          .setPopup(
            new maplibregl.Popup({ offset: 14 }).setHTML(
              `<div style="color:#0B1221;font-size:12px;"><strong>${inc.case_code}</strong> (${inc.source})<br/>Trauma: ${inc.trauma_type} | State: ${inc.state}<br/>Locked ER: ${inc.hospital?.name || "Routing..."}</div>`
            )
          )
          .addTo(map)
      );
    });

    const target = activeIncident || incidents[0];
    const renderRoute = () => {
      if (!target || !target.route_polyline?.length) return;
      const geojson: GeoJSON.Feature<GeoJSON.LineString> = {
        type: "Feature",
        properties: {},
        geometry: {
          type: "LineString",
          coordinates: target.route_polyline,
        },
      };
      const existing = map.getSource("active-route") as maplibregl.GeoJSONSource | undefined;
      if (existing) {
        existing.setData(geojson);
      } else {
        map.addSource("active-route", { type: "geojson", data: geojson });
        map.addLayer({
          id: "active-route-line",
          type: "line",
          source: "active-route",
          paint: {
            "line-color": "#00D4B6",
            "line-width": 5,
            "line-opacity": 0.9,
          },
        });
      }
      map.flyTo({ center: [target.lng, target.lat], zoom: 11.5, duration: 700 });
    };

    if (map.isStyleLoaded()) renderRoute();
    else map.once("load", renderRoute);
  }, [hospitals, ambulances, incidents, activeIncident, offlineMode, mapplsFailed]);

  if (offlineMode) {
    const target = activeIncident || incidents[0];
    const estimated = target?.route_source?.includes("ESTIMATE");
    const coords = target?.route_polyline || [];
    const xs = coords.map(p=>p[0]), ys = coords.map(p=>p[1]);
    const minX = Math.min(...xs), maxX = Math.max(...xs), minY = Math.min(...ys), maxY = Math.max(...ys);
    const project = ([x,y]: number[]) => [40+(x-minX)/Math.max(maxX-minX,0.0001)*520, 170-(y-minY)/Math.max(maxY-minY,0.0001)*140];
    const points = coords.map(p=>project(p).join(",")).join(" ");
    const start = coords.length ? project(coords[0]) : [40,170];
    const end = coords.length ? project(coords[coords.length-1]) : [560,30];
    return (
      <div
        className={`relative flex flex-col justify-between overflow-hidden rounded-xl border-2 border-[#F5A623] bg-[#080E1A] p-5 ${heightClass}`}
      >
        <div className="flex items-center justify-between">
          <span className="rounded-full bg-[#F5A623]/20 px-3 py-1 text-xs font-extrabold text-[#F5A623]">
            {estimated ? "Offline · Straight-line estimate" : "Offline · Saved route geometry"}
          </span>
          <span className="font-mono text-xs text-[#00D4B6]">No live traffic while offline</span>
        </div>

        <svg viewBox="0 0 600 220" className="my-2 h-48 w-full rounded-lg bg-[#0E172A] p-2">
          {coords.length > 1 ? <polyline points={points} fill="none" stroke="#00D4B6" strokeWidth="5"/> : <text x="80" y="110" fill="#F5A623" fontSize="16">No saved route. Contact dispatch for directions.</text>}
          {coords.length > 1 && <><circle cx={start[0]} cy={start[1]} r="8" fill="#FF4D4F"/><circle cx={end[0]} cy={end[1]} r="8" fill="#00D4B6"/></>}
          <text x="30" y="205" fill="#FF4D4F" fontSize="12">Crash: {target ? `${target.lat.toFixed(4)}, ${target.lng.toFixed(4)}` : "Unknown"}</text>
          <text x="35" y="28" fill="#00D4B6" fontSize="13" fontWeight="bold">
            LOCKED ER: {target?.hospital?.name?.slice(0, 28) || "Awaiting confirmation"}
          </text>
        </svg>

        <div className="grid grid-cols-3 gap-3 text-xs">
          <div className="rounded-lg border border-[#233354] bg-[#111B2E] p-2.5">
            <div className="text-slate-400">{estimated ? "Estimated travel time" : "Cached ETA"}</div>
            <div className="text-base font-extrabold text-[#F5A623]">
              {target?.route_eta_min || "—"} min
            </div>
          </div>
          <div className="rounded-lg border border-[#233354] bg-[#111B2E] p-2.5">
            <div className="text-slate-400">Mappls / demo pin</div>
            <div className="font-mono text-base font-extrabold text-[#00D4B6]">
              {target?.mappls_eloc || "Not available"}
            </div>
          </div>
          <div className="rounded-lg border border-[#233354] bg-[#111B2E] p-2.5">
            <div className="text-slate-400">Route Source</div>
            <div className="text-base font-extrabold text-white">{target?.route_source || "No saved route"}</div>
          </div>
        </div>
      </div>
    );
  }

  if (mapplsKey && !mapplsFailed) return <div className={`overflow-hidden rounded-xl border border-[#233354] ${heightClass}`}><MapplsView hospitals={hospitals} ambulances={ambulances} incidents={incidents} activeIncident={activeIncident} onFailure={() => setMapplsFailed(true)}/></div>;

  return (
    <div className={`relative overflow-hidden rounded-xl border border-[#233354] ${heightClass}`}>
      <div ref={containerRef} className="h-full w-full" />
      <div className="pointer-events-none absolute left-3 top-3 rounded-lg border border-[#233354] bg-[#0B1221]/90 px-3 py-1.5 text-[11px] font-bold text-[#00D4B6] shadow">
        {providerLabel} &bull; {activeIncident ? `${activeIncident.route_source} ETA: ${activeIncident.route_eta_min}m` : "Odisha NH-16 Corridor"}
      </div>
    </div>
  );
}
