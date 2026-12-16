"use client";

import { useEffect, useState } from "react";
import { CheckCircle2, Clock, RefreshCw, ShieldCheck } from "lucide-react";
import { apiFetch } from "@/lib/api";

interface Story {
  id: string;
  title: string;
  status: string;
  priority: string;
  points: number;
  portal: string;
  acceptance_criteria: string[];
}

interface Epic {
  id: string;
  title: string;
  day: string;
  priority: string;
  layer: string;
  owner: string;
  status: string;
  summary: string;
  dependencies: string[];
  stories: Story[];
}

interface ModuleHealth {
  status: string;
  hospitals_seeded: number;
  modules: Record<string, string>;
}

export default function EpicsPage() {
  const [epics, setEpics] = useState<Epic[]>([]);
  const [health, setHealth] = useState<ModuleHealth | null>(null);
  const [filterEpic, setFilterEpic] = useState("ALL");
  const [filterPriority, setFilterPriority] = useState("ALL");
  const [filterStatus, setFilterStatus] = useState("ALL");

  const load = async () => {
    try {
      const [epRes, hlRes] = await Promise.all([
        apiFetch<{ epics: Epic[] }>("/api/v1/epics"),
        apiFetch<ModuleHealth>("/api/v1/health/modules"),
      ]);
      setEpics(epRes.epics || []);
      setHealth(hlRes);
    } catch {
      // ignore offline
    }
  };

  useEffect(() => {
    load();
  }, []);

  const allStories = epics.flatMap((e) => e.stories);
  const doneCount = allStories.filter((s) => s.status === "done").length;
  const pct = allStories.length ? Math.round((doneCount / allStories.length) * 100) : 0;

  return (
    <main className="mx-auto max-w-[1440px] space-y-5 px-4 py-6">
      <div className="flex flex-wrap items-center justify-between gap-4 rounded-2xl border border-[#233354] bg-[#111B2E] p-5">
        <div>
          <h1 className="text-xl font-black text-white">
            PranaSetu Live Epics &amp; Delivery Dashboard
          </h1>
          <p className="text-xs text-slate-400">
            Synced directly from <code>docs/epics.json</code> &amp; live FastAPI module health.
          </p>
        </div>
        <div className="flex flex-wrap items-center gap-3">
          {health && (
            <div className="flex items-center gap-2 rounded-lg border border-[#00D4B6]/40 bg-[#00D4B6]/10 px-3 py-1.5 text-xs font-bold text-[#00D4B6]">
              <ShieldCheck className="h-4 w-4" />
              API LIVE &bull; {health.hospitals_seeded} Odisha Hospitals Seeded
            </div>
          )}
          <button
            onClick={load}
            className="flex items-center gap-1.5 rounded-lg border border-[#233354] bg-[#17233B] px-3 py-1.5 text-xs font-bold text-white hover:border-[#00D4B6]"
          >
            <RefreshCw className="h-3.5 w-3.5" /> Refresh
          </button>
        </div>
      </div>

      <div className="grid grid-cols-2 gap-3 sm:grid-cols-4">
        <div className="rounded-xl border border-[#233354] bg-[#111B2E] p-4">
          <div className="text-[11px] font-bold uppercase text-slate-400">Epics</div>
          <div className="mt-1 text-2xl font-black text-[#00D4B6]">{epics.length}</div>
        </div>
        <div className="rounded-xl border border-[#233354] bg-[#111B2E] p-4">
          <div className="text-[11px] font-bold uppercase text-slate-400">Stories</div>
          <div className="mt-1 text-2xl font-black text-white">{allStories.length}</div>
        </div>
        <div className="rounded-xl border border-[#233354] bg-[#111B2E] p-4">
          <div className="text-[11px] font-bold uppercase text-slate-400">Completed</div>
          <div className="mt-1 text-2xl font-black text-[#00D4B6]">{doneCount}</div>
        </div>
        <div className="rounded-xl border border-[#233354] bg-[#111B2E] p-4">
          <div className="text-[11px] font-bold uppercase text-slate-400">Completion</div>
          <div className="mt-1 text-2xl font-black text-[#F5A623]">{pct}%</div>
        </div>
      </div>

      {health && (
        <div className="flex flex-wrap gap-2 rounded-xl border border-[#233354] bg-[#111B2E] p-3">
          {Object.entries(health.modules).map(([k, v]) => (
            <span
              key={k}
              className="rounded-full border border-[#233354] bg-[#17233B] px-3 py-1 text-xs font-bold text-slate-200"
            >
              {k}: <span className="text-[#00D4B6]">{v}</span>
            </span>
          ))}
        </div>
      )}

      <div className="flex flex-wrap gap-3">
        <select
          value={filterEpic}
          onChange={(e) => setFilterEpic(e.target.value)}
          className="rounded-lg border border-[#233354] bg-[#111B2E] px-3 py-2 text-xs font-bold text-white"
        >
          <option value="ALL">All Epics</option>
          {epics.map((ep) => (
            <option key={ep.id} value={ep.id}>
              {ep.id}: {ep.title}
            </option>
          ))}
        </select>
        <select aria-label="Filter priority" value={filterPriority} onChange={e=>setFilterPriority(e.target.value)} className="rounded-lg border border-[#233354] bg-[#17233B] px-3 py-2 text-sm"><option value="ALL">All priorities</option><option value="P0">P0</option><option value="P1">P1</option></select>
        <select
          value={filterStatus}
          onChange={(e) => setFilterStatus(e.target.value)}
          className="rounded-lg border border-[#233354] bg-[#111B2E] px-3 py-2 text-xs font-bold text-white"
        >
          <option value="ALL">All Statuses</option>
          <option value="done">Done</option>
          <option value="in_progress">In Progress</option>
          <option value="todo">To Do</option>
        </select>
      </div>

      <div className="grid gap-4 lg:grid-cols-2">
        {epics
          .filter((ep) => filterEpic === "ALL" || ep.id === filterEpic)
          .map((ep) => {
            const stories = ep.stories.filter(
              (s) => (filterStatus === "ALL" || s.status === filterStatus) && (filterPriority === "ALL" || s.priority === filterPriority)
            );
            return (
              <section
                key={ep.id}
                className="rounded-2xl border border-[#233354] bg-[#111B2E] p-5"
              >
                <div className="flex items-start justify-between gap-2">
                  <div>
                    <div className="text-xs font-extrabold text-[#F5A623]">
                      {ep.id} &bull; {ep.day} &bull; {ep.layer}
                    </div>
                    <h2 className="text-base font-extrabold text-white">{ep.title}</h2>
                  </div>
                  <span className="rounded-full bg-[#00D4B6]/15 px-2.5 py-0.5 text-[11px] font-bold uppercase text-[#00D4B6]">
                    {ep.status}
                  </span>
                </div>
                <p className="mt-2 text-xs text-slate-300">{ep.summary}</p>
                <div className="mt-3 space-y-2">
                  {stories.map((s) => (
                    <div
                      key={s.id}
                      className="rounded-xl border border-[#233354] bg-[#17233B] p-3"
                    >
                      <div className="flex items-center justify-between gap-2">
                        <div className="flex items-center gap-2 text-xs font-bold text-white">
                          {s.status === "done" ? (
                            <CheckCircle2 className="h-4 w-4 text-[#00D4B6]" />
                          ) : (
                            <Clock className="h-4 w-4 text-[#F5A623]" />
                          )}
                          <span className="font-mono text-[#00D4B6]">{s.id}</span>
                          <span>{s.title}</span>
                        </div>
                        <span className="rounded bg-[#0B1221] px-2 py-0.5 text-[10px] font-bold uppercase text-slate-300">
                          {s.portal}
                        </span>
                      </div>
                      <ul className="mt-1.5 list-disc pl-5 text-[11px] text-slate-400">
                        {s.acceptance_criteria.map((ac, idx) => (
                          <li key={idx}>{ac}</li>
                        ))}
                      </ul>
                    </div>
                  ))}
                </div>
              </section>
            );
          })}
      </div>
    </main>
  );
}
