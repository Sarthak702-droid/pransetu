"use client";
import { useEffect, useState } from "react";
import { usePathname, useRouter } from "next/navigation";
import { apiFetch, readSession, saveSession } from "@/lib/api";

const roleForPath = (path: string) => path.startsWith("/hospital") ? "HOSPITAL_ER" : path.startsWith("/ambulance") ? "AMBULANCE_CREW" : path.startsWith("/police") ? "POLICE" : path.startsWith("/admin") ? "STATE_ADMIN" : "DISPATCHER";
export function AccessGate({ children }: { children: React.ReactNode }) {
  const path = usePathname();
  const router = useRouter();
  const protectedPage = path === "/" || ["/command", "/ambulance", "/hospital", "/police", "/admin"].some(p => path.startsWith(p));
  const [ready, setReady] = useState(false);
  const [role, setRole] = useState("DISPATCHER");
  const [pin, setPin] = useState("");
  const [facility, setFacility] = useState("HOSP-BHD-PVT1");
  const [unit, setUnit] = useState("AMB-BHD-01");
  const [district, setDistrict] = useState("Bhadrak");
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);
  useEffect(() => {
    setRole(roleForPath(path));
    const check = () => setReady(!!readSession());
    check();
    window.addEventListener("prana-session", check);
    return () => window.removeEventListener("prana-session", check);
  }, [path]);
  if (!protectedPage || ready) return <>{children}</>;
  return <main className="mx-auto max-w-lg space-y-5 px-5 py-12">
    <h1 className="text-2xl font-bold">Operational access</h1>
    <p className="text-sm text-slate-300">Hackathon sandbox with seeded records. Public SOS and volunteer links need no login. Government SSO and 2FA require an identity-provider integration.</p>
    <form className="grid gap-4 rounded-xl border border-[#233354] bg-[#111B2E] p-6" onSubmit={async e => {
      e.preventDefault(); setBusy(true); setError("");
      try {
        const device = localStorage.getItem("prana-device") || crypto.randomUUID(); localStorage.setItem("prana-device", device);
        const result = await apiFetch<{ access_token: string; role: string }>("/api/v1/auth/demo-session", { method: "POST", body: JSON.stringify({role, pin, facility_id: facility, unit_id: unit, district, device_id: device}) });
        saveSession(result); setReady(true);
        router.push(path === "/" ? "/" : role === "HOSPITAL_ER" ? "/hospital" : role === "AMBULANCE_CREW" ? "/ambulance" : role === "POLICE" ? "/police" : ["STATE_ADMIN","DISTRICT_ADMIN","LOCAL_ADMIN","MAINTAINER"].includes(role) ? "/admin" : "/command");
      } catch(e) { setError(e instanceof Error ? e.message : "Sign-in failed"); }
      finally { setBusy(false); }
    }}>
      <label className="grid gap-1 text-sm">Role<select className="rounded-lg bg-[#17233B] p-3" value={role} onChange={e => setRole(e.target.value)}>
        {[["DISPATCHER","108 Dispatcher"],["AMBULANCE_CREW","108 Crew"],["HOSPITAL_ER","Hospital ER"],["POLICE","Police"],["COLLECTOR","District Collector"],["STATE_ADMIN","State Administrator"],["DISTRICT_ADMIN","District Administrator"],["LOCAL_ADMIN","Local Node Administrator"],["MAINTAINER","Platform Maintainer"]].map(([v,l]) => <option key={v} value={v}>{l}</option>)}
      </select></label>
      <label className="grid gap-1 text-sm">District<select className="rounded-lg bg-[#17233B] p-3" value={district} onChange={e=>setDistrict(e.target.value)}>{["Bhadrak","Cuttack","Keonjhar","Sundargarh","Nuapada","Jajpur","Balasore"].map(d=><option key={d}>{d}</option>)}</select></label>
      {role === "HOSPITAL_ER" && <label className="grid gap-1 text-sm">Hospital<select className="rounded-lg bg-[#17233B] p-3" value={facility} onChange={e=>setFacility(e.target.value)}><option value="HOSP-BHD-PVT1">Salandi private trauma ER</option><option value="HOSP-BHD-DHH">DHH Bhadrak</option><option value="HOSP-CTC-SCB">SCB Cuttack</option></select></label>}
      {role === "AMBULANCE_CREW" && <label className="grid gap-1 text-sm">Unit<select className="rounded-lg bg-[#17233B] p-3" value={unit} onChange={e=>setUnit(e.target.value)}>{["AMB-BHD-01","AMB-BHD-02","AMB-CTC-01","AMB-KEJ-01","AMB-SNG-01","AMB-NPD-01"].map(u=><option key={u}>{u}</option>)}</select></label>}
      <label className="grid gap-1 text-sm">Demo PIN<input type="password" autoComplete="current-password" required className="rounded-lg bg-[#17233B] p-3" value={pin} onChange={e=>setPin(e.target.value)} /></label>
      <p className="text-xs text-slate-400">Local demo PIN: 1080. Demo login can be disabled with DEMO_MODE=false.</p>
      {error && <p role="alert" className="text-sm text-[#FF4D4F]">{error}</p>}
      <button disabled={busy} className="min-h-12 rounded-lg bg-[#00D4B6] font-bold text-[#0B1221]">{busy ? "Signing in…" : "Open role workspace"}</button>
    </form>
  </main>;
}
