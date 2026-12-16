"use client";

import Link from "next/link";
import { readSession, saveSession } from "@/lib/api";
import { usePathname } from "next/navigation";
import { useEffect, useState } from "react";
import {
  Activity,
  Ambulance,
  Building2,
  Kanban,
  Radio,
  ShieldAlert,
  Wifi,
  WifiOff,
} from "lucide-react";

const LINKS = [
  { href: "/admin", label: "Governance", icon: Building2 },
  { href: "/epics", label: "Epics Board", icon: Kanban },
  { href: "/command", label: "Command", icon: Activity },
  { href: "/ambulance", label: "108 PWA", icon: Ambulance },
  { href: "/hospital", label: "Hospital ER", icon: Building2 },
  { href: "/police", label: "Police e-DAR", icon: ShieldAlert },
  { href: "/sos", label: "Bystander SOS", icon: Radio },
];

export function PortalNav() {
  const pathname = usePathname();
  const [online, setOnline] = useState(true);
  const [role, setRole] = useState("");
  const [error, setError] = useState("");
  useEffect(() => {
    const update = () => setRole(readSession()?.role || ""); update();
    const fail = (e: Event) => setError((e as CustomEvent<string>).detail);
    window.addEventListener("prana-session", update); window.addEventListener("prana-error", fail);
    return () => { window.removeEventListener("prana-session", update); window.removeEventListener("prana-error", fail); };
  }, []);

  useEffect(() => {
    setOnline(navigator.onLine);
    const up = () => setOnline(true);
    const down = () => setOnline(false);
    window.addEventListener("online", up);
    window.addEventListener("offline", down);
    return () => {
      window.removeEventListener("online", up);
      window.removeEventListener("offline", down);
    };
  }, []);

  return (
    <header className="sticky top-0 z-40 border-b border-[#233354] bg-[#0B1221]/95 backdrop-blur">
      <div className="mx-auto flex max-w-[1560px] flex-wrap items-center justify-between gap-3 px-4 py-2.5">
        <Link href="/" className="flex items-center gap-2.5">
          <div className="grid h-9 w-9 place-items-center rounded-lg bg-gradient-to-br from-[#00D4B6] to-[#3B66F5] font-black text-[#0B1221]">
            PS
          </div>
          <div>
            <div className="text-sm font-extrabold tracking-wide text-white">
              PranaSetu <span className="text-[#00D4B6]">प्राणसेतु</span>
            </div>
            <div className="text-[10px] font-semibold uppercase tracking-widest text-[#94A3B8]">
              Odisha Golden-Hour Grid
            </div>
          </div>
        </Link>

        {role && <button onClick={() => saveSession(null)} className="rounded-lg border border-[#233354] px-3 py-2 text-xs">{role} · Switch role</button>}
        <nav className="flex flex-wrap items-center gap-1.5">
          {LINKS.map((item) => {
            const Icon = item.icon;
            const active = pathname === item.href || pathname.startsWith(item.href + "/");
            return (
              <Link
                key={item.href}
                href={item.href}
                className={`flex items-center gap-1.5 rounded-lg border px-3 py-1.5 text-xs font-bold transition ${
                  active
                    ? "border-[#00D4B6] bg-[#00D4B6]/15 text-[#00D4B6]"
                    : "border-[#233354] bg-[#111B2E] text-slate-300 hover:border-[#00D4B6]/60 hover:text-white"
                }`}
              >
                <Icon className="h-3.5 w-3.5" />
                {item.label}
              </Link>
            );
          })}
        </nav>

        <div
          className={`flex items-center gap-1.5 rounded-full border px-3 py-1 text-xs font-bold ${
            online
              ? "border-[#00D4B6]/40 bg-[#00D4B6]/10 text-[#00D4B6]"
              : "border-[#FF4D4F]/60 bg-[#FF4D4F]/20 text-[#FF4D4F]"
          }`}
        >
          {online ? <Wifi className="h-3.5 w-3.5" /> : <WifiOff className="h-3.5 w-3.5" />}
          {online ? "4G / WS LIVE" : "OFFLINE CACHE MODE"}
        </div>
      </div>
      <div className="border-t border-[#233354] px-4 py-1 text-center text-xs text-[#F5A623]">MVP sandbox · Government endpoints, rewards and facility data are demo records</div>
      {error && <div role="alert" className="flex justify-between bg-[#FF4D4F]/20 px-4 py-2 text-sm"><span>{error}</span><button onClick={() => setError("")}>Dismiss</button></div>}
    </header>
  );
}
