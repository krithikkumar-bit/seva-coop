import { useEffect, useState } from "react";
import { Link, useParams } from "react-router-dom";
import { AlertTriangle, Award, BadgeCheck, Building2, CheckCircle2, MapPin, ShieldCheck, Star } from "lucide-react";
import api from "../api";
import { useLang } from "../i18n";
import PublicLayout from "../components/PublicLayout";
import { Avatar } from "../components/ui";

export default function VerifyArtisan() {
  const { gateCode } = useParams();
  const { tr, tService } = useLang();
  const [data, setData] = useState(null);
  const [error, setError] = useState("");
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    setLoading(true);
    setError("");
    api
      .get(`/workers/verify/${encodeURIComponent(gateCode || "")}`)
      .then((r) => setData(r.data))
      .catch(() => setError(tr("Gate pass is invalid, revoked, or belongs to an unverified artisan.")))
      .finally(() => setLoading(false));
  }, [gateCode, tr]);

  return (
    <PublicLayout>
      <div className="mx-auto max-w-lg px-4 py-12">
        {loading ? (
          <div className="h-72 rounded-2xl border border-neutral-200 bg-neutral-100 animate-pulse" />
        ) : error ? (
          <div className="rounded-2xl border border-rose-200 bg-white p-8 text-center shadow-card space-y-3">
            <div className="mx-auto flex h-14 w-14 items-center justify-center rounded-full bg-rose-50 text-rose-600">
              <AlertTriangle className="h-7 w-7" />
            </div>
            <h1 className="font-display text-xl font-bold text-neutral-900">
              {tr("Gate Pass Not Verified")}
            </h1>
            <p className="text-sm text-neutral-600">{error}</p>
            <Link to="/" className="btn-primary-coop inline-flex mt-2">
              {tr("Back to Home")}
            </Link>
          </div>
        ) : data ? (
          <div className="rounded-3xl border-2 border-emerald-500 bg-white overflow-hidden shadow-card">
            <div className="bg-emerald-600 px-6 py-4 text-white flex items-center justify-between">
              <div className="flex items-center gap-2">
                <ShieldCheck className="h-5 w-5" />
                <span className="font-display text-sm font-bold uppercase tracking-wider">
                  {tr("Verified Cooperative Artisan Pass")}
                </span>
              </div>
              <span className="rounded-full bg-white/20 px-2.5 py-0.5 font-mono text-[11px] font-bold">
                {data.gate_pass_code}
              </span>
            </div>

            <div className="p-6 space-y-5">
              <div className="flex items-center gap-4">
                <Avatar name={data.name} className="h-16 w-16 text-xl" />
                <div className="min-w-0 flex-1">
                  <div className="flex flex-wrap items-center gap-2">
                    <h1 className="font-display text-2xl font-extrabold text-neutral-900">
                      {data.name}
                    </h1>
                    <BadgeCheck className="h-5 w-5 text-emerald-600 shrink-0" />
                  </div>
                  <div className="mt-1 flex flex-wrap items-center gap-2 text-xs text-neutral-600">
                    <span className="inline-flex items-center gap-1 rounded-full bg-indigo-50 border border-indigo-200 px-2.5 py-0.5 font-bold text-indigo-800">
                      <Award className="h-3 w-3" /> {tr(data.skill_level || "Certified")}
                    </span>
                    <span className="inline-flex items-center gap-1 rounded-full bg-neutral-100 px-2.5 py-0.5 font-semibold text-neutral-700">
                      <MapPin className="h-3 w-3" /> {tr(data.zone || "Central")}
                    </span>
                  </div>
                </div>
              </div>

              <div className="grid grid-cols-2 gap-3 rounded-2xl border border-neutral-200 bg-neutral-50 p-4 text-xs">
                <div>
                  <p className="text-neutral-500">{tr("Cooperative Society")}</p>
                  <p className="mt-0.5 font-bold text-neutral-900 flex items-center gap-1">
                    <Building2 className="h-3.5 w-3.5 text-neutral-500 shrink-0" />
                    <span className="truncate">{data.society_name}</span>
                  </p>
                  <p className="font-mono text-[10px] text-neutral-500 mt-0.5">{data.society_registration_no}</p>
                </div>
                <div>
                  <p className="text-neutral-500">{tr("Standing & Rating")}</p>
                  <p className="mt-0.5 font-bold text-neutral-900 flex items-center gap-1">
                    <Star className="h-3.5 w-3.5 fill-amber-400 text-amber-400" />
                    <span>{data.avg_rating || "4.8"}</span>
                    <span className="font-normal text-neutral-500">· {data.jobs_done} {tr("Jobs")}</span>
                  </p>
                  <p className="text-[11px] font-semibold text-emerald-700 mt-0.5 capitalize">{tr(data.availability)}</p>
                </div>
              </div>

              <div>
                <p className="text-xs font-bold text-neutral-500 uppercase tracking-wider mb-2">
                  {tr("Authorized Service Skills")}
                </p>
                <div className="flex flex-wrap gap-1.5">
                  {(data.skills || []).map((sk) => (
                    <span
                      key={sk}
                      className="rounded-full border border-emerald-200 bg-emerald-50 px-3 py-1 text-xs font-semibold text-emerald-800"
                    >
                      {tService(sk)}
                    </span>
                  ))}
                </div>
              </div>

              <div className="rounded-xl border border-emerald-200 bg-emerald-50/70 p-3 flex items-center gap-2.5 text-xs text-emerald-900">
                <CheckCircle2 className="h-4 w-4 text-emerald-600 shrink-0" />
                <span>{tr("Zero-PII Gate Check: Personal phone numbers and government IDs are hidden.")}</span>
              </div>
            </div>
          </div>
        ) : null}
      </div>
    </PublicLayout>
  );
}
