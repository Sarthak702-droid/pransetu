"use client";

import { useState } from "react";
import { AlertTriangle, Cpu, Radio, ServerCrash, Smartphone, Video, WifiOff } from "lucide-react";
import { apiFetch } from "@/lib/api";
import type { ChaosSwitches } from "@/lib/types";

interface ChaosSwitchboardProps {
  switches: ChaosSwitches;
  onRefresh: () => void;
  onLog: (msg: string) => void;
}

export function ChaosSwitchboard({ switches, onRefresh, onLog }: ChaosSwitchboardProps) {
  const [busy, setBusy] = useState(false);

  const toggle = async (key: keyof ChaosSwitches) => {
    setBusy(true);
    try {
      const next = !switches[key];
      await apiFetch("/api/v1/chaos", {
        method: "POST",
        body: JSON.stringify({ switch: key, enabled: next }),
      });
      onLog(`CHAOS SWITCH [${key}] -> ${next ? "ON (FAULT INJECTED)" : "OFF (RESTORED)"}`);
      onRefresh();
    } finally {
      setBusy(false);
    }
  };

  const fireSensor = async (source: "PHONE_MEMS" | "CCTV_IEMS" | "I3MS_TRUCK" | "LORA_SOS") => {
    setBusy(true);
    try {
      const res = await apiFetch<{ case_code: string; hospital: { name: string; eta_min: number } | null }>(
        source === "LORA_SOS" ? "/api/v1/iot/webhook" : "/api/v1/intake/sensor",
        {
          method: "POST",
          body: JSON.stringify({
            source,
            device_id: source === "CCTV_IEMS" ? "OD-NH16-CAM-042" : "OD-MEMS-9821",
            lat: 21.0574,
            lng: 86.4963,
            mappls_eloc: "BHD108",
            g_force: 5.4,
            confidence: 0.96,
            trauma_type: "HEAD",
            gcs_score: 6,
            victim_count: 2,
          }),
        }
      );
      onLog(`${source} triggered ${res.case_code} -> Locked ${res.hospital?.name || "Awaiting verified ER"} (${res.hospital?.eta_min || "pending"}m)`);
      onRefresh();
    } finally {
      setBusy(false);
    }
  };

  const fire2gSms = async () => {
    setBusy(true);
    try {
      const res = await apiFetch<{ case_code: string }>("/api/v1/intake/sms-webhook", {
        method: "POST",
        body: JSON.stringify({
          body: "PS1|21.0574,86.4963|HEAD|2|A7F2",
          sender: "+919437008811",
        }),
      });
      onLog(`2G SMS Packet PS1|21.0574,86.4963|HEAD|2|A7F2 -> Created ${res.case_code}`);
      onRefresh();
    } finally {
      setBusy(false);
    }
  };

  const fireVoiceCall = async () => {
    setBusy(true);
    try {
      const fd = new FormData();
      fd.append(
        "transcript_hint",
        "ଭଦ୍ରକ NH-16 ପାଖରେ ଟ୍ରକ୍ ଧକ୍କା, ଦୁଇ ଜଣ ଗୁରୁତର ମୁଣ୍ଡରେ ଆଘାତ!"
      );
      fd.append("language", "or-IN");
      const res = await apiFetch<{ voice_triage: { bypassed: boolean; provider: string; latency_ms: number }; incident: { case_code: string } }>(
        "/api/v1/intake/voice",
        { method: "POST", body: fd }
      );
      onLog(
        `Odia Voice Call (${res.voice_triage.provider}, ${res.voice_triage.latency_ms}ms, bypassed=${res.voice_triage.bypassed}) -> ${res.incident.case_code}`
      );
      onRefresh();
    } finally {
      setBusy(false);
    }
  };

  const items: { key: keyof ChaosSwitches; label: string; sub: string; icon: typeof WifiOff }[] = [
    { key: "kill_4g", label: "Kill 4G Network", sub: "Offline route cache fallback", icon: WifiOff },
    { key: "kill_voice_ai", label: "Kill Voice AI", sub: "0ms human queue bypass", icon: Cpu },
    { key: "close_bhadrak_icu", label: "Close DHH Bhadrak ICU", sub: "Auto-IVR -> Private ER", icon: AlertTriangle },
    { key: "kill_edar_server", label: "Kill Govt e-DAR Server", sub: "Outbox + Offline PDF+QR", icon: ServerCrash },
  ];

  return (
    <div className="rounded-xl border border-[#FF4D4F]/40 bg-[#111B2E] p-4">
      <div className="mb-3 flex flex-wrap items-center justify-between gap-2">
        <div>
          <h2 className="text-sm font-extrabold uppercase tracking-wider text-[#FF4D4F]">
            Chaos Mode Switchboard (Glasses Principle Proof)
          </h2>
          <p className="text-xs text-slate-400">
            Inject routing-network, voice, hospital or government-mock faults to test the fallback paths.
          </p>
        </div>
        <div className="flex flex-wrap gap-1.5">
          <button disabled={busy} onClick={() => fireSensor("LORA_SOS")} className="min-h-10 rounded-lg border border-[#F5A623] px-3 text-xs font-bold text-[#F5A623]">+ Phase-2 IoT stub</button>
          <button
            disabled={busy}
            onClick={() => fireSensor("PHONE_MEMS")}
            className="flex items-center gap-1 rounded-lg bg-[#FF4D4F] px-2.5 py-1.5 text-xs font-extrabold text-white hover:brightness-110 disabled:opacity-50"
          >
            <Smartphone className="h-3.5 w-3.5" /> + MEMS &gt;4G
          </button>
          <button
            disabled={busy}
            onClick={() => fireSensor("CCTV_IEMS")}
            className="flex items-center gap-1 rounded-lg bg-[#F5A623] px-2.5 py-1.5 text-xs font-extrabold text-[#0B1221] hover:brightness-110 disabled:opacity-50"
          >
            <Video className="h-3.5 w-3.5" /> + CCTV Crash
          </button>
          <button
            disabled={busy}
            onClick={fire2gSms}
            className="flex items-center gap-1 rounded-lg border border-[#00D4B6]/50 bg-[#00D4B6]/15 px-2.5 py-1.5 text-xs font-bold text-[#00D4B6] hover:bg-[#00D4B6]/25 disabled:opacity-50"
          >
            <Radio className="h-3.5 w-3.5" /> + 2G SMS PS1
          </button>
          <button
            disabled={busy}
            onClick={fireVoiceCall}
            className="flex items-center gap-1 rounded-lg border border-blue-400/50 bg-blue-500/15 px-2.5 py-1.5 text-xs font-bold text-blue-300 hover:bg-blue-500/25 disabled:opacity-50"
          >
            + Odia 108 Call
          </button>
        </div>
      </div>

      <div className="grid grid-cols-1 gap-2.5 sm:grid-cols-2 lg:grid-cols-4">
        {items.map((it) => {
          const active = switches[it.key];
          const Icon = it.icon;
          return (
            <button
              key={it.key}
              disabled={busy}
              onClick={() => toggle(it.key)}
              className={`flex items-center justify-between rounded-xl border p-3 text-left transition ${
                active
                  ? "border-[#FF4D4F] bg-[#FF4D4F]/20 shadow-[0_0_20px_rgba(255,77,79,0.2)]"
                  : "border-[#233354] bg-[#17233B] hover:border-slate-500"
              }`}
            >
              <div className="flex items-center gap-2.5">
                <Icon className={`h-4 w-4 ${active ? "text-[#FF4D4F]" : "text-slate-400"}`} />
                <div>
                  <div className="text-xs font-extrabold text-white">{it.label}</div>
                  <div className="text-[11px] text-slate-400">{it.sub}</div>
                </div>
              </div>
              <span
                className={`rounded-full px-2 py-0.5 text-[10px] font-black ${
                  active ? "bg-[#FF4D4F] text-white" : "bg-slate-800 text-slate-400"
                }`}
              >
                {active ? "KILLED" : "LIVE"}
              </span>
            </button>
          );
        })}
      </div>
    </div>
  );
}
