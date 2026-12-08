import { useEffect, useMemo, useState } from "react";
import {
  BarChart,
  Bar,
  CartesianGrid,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";
import {
  AlertTriangle,
  Building2,
  CheckCircle2,
  ClipboardList,
  Cpu,
  HeartHandshake,
  Hourglass,
  IndianRupee,
  LayoutDashboard,
  Scale,
  ShieldCheck,
  TrendingUp,
  UserCheck,
  UserPlus,
  Users,
  Wrench,
} from "lucide-react";
import api from "../api";
import { useLang } from "../i18n";
import DashboardShell from "../components/DashboardShell";
import CategoryIcon from "../components/CategoryIcon";
import FairnessSimulator from "../components/FairnessSimulator";
import StatusBadge from "../components/StatusBadge";
import { useToast } from "../components/ui";
import { StatCard } from "./CustomerOverview";
import { fmtINR, extractApiError, FALLBACK_SERVICES } from "../lib/cn";
import { useSceneData } from "../scene/SceneStore";

export default function AdminDashboard() {
  const { t, tr, tService, tServiceDesc } = useLang();
  const { toast } = useToast();
  const [tab, setTab] = useState("overview");
  const [stats, setStats] = useState(null);
  const [forecast, setForecast] = useState(null);
  const [fairnessEval, setFairnessEval] = useState(null);
  const [batchRes, setBatchRes] = useState(null);
  const [workers, setWorkers] = useState(null);
  const [bookings, setBookings] = useState(null);
  const [societies, setSocieties] = useState([]);
  const [welfareData, setWelfareData] = useState(null);
  const [grievances, setGrievances] = useState([]);
  const [ledger, setLedger] = useState([]);
  const [auditLogs, setAuditLogs] = useState([]);
  const [ledgerIntegrity, setLedgerIntegrity] = useState(null);
  const [services, setServices] = useState(FALLBACK_SERVICES);
  const [bookingFilter, setBookingFilter] = useState("all");
  const [skillTierPick, setSkillTierPick] = useState({});
  const [svc, setSvc] = useState({ name: "", name_hi: "", icon: "🛠️", base_price: 300 });
  const [socForm, setSocForm] = useState({ name: "", registration_no: "", zone: "South", city: "Bengaluru", contact_phone: "" });
  const [onboard, setOnboard] = useState({
    full_name: "", phone: "", email: "", password: "", address: "",
    zone: "Central", id_proof_no: "", eshram_id: "", skill_level: "Certified",
    society_id: "", experience_years: 3, hourly_rate: 350, skills: ["Electrician"],
  });
  const { setSceneData } = useSceneData();

  const load = () => {
    api.get("/admin/stats").then((r) => setStats(r.data)).catch(() => {});
    api.get("/ai/forecast").then((r) => setForecast(r.data.forecast)).catch(() => setForecast([]));
    api.get("/admin/fairness-eval").then((r) => setFairnessEval(r.data)).catch(() => {});
    api.get("/admin/workers").then((r) => setWorkers(r.data)).catch(() => setWorkers([]));
    api.get("/admin/bookings").then((r) => setBookings(r.data)).catch(() => setBookings([]));
    api.get("/admin/societies").then((r) => setSocieties(Array.isArray(r.data) ? r.data : [])).catch(() => {});
    api.get("/welfare/records").then((r) => setWelfareData(r.data)).catch(() => {});
    api.get("/grievances").then((r) => setGrievances(Array.isArray(r.data) ? r.data : [])).catch(() => {});
    api.get("/payments/ledger").then((r) => setLedger(Array.isArray(r.data) ? r.data : [])).catch(() => {});
    api.get("/admin/audit-logs").then((r) => setAuditLogs(Array.isArray(r.data) ? r.data : [])).catch(() => {});
    api.get("/admin/ledger-integrity").then((r) => setLedgerIntegrity(r.data)).catch(() => {});
    api.get("/services").then((r) => setServices(Array.isArray(r.data) && r.data.length > 0 ? r.data : FALLBACK_SERVICES)).catch(() => {});
  };

  useEffect(load, []);

  useEffect(() => {
    setSceneData({ stats, forecast, workers: workers || [], bookings: bookings || [], services });
  }, [stats, forecast, workers, bookings, services, setSceneData]);

  const verify = async (p, status) => {
    try {
      const tier = skillTierPick[p.profile_id] || p.skill_level || "Certified";
      await api.post(`/admin/workers/${p.profile_id}/verify`, { status, skill_level: tier });
      toast(status === "verified" ? `${p.name} verified (${tier})!` : `${p.name} rejected`);
      load();
    } catch (ex) {
      toast(extractApiError(ex, "Action failed"), "error");
    }
  };

  const runBatchAllocate = async () => {
    try {
      const { data } = await api.post("/admin/batch-allocate");
      setBatchRes(data);
      toast(`${tr("Hungarian Batch Assigned:")} ${data.assigned_count} / ${data.pending_count}`);
      load();
    } catch (ex) {
      toast(extractApiError(ex, "Batch allocation failed"), "error");
    }
  };

  const addService = async (e) => {
    e.preventDefault();
    try {
      await api.post("/services", svc);
      toast(tr("Service added to catalogue!"));
      setSvc({ name: "", name_hi: "", icon: "🛠️", base_price: 300 });
      load();
    } catch (ex) {
      toast(extractApiError(ex, "Could not add service"), "error");
    }
  };

  const createSociety = async (e) => {
    e.preventDefault();
    try {
      await api.post("/admin/societies", socForm);
      toast(tr("Cooperative society registered!"));
      setSocForm({ name: "", registration_no: "", zone: "South", city: "Bengaluru", contact_phone: "" });
      load();
    } catch (ex) {
      toast(extractApiError(ex, "Could not register society"), "error");
    }
  };

  const onboardWorker = async (e) => {
    e.preventDefault();
    try {
      await api.post("/admin/workers/onboard", {
        ...onboard,
        society_id: onboard.society_id ? Number(onboard.society_id) : null,
        experience_years: Number(onboard.experience_years) || 0,
        hourly_rate: Number(onboard.hourly_rate) || 350,
      });
      toast(tr("Artisan enrolled via society-assisted onboarding!"));
      setOnboard({
        full_name: "", phone: "", email: "", password: "", address: "",
        zone: "Central", id_proof_no: "", eshram_id: "", skill_level: "Certified",
        society_id: "", experience_years: 3, hourly_rate: 350, skills: ["Electrician"],
      });
      load();
    } catch (ex) {
      toast(extractApiError(ex, "Onboarding failed"), "error");
    }
  };

  const handleGrievance = async (g, action) => {
    try {
      await api.post(`/grievances/${g.id}/${action}`, {
        resolution_note: action === "escalate"
          ? "Escalated from Society desk to Federation Admin review"
          : "Resolved with cooperative fair-pay audit verification",
      });
      toast(action === "escalate" ? tr("Escalated to Federation") : tr("Grievance marked resolved"));
      load();
    } catch (ex) {
      toast(extractApiError(ex, "Action failed"), "error");
    }
  };

  const toggleWelfareStatus = async (rec) => {
    const next = rec.insurance_status === "active" ? "pending" : "active";
    try {
      await api.put(`/welfare/${rec.worker_id}`, { insurance_status: next });
      toast(tr("Insurance status updated"));
      load();
    } catch (ex) {
      toast(extractApiError(ex, "Could not update welfare status"), "error");
    }
  };

  const pending = (workers || []).filter((w) => w.verification_status === "pending");

  const filteredBookings = useMemo(() => {
    if (!bookings) return [];
    if (bookingFilter === "all") return bookings;
    if (bookingFilter === "active") return bookings.filter((b) => ["PENDING", "ACCEPTED", "IN_PROGRESS"].includes(b.status));
    if (bookingFilter === "completed") return bookings.filter((b) => b.status === "COMPLETED");
    if (bookingFilter === "cancelled") return bookings.filter((b) => ["CANCELLED", "REJECTED"].includes(b.status));
    return bookings;
  }, [bookings, bookingFilter]);

  const fairnessChartData = useMemo(() => {
    if (!fairnessEval?.baseline || !fairnessEval?.fair_aware) return [];
    return [
      {
        name: tr("Fairness Index"),
        baseline: Math.round((fairnessEval.baseline.jains_fairness_index || 0) * 100),
        fairAware: Math.round((fairnessEval.fair_aware.jains_fairness_index || 0) * 100),
      },
    ];
  }, [fairnessEval, tr]);

  const nav = [
    { key: "overview", label: t("overview"), icon: <LayoutDashboard className="h-4 w-4" /> },
    { key: "workers", label: t("workers"), icon: <Users className="h-4 w-4" /> },
    { key: "bookings", label: t("bookings"), icon: <ClipboardList className="h-4 w-4" /> },
    { key: "societies", label: tr("Societies & Welfare"), icon: <Building2 className="h-4 w-4" /> },
    { key: "governance", label: tr("Grievances & Ledger"), icon: <Scale className="h-4 w-4" /> },
    { key: "services", label: t("services"), icon: <Wrench className="h-4 w-4" /> },
  ];

  const titleOf = {
    overview: tr("Cooperative Overview"),
    workers: tr("Workers Directory"),
    bookings: tr("All Bookings"),
    societies: tr("Societies & Social Security"),
    governance: tr("Grievances, Ledger & Audit"),
    services: tr("Manage Services"),
  }[tab];

  return (
    <DashboardShell navItems={nav} active={tab} onNavigate={setTab} title={titleOf}>
      {tab === "overview" && (
        <div className="space-y-6">
          {stats ? (
            <div className="grid grid-cols-2 gap-4 lg:grid-cols-6">
              <StatCard icon={ShieldCheck} label={tr("Verified Artisans")} value={stats.workers_verified} tone="emerald" subtitle={tr("Active members")} />
              <StatCard icon={Hourglass} label={tr("Pending Verification")} value={stats.workers_pending} tone="amber" subtitle={tr("Awaiting review")} />
              <StatCard icon={Building2} label={tr("Co-op Societies")} value={stats.societies_count ?? societies.length} tone="teal" subtitle={tr("Federated guilds")} />
              <StatCard icon={AlertTriangle} label={tr("Open Grievances")} value={stats.grievances_open ?? 0} tone="amber" subtitle={tr("Society & Federation")} />
              <StatCard icon={CheckCircle2} label={tr("Completed Jobs")} value={stats.bookings_completed} tone="emerald" subtitle={tr("Settled jobs")} />
              <StatCard icon={IndianRupee} label={tr("Total Volume")} value={fmtINR(stats.revenue)} tone="gold" subtitle={`90% · 5% · 5%`} />
            </div>
          ) : (
            <div className="grid grid-cols-2 gap-4 lg:grid-cols-6">
              {Array.from({ length: 6 }).map((_, i) => (
                <div key={i} className="h-32 rounded-2xl border border-neutral-200 bg-neutral-100 animate-pulse" />
              ))}
            </div>
          )}

          {/* Hungarian Batch Allocation + Fairness vs Baseline Comparison */}
          <div className="grid gap-6 lg:grid-cols-2">
            <div className="rounded-2xl border border-neutral-200 bg-white p-6 shadow-xs space-y-4">
              <div className="flex items-center justify-between border-b border-neutral-100 pb-3">
                <div>
                  <h3 className="text-sm font-bold text-neutral-900 flex items-center gap-2">
                    <Cpu className="h-4 w-4 text-neutral-700" />
                    <span>{tr("Hungarian Batch Allocation")}</span>
                  </h3>
                  <p className="text-xs text-neutral-500 mt-0.5">
                    {tr("Optimal 1-to-1 simultaneous request matching maximizing F-Aware score.")}
                  </p>
                </div>
                <button type="button" onClick={runBatchAllocate} className="btn-primary-coop py-2 px-3.5 text-xs shrink-0">
                  {tr("Run Batch Allocate")}
                </button>
              </div>
              {batchRes ? (
                <div className="rounded-xl border border-emerald-200 bg-emerald-50/70 p-4 text-xs space-y-2">
                  <p className="font-bold text-emerald-900">
                    {tr("Assigned")} {batchRes.assigned_count} / {batchRes.pending_count} {tr("pending requests")}
                  </p>
                  {batchRes.assignments?.map((a) => (
                    <div key={a.booking_id} className="flex justify-between text-emerald-800 border-t border-emerald-200/70 pt-1">
                      <span>#{a.booking_code} ({tService(a.service)})</span>
                      <span className="font-semibold">{a.worker_name} ({Math.round(a.score * 100)}%)</span>
                    </div>
                  ))}
                </div>
              ) : (
                <p className="text-xs text-neutral-500">
                  {tr("Click Run Batch Allocate to assign all unassigned pending requests in polynomial time without starving newer artisans.")}
                </p>
              )}
            </div>

            <div className="rounded-2xl border border-neutral-200 bg-white p-6 shadow-xs space-y-4">
              <div className="flex items-center justify-between border-b border-neutral-100 pb-3">
                <div>
                  <h3 className="text-sm font-bold text-neutral-900 flex items-center gap-2">
                    <Scale className="h-4 w-4 text-neutral-700" />
                    <span>{tr("Fairness vs Nearest-Worker Baseline")}</span>
                  </h3>
                  <p className="text-xs text-neutral-500 mt-0.5">
                    {tr("Live Jain's Fairness Index comparison across verified artisans.")}
                  </p>
                </div>
                {fairnessEval && (
                  <span className="rounded-full bg-emerald-50 border border-emerald-200 px-2.5 py-0.5 text-xs font-bold text-emerald-700">
                    +{fairnessEval.fairness_gain_pct}% {tr("Fairness")}
                  </span>
                )}
              </div>
              {fairnessEval && (
                <div className="grid grid-cols-2 gap-3 text-xs">
                  <div className="rounded-xl border border-neutral-200 bg-neutral-50 p-3">
                    <p className="font-semibold text-neutral-500">{tr("Nearest-Worker Baseline")}</p>
                    <p className="text-lg font-extrabold text-neutral-900 mt-1">
                      {Math.round((fairnessEval.baseline?.jains_fairness_index || 0) * 100)}% JFI
                    </p>
                    <p className="text-[11px] text-neutral-500 mt-0.5">
                      {fairnessEval.baseline?.workers_with_zero_jobs} {tr("unallocated artisans")}
                    </p>
                  </div>
                  <div className="rounded-xl border border-emerald-200 bg-emerald-50/70 p-3">
                    <p className="font-semibold text-emerald-800">{tr("F-Aware + Hungarian")}</p>
                    <p className="text-lg font-extrabold text-emerald-900 mt-1">
                      {Math.round((fairnessEval.fair_aware?.jains_fairness_index || 0) * 100)}% JFI
                    </p>
                    <p className="text-[11px] text-emerald-800 mt-0.5">
                      {fairnessEval.fair_aware?.workers_with_zero_jobs} {tr("unallocated artisans")}
                    </p>
                  </div>
                </div>
              )}
              {fairnessChartData.length > 0 && (
                <div className="h-24 w-full">
                  <ResponsiveContainer width="100%" height="100%">
                    <BarChart data={fairnessChartData} layout="vertical">
                      <XAxis type="number" domain={[0, 100]} hide />
                      <YAxis type="category" dataKey="name" hide />
                      <Tooltip />
                      <Bar dataKey="baseline" name={tr("Nearest-Worker Baseline")} fill="#a3a3a3" radius={4} />
                      <Bar dataKey="fairAware" name={tr("F-Aware + Hungarian")} fill="#059669" radius={4} />
                    </BarChart>
                  </ResponsiveContainer>
                </div>
              )}
            </div>
          </div>

          <FairnessSimulator />

          <div className="grid gap-6 lg:grid-cols-2">
            <div className="rounded-2xl border border-neutral-200 bg-white p-6 shadow-xs">
              <div className="pb-3 border-b border-neutral-100 mb-4 flex items-center justify-between">
                <div>
                  <div className="flex items-center gap-2 text-sm font-bold text-neutral-900">
                    <TrendingUp className="h-4 w-4 text-neutral-700" />
                    <span>{tr("GBDT Zone & Hour Demand Forecast")}</span>
                  </div>
                  <p className="text-xs text-neutral-500 mt-0.5">
                    {tr("Gradient-Boosted Trees over zone, hour, day, holiday & weather")}
                  </p>
                </div>
                {forecast?.[0]?.model_rmse != null && (
                  <span className="rounded-full bg-neutral-100 px-2.5 py-0.5 text-[11px] font-bold text-neutral-700">
                    RMSE {forecast[0].model_rmse}
                  </span>
                )}
              </div>

              {forecast === null ? (
                <div className="h-56 rounded-xl border border-neutral-100 bg-neutral-50 animate-pulse" />
              ) : (
                <>
                  <div className="h-52 w-full">
                    <ResponsiveContainer width="100%" height="100%">
                      <BarChart data={forecast.slice(0, 8)}>
                        <CartesianGrid strokeDasharray="3 3" stroke="#e5e5e5" />
                        <XAxis dataKey="service" tick={{ fill: "#737373", fontSize: 10 }} interval={0} angle={-20} textAnchor="end" height={45} />
                        <YAxis tick={{ fill: "#737373", fontSize: 10 }} />
                        <Tooltip
                          contentStyle={{
                            backgroundColor: "#ffffff",
                            borderColor: "#e5e5e5",
                            borderRadius: "10px",
                            color: "#0f0f0f",
                            fontSize: "12px",
                          }}
                        />
                        <Bar dataKey="weekly_total" fill="#0f0f0f" radius={[6, 6, 0, 0]} />
                      </BarChart>
                    </ResponsiveContainer>
                  </div>
                  {forecast[0]?.zone_breakdown && (
                    <div className="mt-3 flex flex-wrap gap-2 border-t border-neutral-100 pt-3 text-[11px] text-neutral-600">
                      {forecast[0].zone_breakdown.map((zb) => (
                        <span key={zb.zone} className="rounded-md bg-neutral-100 px-2 py-0.5">
                          {tr(zb.zone)}: <strong>{zb.predicted_weekly}</strong>
                        </span>
                      ))}
                    </div>
                  )}
                </>
              )}
            </div>

            <div className="rounded-2xl border border-neutral-200 bg-white p-6 shadow-xs">
              <div className="pb-3 border-b border-neutral-100 mb-4 flex items-center justify-between">
                <div className="flex items-center gap-2 text-sm font-bold text-neutral-900">
                  <UserCheck className="h-4 w-4 text-amber-600" />
                  <span>{tr("Pending Worker Approvals")}</span>
                </div>
                <span className="rounded-full bg-amber-50 border border-amber-200 px-2.5 py-0.5 text-xs font-bold text-amber-700">
                  {pending.length} {tr("pending")}
                </span>
              </div>

              <div className="space-y-3 max-h-72 overflow-y-auto thin-scrollbar">
                {pending.length === 0 ? (
                  <div className="p-8 text-center text-neutral-500">
                    <CheckCircle2 className="h-8 w-8 text-neutral-400 mx-auto mb-2" />
                    <p className="text-sm font-bold text-neutral-800">{tr("All caught up!")}</p>
                    <p className="text-xs mt-1">{tr("No pending verification requests.")}</p>
                  </div>
                ) : (
                  pending.map((w) => (
                    <div
                      key={w.profile_id}
                      className="rounded-xl border border-neutral-200 bg-neutral-50 p-3.5 flex flex-col gap-3"
                    >
                      <div className="min-w-0">
                        <p className="font-bold text-neutral-900 text-sm">{w.name}</p>
                        <p className="text-xs text-neutral-500 mt-0.5">
                          {w.phone} · {w.experience_years} {tr("yrs exp")} · ID: {w.id_proof_no || tr("Pending")}
                        </p>
                        <div className="flex flex-wrap gap-1 mt-1.5">
                          {(w.skills || []).map((sk) => (
                            <span key={sk} className="rounded-full border border-neutral-200 bg-white px-2 py-0.5 text-[10px] font-medium text-neutral-700">
                              {tService(sk)}
                            </span>
                          ))}
                        </div>
                      </div>

                      <div className="flex flex-wrap items-center gap-2">
                        <select
                          value={skillTierPick[w.profile_id] || w.skill_level || "Certified"}
                          onChange={(e) => setSkillTierPick((m) => ({ ...m, [w.profile_id]: e.target.value }))}
                          className="rounded-lg border border-neutral-300 bg-white px-2.5 py-1 text-xs font-semibold text-neutral-800"
                        >
                          <option value="Apprentice">{tr("Apprentice")}</option>
                          <option value="Certified">{tr("Certified")}</option>
                          <option value="Master">{tr("Master")}</option>
                        </select>
                        <button type="button" onClick={() => verify(w, "verified")} className="btn-primary-coop py-1.5 px-3 text-xs">
                          {tr("Approve")}
                        </button>
                        <button type="button" onClick={() => verify(w, "rejected")} className="btn-secondary-coop py-1.5 px-3 text-xs">
                          {tr("Reject")}
                        </button>
                      </div>
                    </div>
                  ))
                )}
              </div>
            </div>
          </div>
        </div>
      )}

      {tab === "workers" && (
        <div className="space-y-6">
          <div className="rounded-2xl border border-neutral-200 bg-white p-6 shadow-xs">
            <h3 className="text-sm font-bold text-neutral-900 mb-3 flex items-center gap-2">
              <UserPlus className="h-4 w-4 text-neutral-700" />
              <span>{tr("Society-Assisted Artisan Onboarding")}</span>
            </h3>
            <form onSubmit={onboardWorker} className="grid grid-cols-1 sm:grid-cols-3 gap-3 text-xs">
              <input required placeholder={tr("Full Name")} value={onboard.full_name} onChange={(e) => setOnboard({ ...onboard, full_name: e.target.value })} className="rounded-lg border border-neutral-300 px-3 py-2 text-sm" />
              <input required placeholder={tr("Phone Number")} value={onboard.phone} onChange={(e) => setOnboard({ ...onboard, phone: e.target.value })} className="rounded-lg border border-neutral-300 px-3 py-2 text-sm" />
              <input required type="email" placeholder="artisan@sevacoop.in" value={onboard.email} onChange={(e) => setOnboard({ ...onboard, email: e.target.value })} className="rounded-lg border border-neutral-300 px-3 py-2 text-sm" />
              <input required type="password" minLength={8} placeholder={tr("Password (min 8 chars)")} value={onboard.password} onChange={(e) => setOnboard({ ...onboard, password: e.target.value })} className="rounded-lg border border-neutral-300 px-3 py-2 text-sm" />
              <input required placeholder={tr("Full Address")} value={onboard.address} onChange={(e) => setOnboard({ ...onboard, address: e.target.value })} className="rounded-lg border border-neutral-300 px-3 py-2 text-sm" />
              <input required placeholder={tr("ID Proof (Aadhaar / Voter)")} value={onboard.id_proof_no} onChange={(e) => setOnboard({ ...onboard, id_proof_no: e.target.value })} className="rounded-lg border border-neutral-300 px-3 py-2 text-sm" />
              <input placeholder={tr("e-Shram UAN (Optional)")} value={onboard.eshram_id} onChange={(e) => setOnboard({ ...onboard, eshram_id: e.target.value })} className="rounded-lg border border-neutral-300 px-3 py-2 text-sm" />
              <select value={onboard.society_id} onChange={(e) => setOnboard({ ...onboard, society_id: e.target.value })} className="rounded-lg border border-neutral-300 px-3 py-2 text-sm">
                <option value="">{tr("Default Cooperative Society")}</option>
                {societies.map((s) => (
                  <option key={s.id} value={s.id}>{s.name}</option>
                ))}
              </select>
              <select value={onboard.skill_level} onChange={(e) => setOnboard({ ...onboard, skill_level: e.target.value })} className="rounded-lg border border-neutral-300 px-3 py-2 text-sm">
                <option value="Apprentice">{tr("Apprentice")}</option>
                <option value="Certified">{tr("Certified")}</option>
                <option value="Master">{tr("Master")}</option>
              </select>
              <select value={onboard.skills[0]} onChange={(e) => setOnboard({ ...onboard, skills: [e.target.value] })} className="rounded-lg border border-neutral-300 px-3 py-2 text-sm">
                {services.map((s) => (
                  <option key={s.id} value={s.name}>{tService(s.name)}</option>
                ))}
              </select>
              <select value={onboard.zone} onChange={(e) => setOnboard({ ...onboard, zone: e.target.value })} className="rounded-lg border border-neutral-300 px-3 py-2 text-sm">
                {["Central", "North", "South", "East", "West"].map((z) => (
                  <option key={z} value={z}>{tr(z)}</option>
                ))}
              </select>
              <button type="submit" className="btn-primary-coop justify-center py-2 text-xs">
                {tr("Enroll & Verify Artisan")}
              </button>
            </form>
          </div>

          <div className="rounded-2xl border border-neutral-200 bg-white p-6 shadow-xs">
            <div className="pb-3 border-b border-neutral-100 mb-4 flex items-center justify-between">
              <h3 className="text-sm font-bold text-neutral-900">
                {tr("Registered Cooperative Workers")} ({(workers || []).length})
              </h3>
              <span className="text-xs font-semibold text-emerald-700 bg-emerald-50 px-2.5 py-1 rounded-full">
                {tr("90% Direct Payout Active")}
              </span>
            </div>

            <div className="overflow-x-auto text-xs sm:text-sm">
              <table className="w-full text-left">
                <thead>
                  <tr className="border-b border-neutral-200 text-xs font-semibold text-neutral-500">
                    <th className="py-3">{tr("Name")}</th>
                    <th>{tr("Society & Zone")}</th>
                    <th>{tr("Level")}</th>
                    <th>{tr("Skills")}</th>
                    <th>{tr("Visit Rate")}</th>
                    <th>{tr("Rating")}</th>
                    <th className="text-right">{tr("Status")}</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-neutral-100">
                  {(workers || []).map((w) => (
                    <tr key={w.profile_id} className="hover:bg-neutral-50">
                      <td className="py-3 font-semibold text-neutral-900">{w.name}</td>
                      <td className="text-neutral-600 text-xs">{w.society_name || "—"} ({tr(w.zone || "Central")})</td>
                      <td><span className="rounded-full bg-indigo-50 px-2 py-0.5 text-[11px] font-semibold text-indigo-800">{tr(w.skill_level || "Certified")}</span></td>
                      <td className="text-neutral-600">{(w.skills || []).map(tService).join(", ")}</td>
                      <td className="font-semibold text-neutral-900">₹{w.hourly_rate}</td>
                      <td className="font-semibold text-amber-600">{w.avg_rating || "4.9"}★</td>
                      <td className="text-right"><StatusBadge status={w.verification_status} /></td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </div>
        </div>
      )}

      {tab === "bookings" && (
        <div className="rounded-2xl border border-neutral-200 bg-white p-6 shadow-xs">
          <div className="pb-3 border-b border-neutral-100 mb-4 flex flex-col sm:flex-row sm:items-center sm:justify-between gap-3">
            <h3 className="text-sm font-bold text-neutral-900">
              {tr("All Platform Bookings")} ({(bookings || []).length})
            </h3>
            <div className="flex flex-wrap gap-1.5 text-xs">
              {["all", "active", "completed", "cancelled"].map((f) => (
                <button
                  key={f}
                  type="button"
                  onClick={() => setBookingFilter(f)}
                  className={`rounded-full px-3 py-1 font-semibold capitalize transition ${
                    bookingFilter === f
                      ? "bg-neutral-900 text-white"
                      : "border border-neutral-200 bg-neutral-50 text-neutral-600 hover:bg-neutral-100"
                  }`}
                >
                  {tr(f)}
                </button>
              ))}
            </div>
          </div>

          <div className="overflow-x-auto text-xs sm:text-sm">
            <table className="w-full text-left">
              <thead>
                <tr className="border-b border-neutral-200 text-xs font-semibold text-neutral-500">
                  <th className="py-3">{tr("Code")}</th>
                  <th>{tr("Service")}</th>
                  <th>{tr("Customer")}</th>
                  <th>{tr("Address")}</th>
                  <th>{tr("Amount")}</th>
                  <th className="text-right">{tr("Status")}</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-neutral-100">
                {filteredBookings.length === 0 ? (
                  <tr>
                    <td colSpan="6" className="py-10 text-center text-neutral-500">
                      {tr("No bookings found in this category")}
                    </td>
                  </tr>
                ) : (
                  filteredBookings.map((b) => (
                    <tr key={b.id} className="hover:bg-neutral-50">
                      <td className="py-3 font-mono font-bold text-neutral-900">#{b.code}</td>
                      <td className="font-semibold text-neutral-900">{tService(b.service_name || b.service?.name)}</td>
                      <td className="text-neutral-600">{b.customer_name || `${tr("Customer")} #${b.customer_id}`}</td>
                      <td className="text-neutral-500 truncate max-w-[200px]">{b.address}</td>
                      <td className="font-bold text-neutral-900">{fmtINR(b.final_cost || b.estimated_cost)}</td>
                      <td className="text-right"><StatusBadge status={b.status} /></td>
                    </tr>
                  ))
                )}
              </tbody>
            </table>
          </div>
        </div>
      )}

      {tab === "societies" && (
        <div className="space-y-6">
          <div className="grid gap-6 lg:grid-cols-12 items-start">
            <div className="lg:col-span-7 rounded-2xl border border-neutral-200 bg-white p-6 shadow-xs space-y-3">
              <h3 className="text-sm font-bold text-neutral-900">{tr("Registered Cooperative Societies")} ({societies.length})</h3>
              {societies.map((s) => (
                <div key={s.id} className="rounded-xl border border-neutral-200 bg-neutral-50 p-3.5 flex items-center justify-between text-xs">
                  <div>
                    <p className="font-bold text-neutral-900 text-sm">{s.name}</p>
                    <p className="text-neutral-500">{s.registration_no} · {s.city} ({tr(s.zone)})</p>
                  </div>
                  <div className="text-right">
                    <span className="font-bold text-neutral-900">{s.member_count} {tr("members")}</span>
                    <p className="text-[11px] text-emerald-700">{Math.round(s.coop_fee_pct * 100)}% Co-op · {Math.round(s.welfare_rate_pct * 100)}% Welfare</p>
                  </div>
                </div>
              ))}
            </div>

            <form onSubmit={createSociety} className="lg:col-span-5 rounded-2xl border border-neutral-200 bg-white p-6 shadow-xs space-y-3">
              <h3 className="text-sm font-bold text-neutral-900">{tr("Register Cooperative Society")}</h3>
              <input required placeholder={tr("Society Name")} value={socForm.name} onChange={(e) => setSocForm({ ...socForm, name: e.target.value })} className="w-full rounded-lg border border-neutral-300 px-3.5 py-2 text-sm" />
              <input required placeholder={tr("Registration No (e.g. BLR-COOP-04)")} value={socForm.registration_no} onChange={(e) => setSocForm({ ...socForm, registration_no: e.target.value })} className="w-full rounded-lg border border-neutral-300 px-3.5 py-2 text-sm" />
              <div className="grid grid-cols-2 gap-3">
                <input required placeholder={tr("City")} value={socForm.city} onChange={(e) => setSocForm({ ...socForm, city: e.target.value })} className="rounded-lg border border-neutral-300 px-3.5 py-2 text-sm" />
                <select value={socForm.zone} onChange={(e) => setSocForm({ ...socForm, zone: e.target.value })} className="rounded-lg border border-neutral-300 px-3.5 py-2 text-sm">
                  {["Central", "North", "South", "East", "West"].map((z) => (
                    <option key={z} value={z}>{tr(z)}</option>
                  ))}
                </select>
              </div>
              <input placeholder={tr("Contact Phone")} value={socForm.contact_phone} onChange={(e) => setSocForm({ ...socForm, contact_phone: e.target.value })} className="w-full rounded-lg border border-neutral-300 px-3.5 py-2 text-sm" />
              <button type="submit" className="btn-primary-coop w-full justify-center py-2.5 text-sm">{tr("Create Society")}</button>
            </form>
          </div>

          {welfareData && (
            <div className="rounded-2xl border border-neutral-200 bg-white p-6 shadow-xs">
              <div className="flex items-center justify-between border-b border-neutral-100 pb-3 mb-4">
                <h3 className="text-sm font-bold text-neutral-900 flex items-center gap-2">
                  <HeartHandshake className="h-4 w-4 text-emerald-700" />
                  <span>{tr("Welfare, Insurance & e-Shram Registry")}</span>
                </h3>
                <span className="rounded-full bg-emerald-50 border border-emerald-200 px-3 py-1 text-xs font-bold text-emerald-800">
                  {tr("Total Welfare Pool")}: {fmtINR(welfareData.total_welfare_pool)}
                </span>
              </div>
              <div className="overflow-x-auto text-xs">
                <table className="w-full text-left">
                  <thead>
                    <tr className="border-b border-neutral-200 text-neutral-500">
                      <th className="py-2">{tr("Artisan")}</th>
                      <th>{tr("e-Shram UAN")}</th>
                      <th>{tr("Policy No.")}</th>
                      <th>{tr("Coverage")}</th>
                      <th>{tr("Welfare Reserve")}</th>
                      <th className="text-right">{tr("Status")}</th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-neutral-100">
                    {(welfareData.records || []).slice(0, 15).map((r) => (
                      <tr key={r.id}>
                        <td className="py-2 font-semibold text-neutral-900">{r.worker_name}</td>
                        <td className="font-mono text-neutral-600">{r.eshram_id || "—"}</td>
                        <td className="font-mono text-neutral-600">{r.insurance_policy_no}</td>
                        <td>{fmtINR(r.coverage_amount)}</td>
                        <td className="font-bold text-emerald-700">{fmtINR(r.welfare_balance)}</td>
                        <td className="text-right">
                          <button type="button" onClick={() => toggleWelfareStatus(r)} className="rounded-full border border-neutral-200 bg-neutral-50 px-2.5 py-0.5 text-[11px] font-semibold hover:bg-neutral-100">
                            {tr(r.insurance_status)}
                          </button>
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            </div>
          )}
        </div>
      )}

      {tab === "governance" && (
        <div className="space-y-6">
          <div className="rounded-2xl border border-neutral-200 bg-white p-6 shadow-xs space-y-3">
            <h3 className="text-sm font-bold text-neutral-900">{tr("Two-Tier Grievance Redressal (Society -> Federation)")}</h3>
            {grievances.length === 0 ? (
              <p className="text-xs text-neutral-500 py-4">{tr("No open or past grievances.")}</p>
            ) : (
              grievances.map((g) => (
                <div key={g.id} className="rounded-xl border border-neutral-200 bg-neutral-50 p-3.5 flex flex-col sm:flex-row sm:items-center justify-between gap-3 text-xs">
                  <div>
                    <div className="flex flex-wrap items-center gap-2">
                      <span className="font-mono font-bold text-neutral-900">{g.ticket_code}</span>
                      <span>{g.raised_by_name}</span>
                      <span className="rounded-full bg-white border px-2 py-0.5 text-[10px] font-semibold uppercase">{tr(g.level)}</span>
                      <span className="rounded-full bg-amber-50 border border-amber-200 px-2 py-0.5 text-[10px] font-bold text-amber-800">{tr(g.status)}</span>
                    </div>
                    <p className="mt-1 text-neutral-700">{g.description}</p>
                    {g.resolution_note && <p className="mt-1 text-emerald-700">{tr("Resolution")}: {g.resolution_note}</p>}
                  </div>
                  {g.status !== "RESOLVED" && (
                    <div className="flex items-center gap-2 shrink-0">
                      {g.level === "society" && (
                        <button type="button" onClick={() => handleGrievance(g, "escalate")} className="btn-secondary-coop py-1.5 px-3 text-xs">
                          {tr("Escalate to Federation")}
                        </button>
                      )}
                      <button type="button" onClick={() => handleGrievance(g, "resolve")} className="btn-primary-coop py-1.5 px-3 text-xs">
                        {tr("Resolve")}
                      </button>
                    </div>
                  )}
                </div>
              ))
            )}
          </div>

          <div className="rounded-2xl border border-neutral-200 bg-white p-5 shadow-xs flex flex-col sm:flex-row sm:items-center sm:justify-between gap-4">
            <div className="space-y-1">
              <div className="flex items-center gap-2 text-sm font-bold text-neutral-900">
                <ShieldCheck className="h-4 w-4 text-emerald-700" />
                <span>{tr("SHA-256 Tamper-Evident Chain Verification")}</span>
                {ledgerIntegrity && (
                  <span
                    className={`shrink-0 whitespace-nowrap rounded-full border px-2.5 py-0.5 text-[11px] font-bold ${
                      ledgerIntegrity.ledger_valid && ledgerIntegrity.audit_valid
                        ? "border-emerald-200 bg-emerald-50 text-emerald-800"
                        : "border-rose-200 bg-rose-50 text-rose-700"
                    }`}
                  >
                    {ledgerIntegrity.ledger_valid && ledgerIntegrity.audit_valid
                      ? tr("Chain Intact")
                      : tr("Tamper Detected")}
                  </span>
                )}
              </div>
              {ledgerIntegrity && (
                <p className="text-xs text-neutral-500">
                  {tr("Ledger Entries:")} <strong>{ledgerIntegrity.ledger_entries_checked}</strong> ·{" "}
                  {tr("Audit Events:")} <strong>{ledgerIntegrity.audit_entries_checked}</strong> ·{" "}
                  <span className="font-mono text-[11px]">
                    SHA256: {ledgerIntegrity.audit_head_hash?.slice(0, 16)}…
                  </span>
                </p>
              )}
            </div>
            <button
              type="button"
              onClick={async () => {
                try {
                  const r = await api.get("/admin/ledger-integrity");
                  setLedgerIntegrity(r.data);
                  toast(
                    r.data.ledger_valid && r.data.audit_valid
                      ? tr("SHA-256 Ledger & Audit chain verified with zero tampering!")
                      : tr("Tamper alert: hash mismatch found!"),
                    r.data.ledger_valid && r.data.audit_valid ? "success" : "error"
                  );
                } catch (ex) {
                  toast(extractApiError(ex, "Integrity check failed"), "error");
                }
              }}
              className="btn-primary-coop py-2 px-4 text-xs shrink-0"
            >
              {tr("Verify SHA-256 Chain")}
            </button>
          </div>

          <div className="grid gap-6 lg:grid-cols-2">
            <div className="rounded-2xl border border-neutral-200 bg-white p-6 shadow-xs">
              <h3 className="text-sm font-bold text-neutral-900 mb-3">{tr("3-Way Wage, Co-op Fee & Welfare Ledger")}</h3>
              {ledger.length === 0 ? (
                <p className="text-xs text-neutral-500 py-4">{tr("No ledger transactions recorded yet.")}</p>
              ) : (
                <div className="overflow-x-auto text-xs max-h-64 overflow-y-auto">
                  <table className="w-full text-left">
                    <thead>
                      <tr className="border-b border-neutral-200 text-neutral-500">
                        <th className="py-2">{tr("Invoice")}</th>
                        <th>{tr("Gross")}</th>
                        <th>{tr("Wage (90%)")}</th>
                        <th>{tr("Co-op Fee (5%)")}</th>
                        <th>{tr("Welfare (5%)")}</th>
                        <th>{tr("SHA-256")}</th>
                      </tr>
                    </thead>
                    <tbody className="divide-y divide-neutral-100">
                      {ledger.map((e) => (
                        <tr key={e.id}>
                          <td className="py-2 font-mono font-semibold">{e.invoice_no}</td>
                          <td>{fmtINR(e.gross_amount)}</td>
                          <td className="text-emerald-700 font-semibold">{fmtINR(e.worker_wage)}</td>
                          <td>{fmtINR(e.coop_fee)}</td>
                          <td className="text-indigo-700 font-semibold">{fmtINR(e.welfare_contribution)}</td>
                          <td className="font-mono text-[10px] text-neutral-500">
                            {e.entry_hash ? `#${e.entry_hash.slice(0, 8)}` : "—"}
                          </td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              )}
            </div>

            <div className="rounded-2xl border border-neutral-200 bg-white p-6 shadow-xs">
              <h3 className="text-sm font-bold text-neutral-900 mb-3">{tr("Immutable System Audit Log")}</h3>
              <div className="space-y-2 max-h-64 overflow-y-auto thin-scrollbar text-xs">
                {auditLogs.map((a) => (
                  <div key={a.id} className="rounded-lg border border-neutral-200 bg-neutral-50 px-3 py-2">
                    <div className="flex justify-between font-semibold text-neutral-900">
                      <span>{a.action}</span>
                      <span className="font-mono text-[10px] text-neutral-500">
                        {a.entry_hash ? `#${a.entry_hash.slice(0, 8)} · ` : ""}
                        {a.created_at.slice(0, 19).replace("T", " ")}
                      </span>
                    </div>
                    <p className="text-neutral-600">{a.actor_name} ({a.actor_role}) · {a.detail}</p>
                  </div>
                ))}
              </div>
            </div>
          </div>
        </div>
      )}

      {tab === "services" && (
        <div className="grid gap-6 lg:grid-cols-12 items-start">
          <div className="lg:col-span-7 rounded-2xl border border-neutral-200 bg-white p-6 shadow-xs">
            <h3 className="text-sm font-bold text-neutral-900 mb-4">
              {tr("Active Services")} ({services.length})
            </h3>
            <div className="space-y-2.5">
              {services.map((s) => (
                <div
                  key={s.id}
                  className="rounded-xl border border-neutral-200 bg-neutral-50 p-3.5 flex items-center justify-between gap-3"
                >
                  <div className="flex items-center gap-3 min-w-0">
                    <div className="flex h-9 w-9 shrink-0 items-center justify-center rounded-lg bg-white border border-neutral-200 text-neutral-900">
                      <CategoryIcon name={s.name} className="h-4 w-4" />
                    </div>
                    <div className="min-w-0">
                      <p className="font-bold text-neutral-900 text-sm">{tService(s.name)}</p>
                      <p className="text-xs text-neutral-500 truncate">{tServiceDesc(s.name, s.description)}</p>
                    </div>
                  </div>
                  <span className="font-bold text-neutral-900 text-xs shrink-0">{tr("From")} ₹{s.base_price}</span>
                </div>
              ))}
            </div>
          </div>

          <div className="lg:col-span-5 rounded-2xl border border-neutral-200 bg-white p-6 shadow-xs">
            <h3 className="text-sm font-bold text-neutral-900 mb-4">
              {tr("Add New Cooperative Service")}
            </h3>
            <form onSubmit={addService} className="space-y-3.5">
              <div className="space-y-1">
                <label className="text-xs font-semibold text-neutral-700">{tr("Service Name")}</label>
                <input
                  value={svc.name}
                  onChange={(e) => setSvc({ ...svc, name: e.target.value })}
                  placeholder="e.g. Solar Panel Technician"
                  maxLength={100}
                  required
                  className="w-full rounded-lg border border-neutral-300 bg-white px-3.5 py-2 text-sm text-neutral-900"
                />
              </div>
              <div className="space-y-1">
                <label className="text-xs font-semibold text-neutral-700">{tr("Hindi Name")}</label>
                <input
                  value={svc.name_hi}
                  onChange={(e) => setSvc({ ...svc, name_hi: e.target.value })}
                  placeholder="e.g. सोलर पैनल"
                  maxLength={100}
                  className="w-full rounded-lg border border-neutral-300 bg-white px-3.5 py-2 text-sm text-neutral-900"
                />
              </div>
              <div className="space-y-1">
                <label className="text-xs font-semibold text-neutral-700">{tr("Base Visit Rate (₹)")}</label>
                <input
                  type="number"
                  min={0}
                  max={100000}
                  value={svc.base_price}
                  onChange={(e) => setSvc({ ...svc, base_price: Number(e.target.value) })}
                  className="w-full rounded-lg border border-neutral-300 bg-white px-3.5 py-2 text-sm text-neutral-900"
                />
              </div>
              <button type="submit" className="btn-primary-coop w-full py-2.5 justify-center mt-2">
                {tr("Add Service to Directory")}
              </button>
            </form>
          </div>
        </div>
      )}
    </DashboardShell>
  );
}
