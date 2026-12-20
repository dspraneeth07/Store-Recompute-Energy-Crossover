"""The store-or-recompute model. Every cost is per request and in one unit (joules, or seconds for the time model).

Steady state. A hit costs e_r; a miss costs e_c + e_w; recomputing costs e_c.
    store(h) = h e_r + (1 - h)(e_c + e_w)        gap(h) = store(h) - e_c = e_w - h D,   D = e_c + e_w - e_r
    h* = e_w / D

Reuse form. Storing one result pays once it is reused m* = e_w / (e_c - e_r) times, and h* = m* / (1 + m*).
Finite horizon. A result requested N times (first request always a miss) costs e_c + e_w + (N - 1) e_r when stored and
N e_c when recomputed, so storing pays when N > N* = 1 + m* = 1 / (1 - h*).
Retention. A cost rho per request (holding power x lifetime, spread over requests) moves the threshold to (e_w + rho)/D.
"""
from __future__ import annotations

import math

import numpy as np

REGIMES = ("INTERIOR", "NEVER_STORE", "ALWAYS_STORE", "UNDEFINED")


def threshold(e_c: float, e_w: float, e_r: float, rho: float = 0.0) -> float:
    """h*; nan when the denominator is zero. Never clipped: a value outside [0, 1] has its own meaning."""
    d = e_c + e_w - e_r
    return float("nan") if d == 0 else (e_w + rho) / d


def regime(e_c: float, e_w: float, e_r: float, rho: float = 0.0) -> str:
    """What the model says on h in [0, 1].

    gap(0) = e_w + rho and gap(1) = e_r + rho - e_c, and the gap is linear, so the two ends decide everything.
    """
    g0, g1 = e_w + rho, e_r + rho - e_c
    if not (math.isfinite(g0) and math.isfinite(g1)):
        return "UNDEFINED"
    if g0 >= 0 and g1 >= 0:
        return "UNDEFINED" if g0 == 0 and g1 == 0 else "NEVER_STORE"
    if g0 <= 0 and g1 <= 0:
        return "ALWAYS_STORE"
    return "INTERIOR" if g0 > 0 else "UNDEFINED"  # g0 < 0 < g1 needs a negative write cost: a measurement failure


def predicted_position(e_c: float, e_w: float, e_r: float, rho: float = 0.0) -> float:
    """The prediction on [0, 1]: h* when interior, 1 when storing never pays, 0 when it always pays, nan if undefined."""
    r = regime(e_c, e_w, e_r, rho)
    return {"INTERIOR": threshold(e_c, e_w, e_r, rho), "NEVER_STORE": 1.0, "ALWAYS_STORE": 0.0}.get(r, float("nan"))


def store_cost(h, e_c, e_w, e_r, rho=0.0):
    h = np.asarray(h, dtype=float)
    return h * e_r + (1 - h) * (e_c + e_w) + rho


def gap(h, e_c, e_w, e_r, rho=0.0):
    return store_cost(h, e_c, e_w, e_r, rho) - e_c


def break_even_reuses(e_c: float, e_w: float, e_r: float) -> float:
    """m*: reuses that repay one write. inf when a read costs at least as much as a compute."""
    return math.inf if e_c <= e_r else e_w / (e_c - e_r)


def break_even_requests(e_c: float, e_w: float, e_r: float) -> float:
    return 1.0 + break_even_reuses(e_c, e_w, e_r)


def finite_store_total(n: float, e_c: float, e_w: float, e_r: float) -> float:
    """N requests for one key, the first a miss. The first compute and write are counted once."""
    return e_c + e_w + (n - 1) * e_r


def relative_uncertainty(e_c, e_w, e_r, s_c, s_w, s_r) -> float:
    """First-order standard deviation of h* from independent standard deviations of the three costs."""
    d = e_c + e_w - e_r
    return math.sqrt((e_w * s_c) ** 2 + ((e_c - e_r) * s_w) ** 2 + (e_w * s_r) ** 2) / d ** 2


def decreasing_fit(y: np.ndarray) -> np.ndarray:
    """Least-squares non-increasing fit (pool adjacent violators)."""
    blocks: list[list[float]] = []
    for v in np.asarray(y, dtype=float):
        blocks.append([v, 1])
        while len(blocks) > 1 and blocks[-2][0] < blocks[-1][0]:
            b, a = blocks.pop(), blocks.pop()
            blocks.append([(a[0] * a[1] + b[0] * b[1]) / (a[1] + b[1]), a[1] + b[1]])
    return np.concatenate([[v] * n for v, n in blocks])


def crossings(x, g) -> list[float]:
    """Every downward zero of the piecewise-linear interpolant of g over increasing x."""
    x, g = np.asarray(x, float), np.asarray(g, float)
    return [float(x[i] + (x[i + 1] - x[i]) * g[i] / (g[i] - g[i + 1]))
            for i in range(len(g) - 1) if g[i] >= 0 > g[i + 1]]


def observed_crossover(x, g) -> dict:
    """The break-even in measured gaps g = store - recompute over increasing x.

    Primary: the single downward zero of the non-increasing fit. Also reported: the lowest raw crossing, the number of
    raw crossings and the zero of a least-squares line. `state` is CROSSES, NEVER_PAYS (gap >= 0 everywhere) or
    ALWAYS_PAYS (gap < 0 everywhere); no value is forced when nothing crosses.
    """
    x, g = np.asarray(x, float), np.asarray(g, float)
    order = np.argsort(x, kind="stable")
    x, g = x[order], g[order]
    iso = decreasing_fit(g)
    raw = crossings(x, g)
    slope, icpt = np.polyfit(x, g, 1)
    line = float(-icpt / slope) if slope < 0 else float("nan")
    if (iso >= 0).all():
        state, value = "NEVER_PAYS", float("nan")
    elif (iso < 0).all():
        state, value = "ALWAYS_PAYS", float("nan")
    else:
        state, value = "CROSSES", crossings(x, iso)[0]
    return {"state": state, "h": value, "raw_first": raw[0] if raw else float("nan"), "raw_count": len(raw), "line": line}


def observed_position(obs: dict) -> float:
    """The observation on [0, 1], on the same convention as predicted_position."""
    return obs["h"] if obs["state"] == "CROSSES" else (1.0 if obs["state"] == "NEVER_PAYS" else 0.0)


def threshold_error(position: float, obs: dict) -> float:
    """|predicted position - observed position|. Missing crossings are kept, never dropped: "storing never pays" sits at
    1 and "storing always pays" at 0. An undefined prediction is charged the largest possible error."""
    return 1.0 if not math.isfinite(position) else abs(position - observed_position(obs))
