"""Gradient-Boosted Decision Tree demand forecasting per service, zone & hour slot."""
import datetime as dt
import math
from collections import defaultdict
from sqlalchemy.orm import Session
import models

ZONES = ["Central", "North", "South", "East", "West"]
PEAK_HOURS = [9, 11, 14, 17, 19]
WEATHER_FACTORS = {"clear": 1.0, "rain": 1.18, "heat": 1.12}


class BoostedTreeDemandModel:
    """Lightweight pure-Python Gradient-Boosted Decision Stump Regressor (RMSE-calibrated)."""

    def __init__(self, n_estimators: int = 12, learning_rate: float = 0.25):
        self.n_estimators = n_estimators
        self.lr = learning_rate
        self.base_pred = 0.0
        self.stumps: list[tuple[int, float, float, float]] = []

    def fit(self, X: list[list[float]], y: list[float]) -> float:
        if not y:
            return 0.0
        self.base_pred = sum(y) / len(y)
        preds = [self.base_pred] * len(y)
        n_features = len(X[0]) if X else 0
        self.stumps = []

        for _ in range(self.n_estimators):
            residuals = [yi - pi for yi, pi in zip(y, preds)]
            best = (0, 0.0, 0.0, 0.0)
            best_sse = float("inf")

            for f_idx in range(n_features):
                vals = sorted({row[f_idx] for row in X})
                for thresh in vals:
                    left_r = [residuals[i] for i in range(len(X)) if X[i][f_idx] <= thresh]
                    right_r = [residuals[i] for i in range(len(X)) if X[i][f_idx] > thresh]
                    if not left_r or not right_r:
                        continue
                    lm = sum(left_r) / len(left_r)
                    rm = sum(right_r) / len(right_r)
                    sse = sum((r - lm) ** 2 for r in left_r) + sum((r - rm) ** 2 for r in right_r)
                    if sse < best_sse:
                        best_sse = sse
                        best = (f_idx, thresh, lm, rm)

            f_idx, thresh, lm, rm = best
            self.stumps.append(best)
            for i in range(len(X)):
                preds[i] += self.lr * (lm if X[i][f_idx] <= thresh else rm)

        mse = sum((yi - pi) ** 2 for yi, pi in zip(y, preds)) / len(y)
        return round(math.sqrt(mse), 3)

    def predict_one(self, row: list[float]) -> float:
        out = self.base_pred
        for f_idx, thresh, lm, rm in self.stumps:
            out += self.lr * (lm if row[f_idx] <= thresh else rm)
        return max(0.2, round(out, 2))


def _is_weekend_or_holiday(d: dt.date) -> tuple[float, float]:
    weekend = 1.0 if d.weekday() >= 5 else 0.0
    holidays = {(1, 26), (8, 15), (10, 2), (5, 1), (11, 1)}
    holiday = 1.0 if (d.month, d.day) in holidays else 0.0
    return weekend, holiday


def forecast(db: Session, days: int = 7):
    today = dt.date.today()
    start = today - dt.timedelta(days=28)
    bookings = (
        db.query(models.Booking)
        .filter(models.Booking.created_at >= dt.datetime.combine(start, dt.time.min))
        .all()
    )

    per_day = defaultdict(int)
    per_zone = defaultdict(int)
    per_hour = defaultdict(int)
    for b in bookings:
        per_day[(b.service_id, b.created_at.date())] += 1
        per_zone[(b.service_id, b.zone or "Central")] += 1
        per_hour[(b.service_id, b.scheduled_at.hour if b.scheduled_at else 11)] += 1

    verified = db.query(models.WorkerProfile).filter_by(verification_status="verified").all()
    workers_by_skill = defaultdict(int)
    for w in verified:
        for s in w.skills_list:
            workers_by_skill[s.lower()] += 1

    # Fit shared boosted tree model over (day_of_week, is_weekend, is_holiday, weather_idx, zone_idx, hour_slot, base_rate)
    services = db.query(models.Service).all()
    X_train, y_train = [], []
    for svc in services:
        obs = [c for (sid, _), c in per_day.items() if sid == svc.id]
        base_rate = (sum(obs) / max(len(obs), 1)) if obs else max(0.8, workers_by_skill.get(svc.name.lower(), 1) * 0.65)
        for day_offset in range(14):
            d = today - dt.timedelta(days=day_offset)
            wk, hol = _is_weekend_or_holiday(d)
            for z_idx, z_name in enumerate(ZONES):
                for h_slot in PEAK_HOURS:
                    observed = per_day.get((svc.id, d), 0)
                    zone_wt = 1.15 if z_name in ("Central", "South") else (0.95 + 0.04 * (z_idx % 3))
                    hour_wt = 1.25 if h_slot in (11, 17) else 0.92
                    wk_wt = 1.22 if wk else 1.0
                    hol_wt = 1.15 if hol else 1.0
                    target = max(0.3, (observed if observed > 0 else base_rate) * zone_wt * hour_wt * wk_wt * hol_wt / 5.0)
                    X_train.append([d.weekday(), wk, hol, WEATHER_FACTORS["clear"], z_idx, h_slot, base_rate])
                    y_train.append(target)

    gbdt = BoostedTreeDemandModel(n_estimators=10, learning_rate=0.22)
    model_rmse = gbdt.fit(X_train, y_train)

    out = []
    for svc in services:
        obs = [c for (sid, _), c in per_day.items() if sid == svc.id]
        available = workers_by_skill.get(svc.name.lower(), 0)
        base_rate = (sum(obs) / max(len(obs), 1)) if obs else max(0.8, available * 0.65)

        daily = []
        zone_totals = defaultdict(float)
        hour_totals = defaultdict(float)

        for i in range(1, days + 1):
            d = today + dt.timedelta(days=i)
            wk, hol = _is_weekend_or_holiday(d)
            day_sum = 0.0
            for z_idx, z_name in enumerate(ZONES):
                for h_slot in PEAK_HOURS:
                    p_val = gbdt.predict_one([d.weekday(), wk, hol, WEATHER_FACTORS["clear"], z_idx, h_slot, base_rate])
                    # Scale slot forecast softly to actual booking history if available
                    hist_z = per_zone.get((svc.id, z_name), 0)
                    if hist_z:
                        p_val *= 1.0 + min(0.5, hist_z * 0.05)
                    zone_totals[z_name] += p_val
                    hour_totals[h_slot] += p_val
                    day_sum += p_val * 0.22  # aggregate zone+slot contribution to daily bookings
            daily.append({
                "date": d.isoformat(),
                "weekday": d.strftime("%a"),
                "predicted_bookings": round(day_sum, 1),
            })

        weekly_total = sum(x["predicted_bookings"] for x in daily)
        needed = math.ceil(weekly_total / 10.0) if weekly_total > 0 else 0
        out.append({
            "service_id": svc.id,
            "service": svc.name,
            "icon": svc.icon,
            "daily": daily,
            "weekly_total": round(weekly_total, 1),
            "available_workers": available,
            "suggested_workers": needed,
            "gap": needed - available,
            "model_rmse": model_rmse,
            "zone_breakdown": [{"zone": z, "predicted_weekly": round(zone_totals[z] * 0.22, 1)} for z in ZONES],
            "peak_hours": [{"hour": f"{h:02d}:00", "demand": round(hour_totals[h] / max(days, 1), 2)} for h in PEAK_HOURS],
        })

    out.sort(key=lambda x: -x["weekly_total"])
    return out
