"""Geo-location, F-Aware fairness scoring, Hungarian batch allocation & baseline evaluation."""
from collections import defaultdict
import datetime as dt
import math
from sqlalchemy import func
import models

WEIGHTS = {"skill": 0.30, "proximity": 0.25, "rating": 0.20, "availability": 0.15, "fairness": 0.10}
_UNMATCHABLE = 1e6


def haversine_km(lat1, lng1, lat2, lng2):
    if None in (lat1, lng1, lat2, lng2):
        return None
    r_earth = 6371.0
    p1, p2 = math.radians(lat1), math.radians(lat2)
    dphi = math.radians(lat2 - lat1)
    dl = math.radians(lng2 - lng1)
    a = math.sin(dphi / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(dl / 2) ** 2
    return 2 * r_earth * math.asin(math.sqrt(a))


def _jobs_7d_by_worker(db) -> dict[int, int]:
    """Return 7-day non-cancelled booking count per worker_id."""
    since = dt.datetime.utcnow() - dt.timedelta(days=7)
    rows = (
        db.query(models.Booking.worker_id, func.count(models.Booking.id))
        .filter(
            models.Booking.worker_id.isnot(None),
            models.Booking.created_at >= since,
            models.Booking.status != "CANCELLED",
        )
        .group_by(models.Booking.worker_id)
        .all()
    )
    return {wid: int(cnt) for wid, cnt in rows if wid is not None}


def compute_fairness_term(jobs_7d: int, group_avg_7d: float) -> float:
    """F-Aware fairness: 1 - (worker's 7-day jobs / group average), capped at 1."""
    if group_avg_7d <= 0:
        return 1.0
    return round(max(0.0, min(1.0, 1.0 - (jobs_7d / group_avg_7d))), 4)


def score_worker(
    worker: models.WorkerProfile,
    lat=None,
    lng=None,
    skill_known: bool = True,
    jobs_7d: int = 0,
    group_avg_7d: float = 0.0,
):
    skill = 1.0 if skill_known else 0.0
    dist = haversine_km(lat, lng, worker.lat, worker.lng)
    proximity = 0.5 if dist is None else max(0.0, 1.0 - dist / 25.0)
    rating = (worker.avg_rating / 5.0) if worker.rating_count else 0.6
    availability = {"available": 1.0, "busy": 0.4}.get(worker.availability, 0.0)
    fairness = compute_fairness_term(jobs_7d, group_avg_7d)
    score = (
        WEIGHTS["skill"] * skill
        + WEIGHTS["proximity"] * proximity
        + WEIGHTS["rating"] * rating
        + WEIGHTS["availability"] * availability
        + WEIGHTS["fairness"] * fairness
    )
    return round(score, 4), (round(dist, 2) if dist is not None else None)


def rank_workers(db, service_name: str, lat=None, lng=None, limit: int = 10, exclude_worker_ids=None):
    excluded = {int(x) for x in (exclude_worker_ids or ()) if x is not None}
    profs = db.query(models.WorkerProfile).filter_by(verification_status="verified").all()
    eligible = [
        p
        for p in profs
        if p.user_id not in excluded
        and service_name.lower() in [s.lower() for s in p.skills_list]
    ]
    if not eligible:
        return []

    jobs_map = _jobs_7d_by_worker(db)
    total_7d = sum(jobs_map.get(p.user_id, 0) for p in eligible)
    group_avg = total_7d / len(eligible)

    ranked = []
    for p in eligible:
        score, dist = score_worker(
            p,
            lat=lat,
            lng=lng,
            skill_known=True,
            jobs_7d=jobs_map.get(p.user_id, 0),
            group_avg_7d=group_avg,
        )
        ranked.append((p, score, dist))
    ranked.sort(key=lambda item: -item[1])
    return ranked[:limit]


def best_worker(db, service_name: str, lat=None, lng=None, exclude_worker_ids=None):
    ranked = rank_workers(db, service_name, lat, lng, limit=1, exclude_worker_ids=exclude_worker_ids)
    return ranked[0][0] if ranked else None


def hungarian_assign(cost_matrix: list[list[float]]) -> list[tuple[int, int, float]]:
    """Exact polynomial-time Hungarian algorithm for minimum-cost 1-to-1 assignment."""
    rows = len(cost_matrix)
    cols = len(cost_matrix[0]) if rows else 0
    if rows == 0 or cols == 0:
        return []

    n = max(rows, cols)
    a = [[_UNMATCHABLE] * (n + 1) for _ in range(n + 1)]
    for i in range(rows):
        for j in range(cols):
            a[i + 1][j + 1] = float(cost_matrix[i][j])

    u = [0.0] * (n + 1)
    v = [0.0] * (n + 1)
    p = [0] * (n + 1)
    way = [0] * (n + 1)

    for i in range(1, n + 1):
        p[0] = i
        j0 = 0
        minv = [float("inf")] * (n + 1)
        used = [False] * (n + 1)
        while True:
            used[j0] = True
            i0 = p[j0]
            delta = float("inf")
            j1 = 0
            for j in range(1, n + 1):
                if not used[j]:
                    cur = a[i0][j] - u[i0] - v[j]
                    if cur < minv[j]:
                        minv[j] = cur
                        way[j] = j0
                    if minv[j] < delta:
                        delta = minv[j]
                        j1 = j
            for j in range(n + 1):
                if used[j]:
                    u[p[j]] += delta
                    v[j] -= delta
                else:
                    minv[j] -= delta
            j0 = j1
            if p[j0] == 0:
                break
        while True:
            j1 = way[j0]
            p[j0] = p[j1]
            j0 = j1
            if j0 == 0:
                break

    matches = []
    for j in range(1, n + 1):
        i = p[j]
        if 1 <= i <= rows and 1 <= j <= cols and a[i][j] < _UNMATCHABLE * 0.5:
            matches.append((i - 1, j - 1, a[i][j]))
    matches.sort(key=lambda item: item[0])
    return matches


def batch_allocate_pending(db, *, unassigned_only: bool = True) -> dict:
    """Simultaneously match pending bookings to distinct available verified workers via Hungarian method."""
    q = db.query(models.Booking).filter(models.Booking.status == "PENDING")
    if unassigned_only:
        q = q.filter(models.Booking.worker_id.is_(None))
    pending = q.order_by(models.Booking.is_emergency.desc(), models.Booking.created_at.asc()).limit(40).all()

    workers = (
        db.query(models.WorkerProfile)
        .filter(models.WorkerProfile.verification_status == "verified")
        .filter(models.WorkerProfile.availability == "available")
        .all()
    )
    if not pending or not workers:
        return {"pending_count": len(pending), "assigned_count": 0, "assignments": []}

    jobs_map = _jobs_7d_by_worker(db)
    group_avg = (sum(jobs_map.get(w.user_id, 0) for w in workers) / len(workers)) if workers else 0.0

    cost_matrix = []
    score_lookup: dict[tuple[int, int], tuple[float, float | None]] = {}
    for bi, b in enumerate(pending):
        svc_name = (b.service.name if b.service else "").lower()
        excluded = {int(x) for x in (b.rejected_worker_ids or "").split(",") if x.strip().isdigit()}
        row = []
        for wi, w in enumerate(workers):
            has_skill = svc_name in [s.lower() for s in w.skills_list]
            if not has_skill or w.user_id in excluded:
                row.append(_UNMATCHABLE)
                continue
            sc, dist = score_worker(
                w,
                lat=b.lat,
                lng=b.lng,
                skill_known=True,
                jobs_7d=jobs_map.get(w.user_id, 0),
                group_avg_7d=group_avg,
            )
            score_lookup[(bi, wi)] = (sc, dist)
            row.append(round(10.0 - sc, 6))
        cost_matrix.append(row)

    pairs = hungarian_assign(cost_matrix)
    assignments = []
    for bi, wi, _cost in pairs:
        b = pending[bi]
        w = workers[wi]
        sc, dist = score_lookup[(bi, wi)]
        b.worker_id = w.user_id
        assignments.append({
            "booking_id": b.id,
            "booking_code": b.code,
            "service": b.service.name if b.service else "Service",
            "worker_user_id": w.user_id,
            "worker_name": w.user.full_name,
            "score": sc,
            "distance_km": dist,
        })

    return {
        "pending_count": len(pending),
        "assigned_count": len(assignments),
        "assignments": assignments,
    }


def _jains_fairness_index(counts: list[float]) -> float:
    if not counts:
        return 1.0
    total = sum(counts)
    if total == 0:
        return 1.0
    sq_sum = sum(c * c for c in counts)
    return round((total * total) / (len(counts) * sq_sum), 4)


def evaluate_fairness_vs_nearest(db) -> dict:
    """Compare F-Aware Fair Scoring + Hungarian against Nearest-Worker Baseline across verified artisans."""
    workers = db.query(models.WorkerProfile).filter_by(verification_status="verified").all()
    if not workers:
        return {"sample_tasks": 0, "baseline": {}, "fair_aware": {}, "fairness_gain_pct": 0.0}

    jobs_map = _jobs_7d_by_worker(db)
    recent_bookings = (
        db.query(models.Booking)
        .filter(models.Booking.lat.isnot(None), models.Booking.lng.isnot(None))
        .order_by(models.Booking.created_at.desc())
        .limit(20)
        .all()
    )

    # Synthetic benchmark tasks anchored across zone coordinates if DB history is sparse
    tasks = [
        (b.service.name if b.service else "Electrician", b.lat, b.lng)
        for b in recent_bookings
    ]
    if len(tasks) < 12:
        svcs = [s.name for s in db.query(models.Service).limit(8).all()] or ["Electrician", "Plumber"]
        idx = 0
        for w in workers[:12]:
            svc_name = (w.skills_list[0] if w.skills_list else svcs[idx % len(svcs)])
            lat = (w.lat or 28.6139) + ((idx % 3) - 1) * 0.012
            lng = (w.lng or 77.2090) + (((idx + 1) % 3) - 1) * 0.012
            tasks.append((svc_name, lat, lng))
            idx += 1

    sim_baseline = {w.user_id: jobs_map.get(w.user_id, 0) for w in workers}
    sim_fair = {w.user_id: jobs_map.get(w.user_id, 0) for w in workers}
    base_dists, fair_dists = [], []
    base_alloc, fair_alloc = 0, 0

    for svc_name, tlat, tlng in tasks:
        eligible = [w for w in workers if svc_name.lower() in [s.lower() for s in w.skills_list]]
        if not eligible:
            continue

        # 1. Nearest-worker baseline (distance-only greedy)
        eligible_by_dist = sorted(
            eligible,
            key=lambda w: haversine_km(tlat, tlng, w.lat, w.lng) or 9999.0,
        )
        chosen_base = eligible_by_dist[0]
        sim_baseline[chosen_base.user_id] += 1
        d_base = haversine_km(tlat, tlng, chosen_base.lat, chosen_base.lng)
        if d_base is not None:
            base_dists.append(d_base)
        base_alloc += 1

        # 2. F-Aware Fair Score
        avg_sim = sum(sim_fair[w.user_id] for w in eligible) / len(eligible)
        chosen_fair = max(
            eligible,
            key=lambda w: score_worker(
                w, lat=tlat, lng=tlng, skill_known=True,
                jobs_7d=sim_fair[w.user_id], group_avg_7d=avg_sim,
            )[0],
        )
        sim_fair[chosen_fair.user_id] += 1
        d_fair = haversine_km(tlat, tlng, chosen_fair.lat, chosen_fair.lng)
        if d_fair is not None:
            fair_dists.append(d_fair)
        fair_alloc += 1

    base_jfi = _jains_fairness_index(list(sim_baseline.values()))
    fair_jfi = _jains_fairness_index(list(sim_fair.values()))
    gain_pct = round(((fair_jfi - base_jfi) / max(base_jfi, 0.01)) * 100.0, 2)

    return {
        "sample_tasks": len(tasks),
        "workers_evaluated": len(workers),
        "baseline": {
            "name": "Nearest-Worker Baseline",
            "allocated": base_alloc,
            "jains_fairness_index": base_jfi,
            "avg_distance_km": round(sum(base_dists) / len(base_dists), 2) if base_dists else 0.0,
            "workers_with_zero_jobs": sum(1 for v in sim_baseline.values() if v == 0),
        },
        "fair_aware": {
            "name": "F-Aware Fair Score + Hungarian",
            "allocated": fair_alloc,
            "jains_fairness_index": fair_jfi,
            "avg_distance_km": round(sum(fair_dists) / len(fair_dists), 2) if fair_dists else 0.0,
            "workers_with_zero_jobs": sum(1 for v in sim_fair.values() if v == 0),
        },
        "fairness_gain_pct": gain_pct,
    }
