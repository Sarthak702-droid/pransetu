"use client";

import { useCallback, useEffect, useState } from "react";
import { CheckCircle2, Clock, FileDown, FastForward, ServerCrash, ShieldCheck } from "lucide-react";
import { API_BASE, apiFetch, downloadPdf, readSession } from "@/lib/api";
import { usePranaSocket } from "@/lib/ws";

interface EdarItem {
  id: string;
  incident_id: string;
  police_station: string;
  district: string;
  draft_payload: {
    case_code: string;
    source: string;
    trauma_type: string;
    hospital_name: string;
    pm_rahat_amount_inr: number;
    lat: number;
    lng: number;
  };
  sla_stage: string;
  sla_elapsed_hours: number;
  verified_at?: string | null;
  verified_by?: string | null;
  tms_payout_status: string;
  payout_due_at?: string | null;
  offline_pdf_url: string;
  outbox?: {
    id: string;
    status: string;
    retry_count: number;
    last_error: string;
  } | null;
}

export default function PoliceEdarPage() {
  const [records, setRecords] = useState<EdarItem[]>([]);
  const [circuit, setCircuit] = useState<{ state: string; reason: string }>({
    state: "CLOSED",
    reason: "HEALTHY",
  });
  const [busy, setBusy] = useState(false);

  const load = useCallback(async () => {
    try {
      const res = await apiFetch<{
        circuit: { state: string; reason: string };
        records: EdarItem[];
      }>("/api/v1/police/edar");
      setCircuit(res.circuit);
      setRecords(res.records);
    } catch {
      // ignore
    }
  }, []);

  useEffect(() => {
    load(); const t=setInterval(load,20000);return()=>clearInterval(t);
  }, [load]);

  usePranaSocket(
    useCallback(() => {
      load();
    }, [load])
  );

  const verify1Click = async (id: string) => {
    setBusy(true);
    try {
      await apiFetch(`/api/v1/police/edar/${id}/verify`, {
        method: "POST",
        headers: { "x-prana-role": "POLICE", "x-prana-actor": "IIC-BHADRAK-PS" },
      });
      await load();
    } finally {
      setBusy(false);
    }
  };

  const fastForward = async (id: string, addHours: number) => {
    setBusy(true);
    try {
      await apiFetch(`/api/v1/police/edar/${id}/fast-forward`, {
        method: "POST",
        body: JSON.stringify({ add_hours: addHours }),
      });
      await load();
    } finally {
      setBusy(false);
    }
  };

  const slaBadge = (stage: string) => {
    if (stage === "VERIFIED") return "bg-[#00D4B6]/20 text-[#00D4B6] border-[#00D4B6]/40";
    if (stage === "SP_18H") return "bg-[#FF4D4F]/25 text-[#FF4D4F] border-[#FF4D4F]";
    if (stage === "SDPO_12H") return "bg-[#F5A623]/20 text-[#F5A623] border-[#F5A623]";
    return "bg-blue-500/20 text-blue-300 border-blue-400/40";
  };

  return (
    <main className="mx-auto max-w-6xl space-y-5 px-4 py-6">
      <div className="flex flex-wrap items-center justify-between gap-3 rounded-2xl border border-[#233354] bg-[#111B2E] p-5">
        <div>
          <h1 className="text-xl font-black text-white">
            Odisha Police e-DAR &amp; 18h SLA Verification Desk
          </h1>
          <p className="text-xs text-slate-400">
            Eliminates the 12.3% PM-RAHAT claim drop via auto-filled drafts, 1-Click Verify &amp;
            Outbox Circuit Breaker.
          </p>
        </div>
        <div
          className={`flex items-center gap-2 rounded-full border px-3 py-1.5 text-xs font-black ${
            circuit.state === "OPEN"
              ? "border-[#FF4D4F] bg-[#FF4D4F]/20 text-[#FF4D4F]"
              : "border-[#00D4B6]/40 bg-[#00D4B6]/10 text-[#00D4B6]"
          }`}
        >
          {circuit.state === "OPEN" ? (
            <ServerCrash className="h-4 w-4" />
          ) : (
            <ShieldCheck className="h-4 w-4" />
          )}
          NIC e-DAR CIRCUIT: {circuit.state} ({circuit.reason})
        </div>
      </div>

      {records.length === 0 ? (
        <div className="rounded-2xl border border-dashed border-[#233354] bg-[#111B2E] p-10 text-center text-sm text-slate-400">
          No e-DAR drafts yet. Admit a patient on <strong>/hospital</strong> to auto-generate an
          e-DAR draft + Outbox event.
        </div>
      ) : (
        <div className="space-y-3">
          {records.map((rec) => (
            <article
              key={rec.id}
              className="rounded-2xl border border-[#233354] bg-[#111B2E] p-5"
            >
              <div className="flex flex-wrap items-center justify-between gap-3">
                <div>
                  <div className="flex flex-wrap items-center gap-2">
                    <span className="font-mono text-xs font-extrabold text-[#00D4B6]">
                      {rec.id}
                    </span>
                    <span className="text-base font-black text-white">
                      {rec.draft_payload.case_code} &bull; {rec.police_station}
                    </span>
                    <span className={`rounded-full border px-2.5 py-0.5 text-[11px] font-black ${slaBadge(rec.sla_stage)}`}>
                      {rec.sla_stage} ({rec.sla_elapsed_hours}h)
                    </span>
                  </div>
                  <div className="mt-1 text-xs text-slate-400">
                    Hospital: {rec.draft_payload.hospital_name} &bull; Trauma:{" "}
                    {rec.draft_payload.trauma_type} &bull; PM-RAHAT: ₹
                    {rec.draft_payload.pm_rahat_amount_inr.toLocaleString()}
                  </div>
                </div>

                <div className="flex flex-wrap items-center gap-2">
                  <span
                    className={`rounded-lg px-2.5 py-1 text-xs font-black ${
                      rec.tms_payout_status === "LOCKED_10_DAY"
                        ? "bg-[#00D4B6]/15 text-[#00D4B6]"
                        : "bg-[#F5A623]/15 text-[#F5A623]"
                    }`}
                  >
                    TMS mock: {rec.tms_payout_status}{rec.payout_due_at ? ` · Due ${new Date(rec.payout_due_at).toLocaleDateString()}` : ""}
                  </span>
                  {rec.outbox && (
                    <span className="rounded-lg bg-[#17233B] px-2.5 py-1 font-mono text-[11px] text-slate-300">
                      Outbox: {rec.outbox.status} (retries={rec.outbox.retry_count})
                    </span>
                  )}
                </div>
              </div>

              <div className="mt-4 flex flex-wrap items-center justify-between gap-3 border-t border-[#233354] pt-4">
                <div className="flex flex-wrap items-center gap-2">
                  {rec.sla_stage !== "VERIFIED" && (
                    <>
                      <button
                        disabled={busy}
                        onClick={() => fastForward(rec.id, 12)}
                        className="flex items-center gap-1 rounded-lg border border-[#F5A623]/50 bg-[#F5A623]/15 px-3 py-1.5 text-xs font-bold text-[#F5A623]"
                      >
                        <FastForward className="h-3.5 w-3.5" /> 1000x Fast-Forward +12h (SDPO)
                      </button>
                      <button
                        disabled={busy}
                        onClick={() => fastForward(rec.id, 6)}
                        className="flex items-center gap-1 rounded-lg border border-[#FF4D4F]/50 bg-[#FF4D4F]/15 px-3 py-1.5 text-xs font-bold text-[#FF4D4F]"
                      >
                        <Clock className="h-3.5 w-3.5" /> +6h Escalate SP (18h)
                      </button>
                    </>
                  )}
                  <a
                    href="#" onClick={e => { e.preventDefault(); downloadPdf(rec.offline_pdf_url); }}
                    target="_blank"
                    rel="noreferrer"
                    className="flex items-center gap-1.5 rounded-lg border border-[#233354] bg-[#17233B] px-3 py-1.5 text-xs font-bold text-slate-200 hover:border-[#00D4B6]"
                  >
                    <FileDown className="h-3.5 w-3.5 text-[#00D4B6]" /> Signed Offline PDF+QR
                  </a>
                </div>

                {rec.sla_stage === "VERIFIED" ? (
                  <div className="flex items-center gap-1.5 rounded-xl bg-[#00D4B6]/15 px-4 py-2 text-xs font-black text-[#00D4B6]">
                    <CheckCircle2 className="h-4 w-4" /> VERIFIED BY {rec.verified_by}
                  </div>
                ) : (
                  <button
                    disabled={busy}
                    onClick={() => verify1Click(rec.id)}
                    className="min-h-[44px] rounded-xl bg-[#00D4B6] px-5 text-xs font-black text-[#0B1221] hover:brightness-110"
                  >
                    1-CLICK VERIFY e-DAR &amp; LOCK 10-DAY PAYOUT
                  </button>
                )}
              </div>
            </article>
          ))}
        </div>
      )}
    </main>
  );
}
