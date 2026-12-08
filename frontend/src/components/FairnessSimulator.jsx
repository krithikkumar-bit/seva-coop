import { useEffect, useState } from "react";
import { Play, RefreshCw, Sparkles } from "lucide-react";
import {
  ResponsiveContainer,
  BarChart,
  Bar,
  XAxis,
  YAxis,
  Tooltip,
  CartesianGrid,
  Legend,
} from "recharts";
import api from "../api";
import { useLang } from "../i18n";
import { cn, extractApiError } from "../lib/cn";
import { useToast } from "./ui";

const SCENARIOS = [
  { key: "rush_hour", label: "Rush Hour Hotspot" },
  { key: "zone_flood", label: "Single Zone Flood" },
  { key: "balanced", label: "Balanced Multi-Zone" },
];

const ZONES = ["All", "Central", "North", "South", "East", "West"];

function DispatchMap({ title, subtitle, workers, tasks, mode, stepLimit, badgeText, badgeTone }) {
  const { tr } = useLang();
  const [hovered, setHovered] = useState(null);

  const workerMap = new Map(workers.map((w) => [w.user_id, w]));
  const visibleTasks = tasks.slice(0, stepLimit);

  const getWorkerLoad = (w) => {
    let count = 0;
    for (const t of visibleTasks) {
      const assigned = mode === "baseline" ? t.baseline_worker_id : t.fair_worker_id;
      if (assigned === w.user_id) count += 1;
    }
    return count;
  };

  return (
    <div className="rounded-xl border border-neutral-200 bg-neutral-50/70 p-4 space-y-3">
      <div className="flex items-start justify-between gap-2">
        <div>
          <h4 className="text-xs font-bold text-neutral-900">{title}</h4>
          <p className="text-[11px] text-neutral-500">{subtitle}</p>
        </div>
        <span
          className={cn(
            "rounded-full border px-2.5 py-0.5 text-[11px] font-bold shrink-0",
            badgeTone === "emerald"
              ? "border-emerald-200 bg-emerald-50 text-emerald-700"
              : "border-neutral-300 bg-white text-neutral-700"
          )}
        >
          {badgeText}
        </span>
      </div>

      <div className="relative rounded-xl border border-neutral-200 bg-white overflow-hidden">
        <svg viewBox="0 0 100 100" className="w-full h-64 select-none">
          {/* Subtle grid */}
          {[25, 50, 75].map((p) => (
            <g key={p} stroke="#f1f5f9" strokeWidth="0.35">
              <line x1={p} y1="0" x2={p} y2="100" />
              <line x1="0" y1={p} x2="100" y2={p} />
            </g>
          ))}
          <text x="50" y="7" textAnchor="middle" fontSize="3.2" fill="#94a3b8" fontWeight="600">NORTH</text>
          <text x="50" y="96" textAnchor="middle" fontSize="3.2" fill="#94a3b8" fontWeight="600">SOUTH</text>
          <text x="5" y="51" fontSize="3.2" fill="#94a3b8" fontWeight="600">W</text>
          <text x="95" y="51" textAnchor="end" fontSize="3.2" fill="#94a3b8" fontWeight="600">E</text>

          {/* Assignment edges */}
          {visibleTasks.map((t) => {
            const wid = mode === "baseline" ? t.baseline_worker_id : t.fair_worker_id;
            const w = workerMap.get(wid);
            if (!w) return null;
            return (
              <line
                key={`edge-${t.task_idx}`}
                x1={t.x}
                y1={t.y}
                x2={w.x}
                y2={w.y}
                stroke={mode === "baseline" ? "#f97316" : "#059669"}
                strokeWidth="0.55"
                strokeOpacity="0.65"
                strokeDasharray={mode === "baseline" ? "1.2 1" : "none"}
              />
            );
          })}

          {/* Customer task pins */}
          {visibleTasks.map((t) => (
            <circle
              key={`task-${t.task_idx}`}
              cx={t.x}
              cy={t.y}
              r="1.35"
              fill={mode === "baseline" ? "#ea580c" : "#4f46e5"}
              opacity="0.85"
            />
          ))}

          {/* Artisan nodes */}
          {workers.map((w) => {
            const load = getWorkerLoad(w);
            const r = Math.min(4.8, 2.2 + load * 0.55);
            const fill =
              load === 0
                ? "#d4d4d8"
                : mode === "baseline" && load >= 3
                ? "#ef4444"
                : "#059669";
            const stroke = hovered?.user_id === w.user_id ? "#0f172a" : "#ffffff";
            return (
              <g
                key={`wrk-${w.user_id}`}
                onMouseEnter={() => setHovered({ ...w, load })}
                onMouseLeave={() => setHovered(null)}
                className="cursor-pointer"
              >
                <circle
                  cx={w.x}
                  cy={w.y}
                  r={r}
                  fill={fill}
                  stroke={stroke}
                  strokeWidth="0.6"
                />
                {load > 0 && (
                  <text
                    x={w.x}
                    y={w.y + 0.9}
                    textAnchor="middle"
                    fontSize="2.4"
                    fontWeight="bold"
                    fill="#ffffff"
                  >
                    {load}
                  </text>
                )}
              </g>
            );
          })}
        </svg>

        {hovered && (
          <div className="absolute bottom-2 left-2 rounded-lg border border-neutral-200 bg-white/95 px-2.5 py-1.5 text-[11px] shadow-md pointer-events-none">
            <p className="font-bold text-neutral-900">{hovered.name}</p>
            <p className="text-neutral-500">
              {tr(hovered.zone)} · {tr(hovered.skill_level)} · {tr("Assigned")}: <strong>{hovered.load}</strong>
            </p>
          </div>
        )}
      </div>

      <div className="flex flex-wrap items-center gap-3 text-[10px] text-neutral-500">
        <span className="inline-flex items-center gap-1"><span className="h-2 w-2 rounded-full bg-zinc-300 inline-block" /> 0 {tr("Starved")}</span>
        <span className="inline-flex items-center gap-1"><span className="h-2 w-2 rounded-full bg-emerald-600 inline-block" /> {tr("Balanced")}</span>
        <span className="inline-flex items-center gap-1"><span className="h-2 w-2 rounded-full bg-rose-500 inline-block" /> 3+ {tr("Overloaded")}</span>
        <span className="inline-flex items-center gap-1"><span className="h-2 w-2 rounded-full bg-indigo-600 inline-block" /> {tr("Customer Request")}</span>
      </div>
    </div>
  );
}

export default function FairnessSimulator() {
  const { tr } = useLang();
  const { toast } = useToast();
  const [scenario, setScenario] = useState("rush_hour");
  const [zone, setZone] = useState("All");
  const [numReq, setNumReq] = useState(16);
  const [sim, setSim] = useState(null);
  const [loading, setLoading] = useState(false);
  const [stepLimit, setStepLimit] = useState(16);
  const [playing, setPlaying] = useState(false);

  const runSimulation = async (sc = scenario, n = numReq, z = zone) => {
    setLoading(true);
    try {
      const res = await api.post("/admin/simulate-dispatch", {
        scenario: sc,
        num_requests: n,
        zone: z,
      });
      setSim(res.data);
      setStepLimit(res.data.tasks?.length || n);
      setPlaying(false);
    } catch (ex) {
      toast(extractApiError(ex, "Could not run simulation"), "error");
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    runSimulation("rush_hour", 16, "All");
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  useEffect(() => {
    if (!playing || !sim?.tasks?.length) return;
    if (stepLimit >= sim.tasks.length) {
      setPlaying(false);
      return;
    }
    const timer = setTimeout(() => setStepLimit((s) => s + 1), 160);
    return () => clearTimeout(timer);
  }, [playing, stepLimit, sim]);

  const animateReplay = () => {
    if (!sim?.tasks?.length) return;
    setStepLimit(1);
    setPlaying(true);
  };

  const chartData = (sim?.workers || []).map((w) => ({
    name: w.name.split(" ")[0],
    Baseline: w.baseline_jobs,
    FairHungarian: w.fair_jobs,
  }));

  return (
    <div className="rounded-2xl border border-neutral-200 bg-white p-6 shadow-xs space-y-5">
      <div className="flex flex-col lg:flex-row lg:items-center lg:justify-between gap-4 border-b border-neutral-100 pb-4">
        <div>
          <h3 className="text-sm font-bold text-neutral-900 flex items-center gap-2">
            <Sparkles className="h-4 w-4 text-emerald-700" />
            <span>{tr("Interactive 2D Fairness Dispatch Simulator")}</span>
          </h3>
          <p className="text-xs text-neutral-500 mt-0.5">
            {tr("Watch how F-Aware + Hungarian optimal 1-to-1 matching prevents artisan starvation during peak rush hour.")}
          </p>
        </div>

        <div className="flex flex-wrap items-center gap-2">
          <div className="inline-flex rounded-lg bg-neutral-100 p-0.5 border border-neutral-200 text-xs">
            {SCENARIOS.map((sc) => (
              <button
                key={sc.key}
                type="button"
                onClick={() => {
                  setScenario(sc.key);
                  runSimulation(sc.key, numReq, zone);
                }}
                className={cn(
                  "rounded-md px-2.5 py-1 font-semibold transition",
                  scenario === sc.key ? "bg-neutral-900 text-white" : "text-neutral-600 hover:text-neutral-900"
                )}
              >
                {tr(sc.label)}
              </button>
            ))}
          </div>

          <select
            value={zone}
            onChange={(e) => {
              const nextZ = e.target.value;
              setZone(nextZ);
              runSimulation(scenario, numReq, nextZ);
            }}
            className="rounded-lg border border-neutral-300 bg-white px-2.5 py-1.5 text-xs font-semibold text-neutral-800"
          >
            {ZONES.map((z) => (
              <option key={z} value={z}>{z === "All" ? tr("All Zones") : tr(z)}</option>
            ))}
          </select>

          <label className="flex items-center gap-1.5 text-xs text-neutral-600">
            <span>{numReq} {tr("Requests")}</span>
            <input
              type="range"
              min={8}
              max={24}
              step={2}
              value={numReq}
              onChange={(e) => setNumReq(Number(e.target.value))}
              className="w-20 accent-neutral-900"
            />
          </label>

          <button
            type="button"
            onClick={() => runSimulation(scenario, numReq, zone)}
            disabled={loading}
            className="btn-primary-coop py-1.5 px-3 text-xs"
          >
            <RefreshCw className={cn("h-3.5 w-3.5", loading && "animate-spin")} />
            <span>{tr("Simulate")}</span>
          </button>
          <button
            type="button"
            onClick={animateReplay}
            className="btn-secondary-coop py-1.5 px-3 text-xs"
          >
            <Play className="h-3.5 w-3.5" />
            <span>{tr("Animate")}</span>
          </button>
        </div>
      </div>

      {sim && (
        <>
          <div className="grid gap-4 lg:grid-cols-2">
            <DispatchMap
              title={tr("Nearest-Worker Baseline")}
              subtitle={`${tr("Unallocated:")} ${sim.baseline_summary.workers_with_zero_jobs} · ${tr("Max Load:")} ${sim.baseline_summary.max_load} · ${sim.baseline_summary.avg_distance_km} km`}
              workers={sim.workers}
              tasks={sim.tasks}
              mode="baseline"
              stepLimit={stepLimit}
              badgeText={`${Math.round((sim.baseline_summary.jains_fairness_index || 0) * 100)}% JFI`}
              badgeTone="neutral"
            />
            <DispatchMap
              title={tr("F-Aware + Hungarian")}
              subtitle={`${tr("Unallocated:")} ${sim.fair_summary.workers_with_zero_jobs} · ${tr("Max Load:")} ${sim.fair_summary.max_load} · ${sim.fair_summary.avg_distance_km} km`}
              workers={sim.workers}
              tasks={sim.tasks}
              mode="fair"
              stepLimit={stepLimit}
              badgeText={`${Math.round((sim.fair_summary.jains_fairness_index || 0) * 100)}% JFI (+${sim.fair_summary.fairness_gain_pct}%)`}
              badgeTone="emerald"
            />
          </div>

          {chartData.length > 0 && (
            <div className="rounded-xl border border-neutral-200 bg-neutral-50/50 p-4">
              <p className="text-xs font-bold text-neutral-800 mb-2">
                {tr("Per-Artisan Job Allocation Distribution (Greedy vs F-Aware + Hungarian)")}
              </p>
              <div className="h-44 w-full">
                <ResponsiveContainer width="100%" height="100%">
                  <BarChart data={chartData}>
                    <CartesianGrid strokeDasharray="3 3" stroke="#e5e5e5" />
                    <XAxis dataKey="name" tick={{ fill: "#525252", fontSize: 10 }} />
                    <YAxis allowDecimals={false} tick={{ fill: "#525252", fontSize: 10 }} />
                    <Tooltip />
                    <Legend wrapperStyle={{ fontSize: "11px" }} />
                    <Bar dataKey="Baseline" name={tr("Nearest-Worker Baseline")} fill="#a3a3a3" radius={[4, 4, 0, 0]} />
                    <Bar dataKey="FairHungarian" name={tr("F-Aware + Hungarian")} fill="#059669" radius={[4, 4, 0, 0]} />
                  </BarChart>
                </ResponsiveContainer>
              </div>
            </div>
          )}
        </>
      )}
    </div>
  );
}
