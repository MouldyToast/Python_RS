"""Paired costs. Only independent session contrasts contribute to confidence bounds."""

from math import ceil, comb, isfinite
from statistics import median, quantiles


def describe(values):
    if not values:
        return None
    if not all(isfinite(x) for x in values):
        raise ValueError("Non-finite observation")
    q1, _, q3 = quantiles(values, method="inclusive") if len(values) > 1 else values * 3
    return dict(n=len(values), median=median(values), iqr=q3 - q1, low=min(values), high=max(values))


def ranks(values):
    ordered = sorted(values)
    if not ordered:
        return None
    if not all(isfinite(x) and x >= 0 for x in ordered):
        raise ValueError("Invalid duration")
    return dict(n=len(ordered), maximum=ordered[-1],
                **{f"p{q}": ordered[ceil(q * len(ordered) / 100) - 1] for q in (50, 95, 99)})


def window(frames, start, stop, refresh=None):
    """Use source callback timestamps in ms. Spacing belongs to the later draw."""
    rows = [r for r in frames if start <= r["t"] < stop]
    draws = [r for r in rows if r["state"] == "draw"]
    gaps = [r["spacing"] for r in draws[1:] if r.get("spacing") is not None]
    return dict(start=start, stop=stop, callbacks=len(rows), draws=len(draws),
                drawsPerSecond=1000 * len(draws) / (stop - start),
                spacing=ranks(gaps), missingSpacing=len(draws[1:]) - len(gaps),
                callbackWallMs=ranks([r["wall"] for r in draws if r.get("wall") is not None]),
                overRefresh=[sum(x > k * refresh for x in gaps) for k in (1, 2)] if refresh else None,
                **{state: sum(r["state"] == state for r in rows) for state in ("held", "masked", "paced", "other")})


def pairs(rows, *, rate=False):
    """Preserve block ID, reference, candidate, absolute delta and optional relative delta."""
    raw = []
    for block, a, b in rows:
        delta = b - a
        raw.append([block, a, b, delta, None if rate or a <= 0 else 100 * delta / a])
    return dict(raw=raw, reference=describe([r[1] for r in raw]), candidate=describe([r[2] for r in raw]),
                change=describe([r[3] for r in raw]), percent=describe([r[4] for r in raw if r[4] is not None]))


def median_interval(values, family=1):
    """Exact conservative two-sided 95% sign interval, with Bonferroni across endpoints."""
    n = len(values)
    ordered = sorted(values)
    tail = 0
    for k in range(n // 2 + 1):
        tail += comb(n, k)
        if 40 * family * tail > 2 ** n:
            return [ordered[k - 1], ordered[-k]] if k else None


def decision(contrasts, *, planned, margins, benefit, correct, calibrated, user_visible):
    """Each row is one independent session's paired median. Costs increase with loss."""
    if correct is False:
        return "regression"
    if not correct or len(contrasts) != planned or not calibrated or not margins:
        return "inconclusive"
    bounds = {}
    for name, limit in margins.items():
        values = [row.get(name) for row in contrasts]
        if limit is None or not isfinite(limit) or any(v is None or not isfinite(v) for v in values):
            continue
        bound = median_interval(values, len(margins))
        if bound:
            if bound[0] > limit:
                return "regression"
            bounds[name] = bound[1]
    if (benefit is None or not isfinite(benefit) or benefit < 0 or bounds.get("primary", 0) >= -benefit
            or any(name not in bounds or bounds[name] >= loss for name, loss in margins.items())):
        return "inconclusive"
    return "improved" if user_visible else "local gain only"
