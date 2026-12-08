import { useEffect, useMemo, useState } from "react";
import {
  AlertTriangle,
  Briefcase,
  CheckCircle2,
  ClipboardList,
  HeartHandshake,
  IndianRupee,
  KeyRound,
  LayoutDashboard,
  Printer,
  QrCode,
  ShieldCheck,
  Star,
  TrendingUp,
  UserCog,
  Volume2,
  Wallet,
} from "lucide-react";
import { QRCodeSVG } from "qrcode.react";
import {
  ResponsiveContainer,
  BarChart,
  Bar,
  XAxis,
  YAxis,
  Tooltip,
  CartesianGrid,
} from "recharts";
import api from "../api";
import { useLang } from "../i18n";
import DashboardShell from "../components/DashboardShell";
import CategoryIcon from "../components/CategoryIcon";
import StatusBadge from "../components/StatusBadge";
import Modal from "../components/Modal";
import Stars from "../components/Stars";
import { Avatar, useToast } from "../components/ui";
import { StatCard } from "./CustomerOverview";
import { cn, extractApiError, FALLBACK_SERVICES, fmtINR } from "../lib/cn";
import { speakText } from "../lib/voice";
import { useSceneData } from "../scene/SceneStore";

const JOB_TIMELINE_STEPS = [
  { key: "PENDING", label: "Requested" },
  { key: "ACCEPTED", label: "Accepted" },
  { key: "IN_PROGRESS", label: "In Progress" },
  { key: "COMPLETED", label: "Completed" },
];

function JobTimeline({ status }) {
  const { tr } = useLang();
  const isCancelled = status === "CANCELLED" || status === "REJECTED";
  const stepIdx = { PENDING: 0, ACCEPTED: 1, IN_PROGRESS: 2, COMPLETED: 3 }[status] ?? -1;

  if (isCancelled) {
    return (
      <div className="mt-3 rounded-xl border border-rose-200 bg-rose-50 px-3 py-2 text-xs font-medium text-rose-700">
        {tr("Job was")} {tr(status.toLowerCase())}.
      </div>
    );
  }

  return (
    <div className="mt-4 pt-3 border-t border-neutral-100">
      <div className="relative flex items-center justify-between">
        <div className="absolute left-4 right-4 top-2.5 h-1 rounded-full bg-neutral-100 z-0">
          <div
            className="h-full rounded-full bg-neutral-900 transition-all duration-500"
            style={{ width: `${(Math.max(0, stepIdx) / 3) * 100}%` }}
          />
        </div>

        {JOB_TIMELINE_STEPS.map((step, idx) => {
          const isDone = stepIdx > idx;
          const isCurrent = stepIdx === idx;
          return (
            <div key={step.key} className="relative z-10 flex flex-col items-center">
              <div
                className={`flex h-5 w-5 items-center justify-center rounded-full text-[10px] font-bold transition-all ${
                  isDone
                    ? "bg-neutral-900 text-white"
                    : isCurrent
                    ? "border-2 border-neutral-900 bg-white text-neutral-900"
                    : "border border-neutral-200 bg-neutral-50 text-neutral-400"
                }`}
              >
                {isDone ? "✓" : idx + 1}
              </div>
              <span
                className={`mt-1 text-[10px] font-semibold ${
                  isCurrent ? "text-neutral-900" : isDone ? "text-neutral-900" : "text-neutral-400"
                }`}
              >
                {tr(step.label)}
              </span>
            </div>
          );
        })}
      </div>
    </div>
  );
}

function JobRow({ b, onAct, onStartOtp, onComplete, onRateCustomer, onSpeak }) {
  const { tr, tService, lang } = useLang();
  return (
    <div className="rounded-2xl border border-neutral-200 bg-white p-5 shadow-xs transition hover:border-neutral-300">
      <div className="flex flex-col gap-4 md:flex-row md:items-center">
        <div className="flex min-w-0 flex-1 items-start gap-3.5">
          <div className="flex h-11 w-11 items-center justify-center rounded-xl bg-neutral-100 text-neutral-900 shrink-0">
            <CategoryIcon name={b.service_name} className="h-5 w-5" />
          </div>
          <div className="min-w-0 flex-1">
            <div className="flex flex-wrap items-center gap-2">
              <span className="font-display text-sm font-bold text-neutral-900">
                {tService(b.service_name)}
              </span>
              <span className="rounded-md border border-neutral-200 bg-neutral-50 px-2 py-0.5 font-mono text-[11px] font-semibold text-neutral-600">
                #{b.code}
              </span>
              {b.zone && (
                <span className="rounded-md bg-neutral-100 px-2 py-0.5 text-[10px] font-semibold text-neutral-600">
                  {tr(b.zone)}
                </span>
              )}
              {b.is_emergency && (
                <span className="rounded-full border border-amber-200 bg-amber-50 px-2 py-0.5 text-[10px] font-bold text-amber-700">
                  {tr("Urgent")} (+25%)
                </span>
              )}
            </div>

            <p className="mt-1 text-xs text-neutral-600">
              <strong className="text-neutral-800">{tr("Address:")}</strong> {b.address}
            </p>
            <p className="text-xs text-neutral-500 mt-0.5">
              {tr("Customer:")} <span className="font-medium text-neutral-800">{b.customer_name || `${tr("Customer")} #${b.customer_id}`}</span>
              {b.customer_phone && (
                <> · {tr("Phone:")} <span className="font-medium text-neutral-800">{b.customer_phone}</span></>
              )}
            </p>
          </div>
        </div>

        <div className="flex flex-col md:items-end gap-2 shrink-0">
          <div className="flex items-center gap-2">
            <span className="text-xs text-neutral-500">{tr("Your Payout (90%):")}</span>
            <span className="text-sm font-extrabold text-emerald-700">
              {fmtINR((b.estimated_cost || 0) * 0.9)}
            </span>
            <StatusBadge status={b.status} />
          </div>

          <div className="flex flex-wrap gap-2 pt-1">
            <button
              type="button"
              onClick={() => onSpeak(b, lang, tService, tr)}
              title={tr("Listen to job details")}
              className="btn-secondary-coop py-1.5 px-2.5 text-xs"
            >
              <Volume2 className="h-3.5 w-3.5 text-indigo-600" />
              <span>{tr("Listen")}</span>
            </button>
            {b.status === "PENDING" && (
              <>
                <button type="button" onClick={() => onAct(b, "accept")} className="btn-primary-coop py-1.5 px-3.5 text-xs">
                  {tr("Accept Job")}
                </button>
                <button type="button" onClick={() => onAct(b, "reject")} className="btn-secondary-coop py-1.5 px-3 text-xs">
                  {tr("Decline")}
                </button>
              </>
            )}
            {b.status === "ACCEPTED" && (
              <button type="button" onClick={() => onStartOtp(b)} className="btn-primary-coop py-1.5 px-3.5 text-xs">
                <KeyRound className="h-3.5 w-3.5" /> {tr("Verify OTP & Start →")}
              </button>
            )}
            {b.status === "IN_PROGRESS" && (
              <button type="button" onClick={() => onComplete(b)} className="btn-primary-coop py-1.5 px-3.5 text-xs">
                <KeyRound className="h-3.5 w-3.5" /> {tr("Check-Out OTP & Complete →")}
              </button>
            )}
            {b.status === "COMPLETED" && !b.worker_rated && (
              <button type="button" onClick={() => onRateCustomer(b)} className="btn-secondary-coop py-1.5 px-3 text-xs">
                <Star className="h-3.5 w-3.5 text-amber-500" /> {tr("Rate Customer")}
              </button>
            )}
          </div>
        </div>
      </div>

      <JobTimeline status={b.status} />
    </div>
  );
}

export default function WorkerDashboard() {
  const { t, tr, tService } = useLang();
  const { toast } = useToast();
  const [tab, setTab] = useState("overview");
  const [profile, setProfile] = useState(null);
  const [jobs, setJobs] = useState(null);
  const [services, setServices] = useState(FALLBACK_SERVICES);
  const [earnings, setEarnings] = useState(null);
  const [welfare, setWelfare] = useState(null);
  const [eshramInput, setEshramInput] = useState("");
  const [grievances, setGrievances] = useState([]);
  const [gForm, setGForm] = useState({ booking_id: "", category: "payout", description: "" });
  const [saving, setSaving] = useState(false);

  const [checkinJob, setCheckinJob] = useState(null);
  const [checkinOtp, setCheckinOtp] = useState("");
  const [complete, setComplete] = useState(null);
  const [checkoutOtp, setCheckoutOtp] = useState("");
  const [finalCost, setFinalCost] = useState("");
  const [rateJob, setRateJob] = useState(null);
  const [custStars, setCustStars] = useState(5);
  const [custComment, setCustComment] = useState("");
  const [showQrPass, setShowQrPass] = useState(false);
  const { setSceneData } = useSceneData();

  const load = () => {
    api.get("/workers/me").then((r) => setProfile(r.data)).catch(() => {});
    api.get("/bookings/mine").then((r) => setJobs(r.data)).catch(() => setJobs([]));
    api.get("/services").then((r) => setServices(Array.isArray(r.data) && r.data.length > 0 ? r.data : FALLBACK_SERVICES)).catch(() => {});
    api.get("/payments/worker/earnings").then((r) => setEarnings(r.data)).catch(() => {});
    api.get("/welfare/me").then((r) => {
      setWelfare(r.data);
      setEshramInput(r.data.eshram_id || "");
    }).catch(() => {});
    api.get("/grievances").then((r) => setGrievances(Array.isArray(r.data) ? r.data : [])).catch(() => {});
  };

  useEffect(load, []);

  useEffect(() => {
    setSceneData({ jobs: jobs || [], services, profile, earnings });
  }, [jobs, services, profile, earnings, setSceneData]);

  const act = async (b, action, body) => {
    try {
      const { data } = await api.post(`/bookings/${b.id}/${action}`, body || {});
      if (action === "reject" && data?.reassigned_to_worker_id) {
        toast(tr("Job declined and auto-reassigned to next eligible artisan"));
      } else {
        toast(tr("Job updated"));
      }
      load();
      return true;
    } catch (ex) {
      toast(extractApiError(ex, "Action failed"), "error");
      return false;
    }
  };

  const editableProfilePayload = (p) => ({
    skills: p.skills,
    experience_years: Number(p.experience_years) || 0,
    hourly_rate: Number(p.hourly_rate) || 300,
    bio: p.bio || "",
    address: p.address || "",
    zone: p.zone || "Central",
    availability: p.availability || "available",
  });

  const saveProfile = async () => {
    setSaving(true);
    try {
      await api.put("/workers/me", editableProfilePayload(profile));
      toast(tr("Profile saved successfully!"));
      load();
    } catch (ex) {
      toast(extractApiError(ex, "Save failed"), "error");
    } finally {
      setSaving(false);
    }
  };

  const saveEshram = async (e) => {
    e.preventDefault();
    try {
      await api.put("/welfare/me", { eshram_id: eshramInput });
      toast(tr("e-Shram ID updated"));
      load();
    } catch (ex) {
      toast(extractApiError(ex, "Update failed"), "error");
    }
  };

  const submitGrievance = async (e) => {
    e.preventDefault();
    try {
      await api.post("/grievances", {
        booking_id: gForm.booking_id ? Number(gForm.booking_id) : null,
        category: gForm.category,
        description: gForm.description,
      });
      setGForm({ booking_id: "", category: "payout", description: "" });
      toast(tr("Grievance submitted to Cooperative Society"));
      load();
    } catch (ex) {
      toast(extractApiError(ex, "Could not submit grievance"), "error");
    }
  };

  const submitCustomerRating = async () => {
    if (!rateJob) return;
    try {
      await api.post("/ratings", { booking_id: rateJob.id, stars: custStars, comment: custComment });
      setRateJob(null);
      toast(tr("Thank you for rating the customer!"));
      load();
    } catch (ex) {
      toast(extractApiError(ex, "Could not submit rating"), "error");
    }
  };

  const upd = (k, v) => setProfile((p) => ({ ...p, [k]: v }));
  const toggleSkill = (name) =>
    setProfile((p) => ({
      ...p,
      skills: p.skills.includes(name)
        ? p.skills.filter((x) => x !== name)
        : [...p.skills, name],
    }));

  const list = jobs || [];
  const requests = list.filter((b) => b.status === "PENDING");
  const activeJobs = list.filter((b) => ["ACCEPTED", "IN_PROGRESS"].includes(b.status));

  const earningsChartData = useMemo(() => {
    if (!earnings?.items || earnings.items.length === 0) {
      return [
        { name: "Job 1", payout: 0 },
        { name: "Job 2", payout: 0 },
        { name: "Job 3", payout: 0 },
        { name: "Job 4", payout: 0 },
      ];
    }
    return earnings.items.slice(0, 6).map((item, idx) => ({
      name: `#${idx + 1}`,
      payout: item.payout,
      gross: item.amount,
      service: item.service,
    }));
  }, [earnings]);

  const handleSpeakJob = (job, lCode, tSvc, tFun) => {
    const msg = `${tSvc(job.service_name)}. ${tFun("Service Zone")}: ${tFun(job.zone || "Central")}. ${tFun("Address:")} ${job.address}. ${tFun("Customer:")} ${job.customer_name || tFun("Customer")}. ${tFun("Your Payout (90%):")} ₹${Math.round((job.estimated_cost || 0) * 0.9)}.`;
    if (!speakText(msg, lCode)) {
      toast(tr("Speech playback is not supported in this browser."), "error");
    }
  };

  const sharedJobHandlers = {
    onAct: act,
    onStartOtp: (x) => {
      setCheckinOtp("");
      setCheckinJob(x);
    },
    onComplete: (x) => {
      setCheckoutOtp("");
      setFinalCost(x.estimated_cost);
      setComplete(x);
    },
    onRateCustomer: (x) => {
      setCustStars(5);
      setCustComment("");
      setRateJob(x);
    },
    onSpeak: handleSpeakJob,
  };

  const nav = [
    { key: "overview", label: t("overview"), icon: <LayoutDashboard className="h-4 w-4" /> },
    { key: "jobs", label: t("myJobs"), icon: <ClipboardList className="h-4 w-4" /> },
    { key: "profile", label: t("profile"), icon: <UserCog className="h-4 w-4" /> },
    { key: "earnings", label: t("earnings"), icon: <Wallet className="h-4 w-4" /> },
    { key: "welfare", label: t("welfare"), icon: <HeartHandshake className="h-4 w-4" /> },
    { key: "grievances", label: tr("Grievances"), icon: <AlertTriangle className="h-4 w-4" /> },
  ];

  const titleOf = {
    overview: tr("Partner Dashboard"),
    jobs: tr("My Jobs"),
    profile: tr("My Profile & Skills"),
    earnings: tr("Earnings & Payouts"),
    welfare: tr("Welfare, Insurance & e-Shram"),
    grievances: tr("Grievance Redressal"),
  }[tab];

  return (
    <DashboardShell
      navItems={nav}
      active={tab}
      onNavigate={setTab}
      title={titleOf}
      headerExtra={profile && <StatusBadge status={profile.verification_status} />}
    >
      {profile?.verification_status === "pending" && (
        <div className="mb-6 rounded-2xl border border-amber-200 bg-amber-50 p-4 text-xs font-medium text-amber-800">
          {tr("Your partner account is currently awaiting verification by the Coordinator.")}
        </div>
      )}

      {tab === "overview" && (
        <div className="space-y-6">
          {profile && (
            <div className="rounded-2xl border border-neutral-200 bg-white p-6 shadow-xs">
              <div className="flex flex-col gap-5 sm:flex-row sm:items-center sm:justify-between">
                <div className="flex items-center gap-4">
                  <Avatar name={profile.name} className="h-14 w-14 text-lg" />
                  <div>
                    <div className="flex flex-wrap items-center gap-2">
                      <h2 className="font-display text-2xl font-extrabold text-neutral-900">
                        {profile.name}
                      </h2>
                      <StatusBadge status={profile.verification_status} />
                      {profile.skill_level && (
                        <span className="rounded-full border border-indigo-200 bg-indigo-50 px-2.5 py-0.5 text-[11px] font-bold text-indigo-800">
                          {tr(profile.skill_level)}
                        </span>
                      )}
                    </div>
                    <p className="mt-1 text-xs text-neutral-500">
                      ₹{profile.hourly_rate}/{tr("visit")} · {profile.experience_years} {tr("yrs exp")}
                      {profile.society_name ? ` · ${profile.society_name}` : ""}
                      {profile.zone ? ` · ${tr(profile.zone)}` : ""}
                    </p>
                    <p className="mt-0.5 text-xs text-neutral-400">
                      {(profile.skills || []).map(tService).join(", ")}
                    </p>
                    {profile.gate_pass_code && (
                      <button
                        type="button"
                        onClick={() => setShowQrPass(true)}
                        className="mt-2 inline-flex items-center gap-1.5 rounded-lg border border-emerald-200 bg-emerald-50 px-3 py-1 text-xs font-bold text-emerald-800 hover:bg-emerald-100 transition"
                      >
                        <QrCode className="h-3.5 w-3.5" />
                        <span>{tr("QR Gate Pass")}</span>
                      </button>
                    )}
                  </div>
                </div>

                <div className="flex flex-col sm:items-end gap-1.5">
                  <span className="text-xs font-semibold text-neutral-500">
                    {tr("Availability Status")}
                  </span>
                  <div className="inline-flex rounded-lg bg-neutral-100 p-1 border border-neutral-200">
                    {["available", "busy", "offline"].map((a) => (
                      <button
                        key={a}
                        type="button"
                        onClick={() => {
                          const prev = profile.availability;
                          upd("availability", a);
                          api.put("/workers/me", { availability: a })
                            .then(() => toast(tr("Status updated")))
                            .catch((ex) => {
                              upd("availability", prev);
                              toast(extractApiError(ex, "Update failed"), "error");
                            });
                        }}
                        className={cn(
                          "rounded-md px-3 py-1.5 text-xs font-semibold capitalize transition",
                          profile.availability === a
                            ? "bg-neutral-900 text-white"
                            : "text-neutral-600 hover:text-neutral-900"
                        )}
                      >
                        {tr(a)}
                      </button>
                    ))}
                  </div>
                </div>
              </div>
            </div>
          )}

          <div className="grid grid-cols-2 gap-4 lg:grid-cols-4">
            <StatCard icon={Star} label={tr("Average Rating")} value={profile ? Number(profile.avg_rating).toFixed(1) : "—"} tone="amber" subtitle={tr("Customer reviews")} />
            <StatCard icon={CheckCircle2} label={tr("Jobs Completed")} value={profile?.jobs_done ?? "—"} tone="emerald" subtitle={tr("Total finished")} />
            <StatCard icon={IndianRupee} label={tr("Net Earnings (90%)")} value={earnings ? fmtINR(earnings.total_earned) : "—"} tone="teal" subtitle={tr("Direct worker share")} />
            <StatCard icon={Briefcase} label={tr("Pending Requests")} value={requests.length} tone="gold" subtitle={tr("Needs action")} />
          </div>

          <div>
            <div className="flex items-center justify-between mb-4">
              <div className="text-sm font-bold text-neutral-900 flex items-center gap-2">
                <ClipboardList className="h-4 w-4 text-neutral-700" />
                <span>{tr("Incoming & Active Jobs")}</span>
              </div>
              <span className="text-xs text-neutral-500">
                {requests.length} {tr("pending")} · {activeJobs.length} {tr("in progress")}
              </span>
            </div>

            {jobs === null ? (
              <div className="h-28 rounded-2xl border border-neutral-200 bg-neutral-100 animate-pulse" />
            ) : requests.length === 0 && activeJobs.length === 0 ? (
              <div className="rounded-2xl border border-dashed border-neutral-300 bg-white p-10 text-center">
                <Briefcase className="h-8 w-8 text-neutral-400 mx-auto mb-2" />
                <p className="text-sm font-bold text-neutral-800">{tr("No active job requests")}</p>
                <p className="text-xs text-neutral-500 mt-1">{tr('Keep your status set to "Available" to receive new bookings.')}</p>
              </div>
            ) : (
              <div className="space-y-4">
                {[...requests, ...activeJobs].map((b) => (
                  <JobRow key={b.id} b={b} {...sharedJobHandlers} />
                ))}
              </div>
            )}
          </div>
        </div>
      )}

      {tab === "jobs" && (
        <div className="space-y-4">
          {list.length === 0 ? (
            <div className="rounded-2xl border border-dashed border-neutral-300 bg-white p-10 text-center">
              <ClipboardList className="h-8 w-8 text-neutral-400 mx-auto mb-2" />
              <p className="text-sm font-bold text-neutral-800">{tr("No jobs yet")}</p>
            </div>
          ) : (
            list.map((b) => <JobRow key={b.id} b={b} {...sharedJobHandlers} />)
          )}
        </div>
      )}

      {tab === "profile" && profile && (
        <div className="rounded-2xl border border-neutral-200 bg-white p-6 shadow-xs max-w-2xl">
          <h3 className="font-display text-lg font-bold text-neutral-900 mb-1 flex items-center gap-2">
            <UserCog className="h-5 w-5 text-neutral-700" />
            {tr("Profile & Service Skills")}
          </h3>
          <p className="text-xs text-neutral-500 mb-6">
            {tr("Update your base visit fee, service locality, bio, and active skills.")}
          </p>

          <div className="space-y-4">
            <div className="grid grid-cols-1 sm:grid-cols-3 gap-4">
              <div className="space-y-1.5">
                <label className="text-xs font-semibold text-neutral-700">{t("availability")}</label>
                <select
                  value={profile.availability}
                  onChange={(e) => upd("availability", e.target.value)}
                  className="w-full rounded-lg border border-neutral-300 bg-white px-3.5 py-2 text-sm text-neutral-900"
                >
                  <option value="available">{t("available")}</option>
                  <option value="busy">{tr("busy")}</option>
                  <option value="offline">{tr("offline")}</option>
                </select>
              </div>
              <div className="space-y-1.5">
                <label className="text-xs font-semibold text-neutral-700">{tr("Service Zone")}</label>
                <select
                  value={profile.zone || "Central"}
                  onChange={(e) => upd("zone", e.target.value)}
                  className="w-full rounded-lg border border-neutral-300 bg-white px-3.5 py-2 text-sm text-neutral-900"
                >
                  {["Central", "North", "South", "East", "West"].map((z) => (
                    <option key={z} value={z}>{tr(z)}</option>
                  ))}
                </select>
              </div>
              <div className="space-y-1.5">
                <label className="text-xs font-semibold text-neutral-700">{tr("Base Rate (₹/Visit)")}</label>
                <input
                  type="number"
                  value={profile.hourly_rate}
                  onChange={(e) => upd("hourly_rate", Number(e.target.value))}
                  className="w-full rounded-lg border border-neutral-300 bg-white px-3.5 py-2 text-sm text-neutral-900"
                />
              </div>
            </div>

            <div className="space-y-1.5">
              <label className="text-xs font-semibold text-neutral-700">{tr("Service Area / Base Address")}</label>
              <input
                value={profile.address || ""}
                maxLength={500}
                onChange={(e) => upd("address", e.target.value)}
                className="w-full rounded-lg border border-neutral-300 bg-white px-3.5 py-2 text-sm text-neutral-900"
              />
            </div>

            <div className="space-y-1.5">
              <label className="text-xs font-semibold text-neutral-700">{tr("Short Bio")}</label>
              <textarea
                rows={3}
                value={profile.bio || ""}
                maxLength={1000}
                onChange={(e) => upd("bio", e.target.value)}
                className="w-full rounded-lg border border-neutral-300 bg-white px-3.5 py-2 text-sm text-neutral-900"
              />
            </div>

            <div className="space-y-2 border-t border-neutral-100 pt-4">
              <label className="text-xs font-semibold text-neutral-700">{tr("Your Trade Skills")}</label>
              <div className="flex flex-wrap gap-1.5">
                {services.map((s) => {
                  const on = profile.skills?.includes(s.name);
                  return (
                    <button
                      type="button"
                      key={s.id}
                      onClick={() => toggleSkill(s.name)}
                      className={cn(
                        "rounded-full border px-3 py-1 text-xs font-semibold transition",
                        on
                          ? "border-neutral-900 bg-neutral-900 text-white"
                          : "border-neutral-200 bg-neutral-50 text-neutral-700 hover:border-neutral-300"
                      )}
                    >
                      {tService(s.name)}
                    </button>
                  );
                })}
              </div>
            </div>

            <button type="button" onClick={saveProfile} disabled={saving} className="btn-primary-coop w-full justify-center py-2.5 mt-2">
              {saving ? tr("Saving...") : tr("Save Profile Changes")}
            </button>
          </div>
        </div>
      )}

      {tab === "earnings" && earnings && (
        <div className="space-y-6">
          <div className="grid gap-4 sm:grid-cols-4">
            <StatCard icon={Wallet} label={tr("Net Earned (90%)")} value={fmtINR(earnings.total_earned)} tone="emerald" subtitle={tr("Your direct payout")} />
            <StatCard icon={IndianRupee} label={tr("Gross Job Value")} value={fmtINR(earnings.gross)} tone="teal" subtitle={tr("Total customer billings")} />
            <StatCard icon={HeartHandshake} label={tr("Welfare Reserve (5%)")} value={fmtINR(earnings.welfare_contribution || 0)} tone="gold" subtitle={tr("Social security fund")} />
            <StatCard icon={CheckCircle2} label={tr("Paid Jobs")} value={earnings.paid_jobs} tone="amber" subtitle={tr("Settled invoices")} />
          </div>

          <div className="rounded-2xl border border-neutral-200 bg-white p-6 shadow-xs">
            <div className="pb-3 border-b border-neutral-100 mb-4">
              <h3 className="text-sm font-bold text-neutral-900 flex items-center gap-2">
                <TrendingUp className="h-4 w-4 text-neutral-700" />
                <span>{tr("Recent Payouts (90% Share)")}</span>
              </h3>
            </div>
            <div className="h-56 w-full">
              <ResponsiveContainer width="100%" height="100%">
                <BarChart data={earningsChartData}>
                  <CartesianGrid strokeDasharray="3 3" stroke="#e5e5e5" />
                  <XAxis dataKey="name" stroke="#737373" fontSize={11} />
                  <YAxis stroke="#737373" fontSize={11} />
                  <Tooltip
                    contentStyle={{
                      backgroundColor: "#ffffff",
                      borderColor: "#e5e5e5",
                      borderRadius: "10px",
                      color: "#0f0f0f",
                      fontSize: "12px",
                    }}
                    formatter={(val) => [fmtINR(val), tr("Your Payout (90%):")]}
                  />
                  <Bar dataKey="payout" fill="#0f0f0f" radius={[6, 6, 0, 0]} />
                </BarChart>
              </ResponsiveContainer>
            </div>
          </div>
        </div>
      )}

      {tab === "welfare" && welfare && (
        <div className="space-y-6">
          <div className="grid gap-4 sm:grid-cols-3">
            <StatCard
              icon={ShieldCheck}
              label={tr("Insurance Coverage")}
              value={fmtINR(welfare.coverage_amount)}
              tone="emerald"
              subtitle={`${welfare.insurance_policy_no} (${tr(welfare.insurance_status)})`}
            />
            <StatCard
              icon={HeartHandshake}
              label={tr("Welfare Reserve Balance")}
              value={fmtINR(welfare.welfare_balance)}
              tone="gold"
              subtitle={tr("Code on Social Security 2020")}
            />
            <StatCard
              icon={CheckCircle2}
              label={tr("e-Shram UAN Reference")}
              value={welfare.eshram_id || tr("Pending")}
              tone="teal"
              subtitle={welfare.society_name || tr("Cooperative Artisan")}
            />
          </div>

          <div className="grid gap-6 lg:grid-cols-12">
            <form onSubmit={saveEshram} className="lg:col-span-5 rounded-2xl border border-neutral-200 bg-white p-6 shadow-xs space-y-4">
              <h3 className="text-sm font-bold text-neutral-900">{tr("Social Security & e-Shram Linkage")}</h3>
              <p className="text-xs text-neutral-500">
                {tr("Maintain portable welfare & group accident insurance records across cooperative societies.")}
              </p>
              <div className="space-y-1.5">
                <label className="text-xs font-semibold text-neutral-700">{tr("e-Shram UAN Number")}</label>
                <input
                  value={eshramInput}
                  onChange={(e) => setEshramInput(e.target.value)}
                  maxLength={30}
                  placeholder="e.g. ES-100001"
                  className="w-full rounded-lg border border-neutral-300 bg-white px-3.5 py-2 text-sm text-neutral-900"
                />
              </div>
              <p className="text-xs text-neutral-600">
                {tr("Policy Provider")}: <strong>{welfare.insurance_provider}</strong>
              </p>
              <button type="submit" className="btn-primary-coop w-full justify-center py-2.5 text-xs">
                {tr("Update e-Shram ID")}
              </button>
            </form>

            <div className="lg:col-span-7 rounded-2xl border border-neutral-200 bg-white p-6 shadow-xs">
              <h3 className="text-sm font-bold text-neutral-900 mb-3">{tr("3-Way Split Ledger Contributions")}</h3>
              {(welfare.recent_contributions || []).length === 0 ? (
                <p className="text-xs text-neutral-500 py-6 text-center">{tr("Welfare ledger entries appear after completed paid jobs.")}</p>
              ) : (
                <div className="overflow-x-auto text-xs">
                  <table className="w-full text-left">
                    <thead>
                      <tr className="border-b border-neutral-200 text-neutral-500">
                        <th className="py-2">{tr("Date")}</th>
                        <th>{tr("Gross")}</th>
                        <th>{tr("Wage (90%)")}</th>
                        <th>{tr("Co-op Fee (5%)")}</th>
                        <th className="text-right">{tr("Welfare (5%)")}</th>
                      </tr>
                    </thead>
                    <tbody className="divide-y divide-neutral-100">
                      {welfare.recent_contributions.map((c, idx) => (
                        <tr key={idx}>
                          <td className="py-2 text-neutral-600">{c.created_at.slice(0, 10)}</td>
                          <td className="font-semibold">{fmtINR(c.gross_amount)}</td>
                          <td className="text-emerald-700 font-semibold">{fmtINR(c.worker_wage)}</td>
                          <td>{fmtINR(c.coop_fee)}</td>
                          <td className="text-right font-semibold text-indigo-700">{fmtINR(c.welfare_contribution)}</td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              )}
            </div>
          </div>
        </div>
      )}

      {tab === "grievances" && (
        <div className="grid gap-6 lg:grid-cols-12 items-start">
          <form onSubmit={submitGrievance} className="lg:col-span-5 rounded-2xl border border-neutral-200 bg-white p-6 shadow-xs space-y-4">
            <h3 className="text-sm font-bold text-neutral-900">{tr("Raise Artisan Grievance")}</h3>
            <p className="text-xs text-neutral-500">
              {tr("Tickets go to the Cooperative Society first and can escalate to Federation Admin.")}
            </p>
            <div className="space-y-1.5">
              <label className="text-xs font-semibold text-neutral-700">{tr("Related Booking (Optional)")}</label>
              <select
                value={gForm.booking_id}
                onChange={(e) => setGForm((f) => ({ ...f, booking_id: e.target.value }))}
                className="w-full rounded-lg border border-neutral-300 bg-white px-3.5 py-2 text-sm"
              >
                <option value="">{tr("General / Account Issue")}</option>
                {list.map((b) => (
                  <option key={b.id} value={b.id}>#{b.code} · {tService(b.service_name)}</option>
                ))}
              </select>
            </div>
            <div className="space-y-1.5">
              <label className="text-xs font-semibold text-neutral-700">{tr("Issue Category")}</label>
              <select
                value={gForm.category}
                onChange={(e) => setGForm((f) => ({ ...f, category: e.target.value }))}
                className="w-full rounded-lg border border-neutral-300 bg-white px-3.5 py-2 text-sm"
              >
                <option value="payout">{tr("Payout / Fee Dispute")}</option>
                <option value="safety">{tr("Safety Concern")}</option>
                <option value="behaviour">{tr("Behaviour")}</option>
                <option value="other">{tr("Other")}</option>
              </select>
            </div>
            <div className="space-y-1.5">
              <label className="text-xs font-semibold text-neutral-700">{tr("Describe the Issue")}</label>
              <textarea
                rows={3}
                required
                minLength={5}
                value={gForm.description}
                onChange={(e) => setGForm((f) => ({ ...f, description: e.target.value }))}
                className="w-full rounded-lg border border-neutral-300 bg-white p-3 text-sm"
              />
            </div>
            <button type="submit" className="btn-primary-coop w-full justify-center py-2.5 text-sm">
              {tr("Submit Grievance")}
            </button>
          </form>

          <div className="lg:col-span-7 rounded-2xl border border-neutral-200 bg-white p-6 shadow-xs space-y-3">
            <h3 className="text-sm font-bold text-neutral-900">{tr("Your Grievance Tickets")}</h3>
            {grievances.length === 0 ? (
              <p className="text-xs text-neutral-500 py-8 text-center">{tr("No grievances filed.")}</p>
            ) : (
              grievances.map((g) => (
                <div key={g.id} className="rounded-xl border border-neutral-200 bg-neutral-50 p-3.5 text-xs space-y-1.5">
                  <div className="flex flex-wrap items-center justify-between gap-2">
                    <span className="font-mono font-bold text-neutral-900">{g.ticket_code}</span>
                    <div className="flex items-center gap-2">
                      <span className="rounded-full bg-white border border-neutral-200 px-2 py-0.5 text-[10px] font-semibold uppercase">{tr(g.level)}</span>
                      <span className="rounded-full bg-amber-50 border border-amber-200 px-2 py-0.5 text-[10px] font-bold text-amber-800">{tr(g.status)}</span>
                    </div>
                  </div>
                  <p className="text-neutral-700">{g.description}</p>
                  {g.resolution_note && <p className="text-emerald-700 font-medium">{tr("Resolution")}: {g.resolution_note}</p>}
                </div>
              ))
            )}
          </div>
        </div>
      )}

      {/* Modal: Check-In OTP */}
      {checkinJob && (
        <Modal
          title={tr("OTP Check-In Verification")}
          description={`${tService(checkinJob.service_name)} #${checkinJob.code}`}
          onClose={() => setCheckinJob(null)}
        >
          <div className="space-y-4">
            <p className="text-xs text-neutral-600">
              {tr("Ask the customer for the 4-digit Check-In OTP shown in their bookings screen.")}
            </p>
            <input
              type="text"
              inputMode="numeric"
              maxLength={6}
              placeholder="Enter 4-digit Check-In OTP"
              value={checkinOtp}
              onChange={(e) => setCheckinOtp(e.target.value)}
              className="w-full rounded-lg border border-neutral-300 bg-white px-3.5 py-2.5 text-center font-mono text-lg tracking-widest text-neutral-900"
            />
            <button
              type="button"
              className="btn-primary-coop w-full py-2.5 justify-center"
              onClick={async () => {
                const ok = await act(checkinJob, "start", { otp: checkinOtp.trim() });
                if (ok) setCheckinJob(null);
              }}
            >
              {tr("Verify OTP & Start Work →")}
            </button>
          </div>
        </Modal>
      )}

      {/* Modal: Complete + Check-Out OTP */}
      {complete && (
        <Modal
          title={tr("Complete Job & Generate Bill")}
          description={`${tService(complete.service_name)} #${complete.code}`}
          onClose={() => setComplete(null)}
        >
          <div className="space-y-4">
            <div className="space-y-1.5">
              <label className="text-xs font-semibold text-neutral-700">{tr("Final Service Amount (₹)")}</label>
              <input
                type="number"
                min={1}
                max={200000}
                value={finalCost}
                onChange={(e) => setFinalCost(e.target.value)}
                className="w-full rounded-lg border border-neutral-300 bg-white px-3.5 py-2.5 text-sm text-neutral-900"
              />
            </div>
            <div className="space-y-1.5">
              <label className="text-xs font-semibold text-neutral-700">{tr("Customer Check-Out OTP")}</label>
              <input
                type="text"
                inputMode="numeric"
                maxLength={6}
                placeholder="Enter 4-digit Check-Out OTP"
                value={checkoutOtp}
                onChange={(e) => setCheckoutOtp(e.target.value)}
                className="w-full rounded-lg border border-neutral-300 bg-white px-3.5 py-2.5 text-center font-mono text-lg tracking-widest text-neutral-900"
              />
            </div>
            <button
              type="button"
              className="btn-primary-coop w-full py-2.5 justify-center"
              onClick={async () => {
                const cost = finalCost === "" ? complete.estimated_cost : Number(finalCost);
                const ok = await act(complete, "complete", { final_cost: cost, otp: checkoutOtp.trim() });
                if (ok) setComplete(null);
              }}
            >
              {tr("Finish Job & Request Payment →")}
            </button>
          </div>
        </Modal>
      )}

      {/* Modal: Two-Way Customer Rating */}
      {rateJob && (
        <Modal
          title={tr("Rate Customer Experience")}
          description={`${rateJob.customer_name || tr("Customer")} · #${rateJob.code}`}
          onClose={() => setRateJob(null)}
        >
          <div className="space-y-4">
            <div className="flex justify-center py-2">
              <Stars value={custStars} onChange={setCustStars} className="h-8 w-8 text-amber-400" />
            </div>
            <textarea
              rows={3}
              maxLength={2000}
              value={custComment}
              onChange={(e) => setCustComment(e.target.value)}
              placeholder={tr("Share feedback on site readiness, cooperation, and safety...")}
              className="w-full rounded-lg border border-neutral-300 bg-white p-3 text-sm"
            />
            <button onClick={submitCustomerRating} className="btn-primary-coop w-full py-2.5 justify-center text-sm">
              {tr("Submit Customer Rating")}
            </button>
          </div>
        </Modal>
      )}

      {/* Modal: Verifiable QR Digital Co-op Gate Pass */}
      {showQrPass && profile?.gate_pass_code && (
        <Modal
          title={tr("Cooperative Artisan QR Gate Pass")}
          description={`${profile.name} · ${profile.gate_pass_code}`}
          onClose={() => setShowQrPass(false)}
        >
          <div className="space-y-4 text-center">
            <div className="mx-auto inline-flex flex-col items-center rounded-2xl border-2 border-emerald-500 bg-white p-5 shadow-xs">
              <QRCodeSVG
                value={`${window.location.origin}/verify-artisan/${profile.gate_pass_code}`}
                size={184}
                level="M"
              />
              <p className="mt-3 font-mono text-xs font-bold text-neutral-900">{profile.gate_pass_code}</p>
              <p className="text-[11px] font-semibold text-emerald-700 mt-0.5">
                {profile.verification_status === "verified"
                  ? `${tr(profile.skill_level || "Certified")} · ${profile.society_name || "SevaCoop"}`
                  : tr("Pending Verification")}
              </p>
            </div>
            <p className="text-xs text-neutral-500">
              {tr("Customers and security guards can scan this QR code to verify identity & guild membership without viewing personal phone/ID details.")}
            </p>
            <div className="flex gap-2">
              <a
                href={`/verify-artisan/${profile.gate_pass_code}`}
                target="_blank"
                rel="noreferrer"
                className="btn-secondary-coop flex-1 justify-center py-2 text-xs"
              >
                {tr("Preview Gate Pass")}
              </a>
              <button
                type="button"
                onClick={() => window.print()}
                className="btn-primary-coop flex-1 justify-center py-2 text-xs"
              >
                <Printer className="h-3.5 w-3.5" />
                <span>{tr("Print Pass")}</span>
              </button>
            </div>
          </div>
        </Modal>
      )}
    </DashboardShell>
  );
}
