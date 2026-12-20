"""From raw segments to estimates, intervals and verdicts. The rules are those of PREREGISTRATION.md.

Estimation. Inside a seed, the segments of one condition are pooled into one cost per request. Across seeds, costs are
averaged first and the prediction and the break-even are computed from the averaged costs, so sensor noise averages out
before the (nonlinear) threshold is taken. Intervals are percentile bootstraps that resample whole seeds and repeat all of
it. The error of a single seed's calibration is reported next to it.
"""
from __future__ import annotations

import csv
import json
import math
from pathlib import Path
from typing import Any, Callable

import numpy as np

from ._paths import RESULTS
from .computation import CODE, COLS
from .crossover_model import (break_even_requests, crossings, decreasing_fit, observed_crossover, observed_position,
                              predicted_position, store_cost)
from .energy_measurement import combine, idle_model, net_energy
from .experiment_runner import POLICIES, dump
from .request_generator import STATIONARY

POINTS = ("low", "mid", "high")
OPS = ("compute", "write", "read")
SEGMENT_KEYS = ("kind", "group", "tier", "point", "width", "rows", "op", "hot", "h_nominal", "requests_per_key", "pattern",
                "capacity", "workload", "policy")


def load_blocks(name: str, root: Path | None = None) -> tuple[dict, list[dict]]:
    folder = (root or RESULTS / "raw") / name
    info = json.loads((folder / "session.json").read_text(encoding="utf-8"))
    return info, [json.loads(p.read_text(encoding="utf-8")) for p in sorted(folder.glob("block*.json"))]


def add_costs(block: dict, measured: bool, estimator: str) -> list[dict]:
    """One row per condition: its segments pooled into a per-request cost in energy (net J), gross (J) and time (s)."""
    net = net_energy(block["rows"], estimator) if measured else None
    grouped: dict[tuple, list[dict]] = {}
    for r in block["rows"]:
        if r["kind"] not in ("idle", "reference", "check"):
            grouped.setdefault(tuple(r.get(k) for k in SEGMENT_KEYS), []).append(r)
    out = []
    for rows in grouped.values():
        n = sum(r["requests"] for r in rows)
        row = {**rows[0], "requests": n, "segments": len(rows), "refills": sum(r.get("refills", 0) for r in rows),
               "time": sum(r["wall_s"] for r in rows) / n,
               "gross": sum(r["energy_j"] for r in rows) / n if measured else None,
               "energy": combine([(net(r), r["wall_s"], r["requests"]) for r in rows], estimator) if measured else None}
        if rows[0].get("hits") is not None:
            row["h"] = sum(r["hits"] for r in rows) / n
        out.append(row)
    return out


def ci(point: float, draws: np.ndarray) -> dict[str, float]:
    return {"mean": float(point), "lo": float(np.percentile(draws, 2.5)), "hi": float(np.percentile(draws, 97.5))}


def bounded(c: dict, bound: float) -> str:
    return "supported" if c["hi"] <= bound else ("refuted" if c["lo"] > bound else "ambiguous")


def signed(c: dict) -> str:
    """For hypotheses that a quantity is above zero."""
    return "supported" if c["lo"] > 0 else ("refuted" if c["hi"] <= 0 else "ambiguous")


def select(rows, **want):
    return [r for r in rows if all(r.get(k) == v for k, v in want.items())]


def units(rows, currency, hot=False) -> list[float]:
    d = {r["op"]: r[currency] for r in rows if r["kind"] == "unit" and r["hot"] == hot}
    return [d[o] for o in OPS]


def fast_position(x: np.ndarray, g: np.ndarray) -> float:
    """observed_position(observed_crossover(x, g)) for sorted x, without the diagnostics."""
    iso = decreasing_fit(g)
    if (iso >= 0).all():
        return 1.0
    return 0.0 if (iso < 0).all() else crossings(x, iso)[0]


class Pool:
    """Seeds x conditions for one cell: unit costs U, recompute baseline B, stream costs C at positions X."""

    def __init__(self, index: np.ndarray, U=None, B=None, C=None, X=None) -> None:
        n = index.shape[1]
        self.all = np.vstack([np.arange(n), index])  # first row: the full sample
        self.U = None if U is None else np.array(U, dtype=float)
        self.B, self.C = (None if v is None else np.array(v, dtype=float) for v in (B, C))
        self.X = None if X is None else np.array(X, dtype=float)

    def predicted(self) -> np.ndarray:
        m = self.U[self.all].mean(axis=1)
        out = np.array([predicted_position(*u) for u in m])
        return np.where(np.isfinite(out), out, 1.0)

    def observed(self) -> np.ndarray:
        x = self.X[self.all].mean(axis=1)
        g = self.C[self.all].mean(axis=1) - self.B[self.all].mean(axis=1)[:, None]
        return np.array([fast_position(a, b) for a, b in zip(x, g)])

    def per_seed(self) -> tuple[list[float], list[float]]:
        p = [predicted_position(*u) for u in self.U] if self.U is not None else []
        o = [fast_position(x, c - b) for x, c, b in zip(self.X, self.C, self.B)] if self.C is not None else []
        return [v if math.isfinite(v) else 1.0 for v in p], o


def ledger_units(width: int, rows_n: int, ledger: dict) -> tuple[float, float, float]:
    """Costs from the FLOP and byte coefficients of an earlier study on this machine. A copy touches every byte twice."""
    copy = 2 * rows_n * COLS * 4 * ledger["joules_per_byte"]
    return 2 * rows_n * width * (CODE + COLS) * ledger["joules_per_flop"], copy, copy


def analyze_session(cfg: dict, name: str, root: Path | None = None, estimator: str = "corrected") -> dict[str, Any]:
    info, blocks = load_blocks(name, root)
    a, measured = cfg["analysis"], bool(info["measured"])
    main = "energy" if measured else "time"
    currencies = ("energy", "time", "gross") if measured else ("time",)
    valid = [b for b in blocks if b["valid"]]
    session_valid = bool(valid) and len(valid) >= cfg["energy"]["min_valid_block_fraction"] * len(cfg["seeds"])
    used = valid or blocks
    data = {b["seed"]: add_costs(b, measured, estimator) for b in used}
    seeds, tiers = sorted(data), cfg["tiers"]
    draws = a["bootstrap"]
    index = np.random.default_rng(a["bootstrap_seed"]).integers(0, len(seeds), (draws, len(seeds)))
    mean_ci: Callable = lambda v: (lambda x: ci(x.mean(), x[index].mean(axis=1)))(np.asarray(v, dtype=float))
    full = lambda arr: ci(arr[0], arr[1:])  # arrays whose first entry is the full-sample estimate

    res: dict[str, Any] = {"session": name, "estimator": estimator, "measured": measured, "currency": main, "seeds": seeds,
                           "session_valid": session_valid, "source_tag": info["source_tag"], "blocks": []}
    for b in blocks:
        floor, slope = idle_model(b["rows"]) if measured else (None, None)
        res["blocks"].append({**{k: b[k] for k in ("block", "seed", "valid", "reference_cv", "median_foreign_cores", "mismatches",
                                                   "minutes", "reasons")}, "idle_floor_w": floor, "w_per_foreign_core": slope,
                              "windows": len(b["rows"]), "checked": sum(r.get("checked", 0) for r in b["rows"])})

    def cell_pool(where: dict, cur: str, kind="stream", x="h", with_units=True, sel=None) -> tuple[Pool, dict]:
        ss = sel or seeds
        rows = {s: select(data[s], **where) for s in ss}
        streams = {s: sorted((r for r in rows[s] if r["kind"] == kind), key=lambda r: r[x]) for s in ss}
        idx = index if sel is None else np.random.default_rng(a["bootstrap_seed"]).integers(0, len(sel), (draws, len(sel)))
        pool = Pool(idx, [units(rows[s], cur) for s in ss] if with_units else None,
                    [np.mean([r[cur] for r in rows[s] if r["kind"] == "recompute"]) for s in ss],
                    [[r[cur] for r in streams[s]] for s in ss], [[r[x] for r in streams[s]] for s in ss])
        return pool, rows

    # ---- primary cells ------------------------------------------------------------------------------------------------
    cells: dict[str, dict] = {}
    P: dict[tuple, np.ndarray] = {}
    O: dict[tuple, np.ndarray] = {}
    for tier in tiers:
        for point in POINTS + ("shared",):
            k = f"{tier}/{point}"
            width = cfg["operating_points"]["shared"] if point == "shared" else cfg["operating_points"][tier][point]
            c: dict[str, Any] = {"tier": tier, "point": point, "width": width}
            for cur in currencies:
                pool, rows = cell_pool(dict(group="primary", tier=tier, point=point), cur)
                P[k, cur], O[k, cur] = pool.predicted(), pool.observed()
                ps, os_ = pool.per_seed()
                h, cost, base = pool.X.mean(axis=0), pool.C.mean(axis=0), pool.B.mean()
                model = store_cost(h, *pool.U.mean(axis=0))
                diag = observed_crossover(h, cost - base)
                c[cur] = {"h_pred": full(P[k, cur]), "h_obs": full(O[k, cur]), "error": full(np.abs(P[k, cur] - O[k, cur])),
                          "signed": full(O[k, cur] - P[k, cur]), "state": diag["state"], "raw_crossings": diag["raw_count"],
                          "h_line": diag["line"], "units": {o: mean_ci(pool.U[:, i]) for i, o in enumerate(OPS)},
                          "recompute": mean_ci(pool.B), "curve": {"h": h.tolist(), "cost": cost.tolist(),
                                                                  "sd": pool.C.std(axis=0, ddof=1).tolist() if len(seeds) > 1 else None,
                                                                  "model": model.tolist()},
                          "max_relative_departure": float(np.max(np.abs(cost - model)) / base),
                          "per_seed": {"h_pred": ps, "h_obs": os_, "error": np.abs(np.subtract(ps, os_)).tolist()},
                          "_dev": np.sqrt(np.mean((pool.C - np.array([store_cost(x, *u) for x, u in zip(pool.X, pool.U)])) ** 2, axis=1)) / pool.B}
            hot = Pool(index, [units(rows[s], main, hot=True) for s in seeds])
            P[k, "hot"] = hot.predicted()
            c["hot"] = {"units": {o: mean_ci(hot.U[:, i]) for i, o in enumerate(OPS)}, "h_pred": full(P[k, "hot"]),
                        "error": full(np.abs(P[k, "hot"] - O[k, main]))}
            led = predicted_position(*ledger_units(width, cfg["workload"]["rows"], a["ledger"]))
            P[k, "ledger"] = np.full(draws + 1, led)
            c["ledger"] = {"h_pred": led, "error": full(np.abs(led - O[k, main]))}
            lo, hi = a["predicted_range"]
            c["diagnostic"] = bool(lo <= P[k, main][0] <= hi)
            c["refills"] = int(sum(r.get("refills", 0) for s in seeds for r in rows[s]))
            cells[k] = c
    res["cells"] = cells
    own = [f"{t}/{p}" for t in tiers for p in POINTS]
    diag = [k for k in own if cells[k]["diagnostic"]]
    by_tier = {t: [k for k in diag if k.startswith(t + "/")] for t in tiers}
    identifiable = all(len(v) >= 2 for v in by_tier.values())
    verdicts: dict[str, Any] = {}

    if diag:
        E = lambda which, ks: np.mean([np.abs(P[k, which] - O[k, main]) for k in ks], axis=0)
        theta, tier_ci = full(E(main, diag)), {t: full(E(main, v)) if v else None for t, v in by_tier.items()}
        pred, obs = np.array([P[k, main] for k in diag]), np.array([O[k, main] for k in diag])
        rivals = {"always store (0)": np.abs(obs), "no crossover (1)": np.abs(obs - 1), "one half (0.5)": np.abs(obs - 0.5),
                  "best constant in hindsight": np.abs(obs - np.median(obs, axis=0))}
        advantage = {k: full(v.mean(axis=0) - np.abs(obs - pred).mean(axis=0)) for k, v in rivals.items()}
        xc, yc = pred - pred.mean(axis=0), obs - obs.mean(axis=0)
        slope_ci = full((xc * yc).sum(axis=0) / np.maximum((xc ** 2).sum(axis=0), 1e-12))
        fails = {"two_tiers_beyond_0.2": sum(c is not None and c["lo"] > a["failure_bound"] for c in tier_ci.values()) >= 2,
                 "no_better_than_a_constant": any(v["lo"] <= 0 for v in advantage.values()),
                 "unrelated_to_cost_ratios": slope_ci["lo"] <= 0,
                 "fails_on_its_own_stationary_streams": theta["lo"] > a["support_bound"]}
        status = bounded(theta, a["support_bound"])
        if not (session_valid and identifiable):
            status, outcome = "ambiguous", "not identifiable"
        elif any(fails.values()):
            outcome = "falsified"
        elif status == "supported" and all(c["hi"] <= a["support_bound"] for c in tier_ci.values()):
            outcome = "validated"
        else:
            outcome = "partially validated"
        single = np.mean([cells[k][main]["per_seed"]["error"] for k in diag], axis=0)
        verdicts["H8"] = {"verdict": status, "outcome": outcome, "error": theta, "error_by_tier": tier_ci, "diagnostic_cells": diag,
                          "failure_conditions": fails, "advantage_over_constants": advantage, "slope_observed_on_predicted": slope_ci,
                          "signed_error": full((obs - pred).mean(axis=0)), "single_seed_error": mean_ci(single)}
        diff = full(E("hot", diag) - E(main, diag))
        verdicts["H8f"] = {"verdict": signed(diff), "hot_error": full(E("hot", diag)), "hot_minus_in_tier": diff,
                           "hot_error_by_tier": {t: full(E("hot", v)) for t, v in by_tier.items() if v}}
        res["ledger_error"] = full(E("ledger", diag))

        from scipy.stats import rankdata
        dev = np.array([cells[k][main]["_dev"] for k in diag])
        err = np.array([cells[k][main]["per_seed"]["error"] for k in diag])

        def spearman(i):
            return float(np.corrcoef(rankdata(dev[:, i].ravel()), rankdata(err[:, i].ravel()))[0, 1])
        rho = ci(spearman(np.arange(len(seeds))), np.array([spearman(i) for i in index[:2000]]))
        verdicts["H8d"] = {"verdict": signed(rho), "spearman": rho, "median_relative_departure": float(np.median(dev))}
    for c in cells.values():
        for cur in currencies:
            c[cur].pop("_dev")

    # ---- H8a: one computation, three tiers ----------------------------------------------------------------------------
    pairs = {}
    for i, t1 in enumerate(tiers):
        for t2 in tiers[i + 1:]:
            p, o = (full(D[f"{t2}/shared", main] - D[f"{t1}/shared", main]) for D in (P, O))
            pairs[f"{t2} - {t1}"] = {"predicted": p, "observed": o,
                                     "agree": (o["lo"] > 0 and p["mean"] > 0) or (o["hi"] < 0 and p["mean"] < 0)}
    good = sum(v["agree"] for v in pairs.values())
    verdicts["H8a"] = {"verdict": "supported" if good == len(pairs) else ("refuted" if good == 0 else "ambiguous"), "pairs": pairs}

    # ---- H8c: result size -----------------------------------------------------------------------------------------------
    sizes, so = [], []
    for c in cfg["size_ablation"]["cells"]:
        pool, _ = cell_pool(dict(group="size", point=f"rows{c['rows']}"), main)
        p, o = pool.predicted(), pool.observed()
        so.append(o)
        sizes.append({"rows": c["rows"], "bytes": c["rows"] * COLS * 4, "width": c["width"], "flops": 2 * c["rows"] * c["width"] * (CODE + COLS),
                      "h_pred": full(p), "h_obs": full(o), "error": full(np.abs(p - o)), "units": {q: mean_ci(pool.U[:, i]) for i, q in enumerate(OPS)},
                      "curve": {"h": pool.X.mean(axis=0).tolist(), "cost": pool.C.mean(axis=0).tolist(), "recompute": float(pool.B.mean())}})
    res["size"] = sizes
    rise = full(so[-1] - so[0])
    verdicts["H8c"] = {"verdict": signed(rise), "observed_rise": rise, "error": float(np.mean([z["error"]["mean"] for z in sizes]))}

    # ---- H8b: access patterns ------------------------------------------------------------------------------------------
    star = P[f"ram/{cfg['patterns']['point']}", main]
    pat, real, stat = {}, {}, {}
    for p in cfg["patterns"]["names"]:
        out = {"stationary": p in STATIONARY}
        for x, store in (("h", real), ("h_stationary", stat)):
            pool, _ = cell_pool(dict(group="patterns", pattern=p), main, kind="pattern", x=x, with_units=False)
            o = pool.observed()
            store[p] = np.abs(star - o)
            tag = "realised" if x == "h" else "stationary_model"
            out[f"crossover_{tag}"], out[f"error_{tag}"] = full(o), full(store[p])
            out[x] = pool.X.mean(axis=0).tolist()
            out["cost"], out["recompute"] = pool.C.mean(axis=0).tolist(), float(pool.B.mean())
        pat[p] = out
    res["patterns"] = pat
    grp = lambda d, flag: np.mean([v for k, v in d.items() if pat[k]["stationary"] == flag], axis=0)
    d = full(grp(stat, False) - grp(stat, True))
    verdicts["H8b"] = {"verdict": signed(d), "nonstationary_minus_stationary": d, "error_stationary_patterns": full(grp(stat, True)),
                       "error_nonstationary_patterns": full(grp(stat, False)),
                       "error_with_realised_hit_rate": full(np.mean(list(real.values()), axis=0))}

    # ---- H8e: finite horizons ------------------------------------------------------------------------------------------
    fin, fe = {}, []
    for tier in cfg["finite"]["tiers"]:
        k = f"{tier}/{cfg['finite']['point']}"
        pool, _ = cell_pool(dict(group="finite", tier=tier), main, kind="finite", with_units=False)
        o = pool.observed()
        fe.append(np.abs(P[k, main] - o))
        u = [cells[k][main]["units"][q]["mean"] for q in OPS]
        fin[tier] = {"error": full(fe[-1]), "h_pred": full(P[k, main]), "h_obs": full(o), "requests_predicted": break_even_requests(*u),
                     "requests_observed": 1 / (1 - o[0]) if o[0] < 1 else None, "n": sorted(cfg["finite"]["requests_per_key"]),
                     "h": pool.X.mean(axis=0).tolist(), "cost": pool.C.mean(axis=0).tolist(), "recompute": float(pool.B.mean())}
    res["finite"] = fin
    f = full(np.mean(fe, axis=0))
    verdicts["H8e"] = {"verdict": bounded(f, a["support_bound"]), "error": f}

    # ---- H8g: energy against latency ------------------------------------------------------------------------------------
    if measured:
        G = {k: O[k, "energy"] - O[k, "time"] for k in own}
        res["energy_vs_time"] = {k: {"observed": full(G[k]), "predicted": full(P[k, "energy"] - P[k, "time"])} for k in own}
        tg = {t: full(np.mean([G[f"{t}/{p}"] for p in POINTS], axis=0)) for t in tiers}
        if "disk" in tg:
            v = tg["disk"]
            verdicts["H8g"] = {"verdict": "supported" if v["hi"] < 0 else ("refuted" if v["lo"] >= 0 else "ambiguous"), "energy_minus_time_by_tier": tg}
        res["net_power_w"] = {t: {op: mean_ci([np.mean([r["energy"] / r["time"] for r in select(data[s], group="primary", tier=t, kind="unit", op=op, hot=False)])
                                               for s in seeds]) for op in OPS} for t in tiers}

    # ---- H8h: frozen CNN -----------------------------------------------------------------------------------------------
    cs = [s for s in seeds if select(data[s], group="cnn")]
    if cs:
        cnn, ce = {}, []
        for tier in cfg["cnn"]["tiers"]:
            for cut in cfg["cnn"]["cuts"]:
                pool, _ = cell_pool(dict(group="cnn", tier=tier, point=cut), main, sel=cs)
                p, o = pool.predicted(), pool.observed()
                ce.append(np.abs(p - o))
                save_ = 1 - pool.C[pool.all].mean(axis=1)[:, -1] / pool.B[pool.all].mean(axis=1)
                cnn[f"{tier}/{cut}"] = {"h_pred": full(p), "h_obs": full(o), "error": full(ce[-1]), "saving_at_full_hit_rate": full(save_),
                                        "units": {q: float(pool.U[:, i].mean()) for i, q in enumerate(OPS)}, "h": pool.X.mean(axis=0).tolist(),
                                        "cost": pool.C.mean(axis=0).tolist(), "recompute": float(pool.B.mean())}
        c = full(np.mean(ce, axis=0))
        res["cnn"] = cnn
        verdicts["H8h"] = {"verdict": bounded(c, a["support_bound"]), "error": c, "seeds": cs}

    # ---- H8i: policies ---------------------------------------------------------------------------------------------------
    pol, excess = {}, {p: [] for p in POLICIES}
    allidx = np.vstack([np.arange(len(seeds)), index])
    for tier in cfg["policies"]["tiers"]:
        for w in cfg["policies"]["workloads"]:
            get = lambda s, p: select(data[s], group="policies", tier=tier, workload=w["name"], kind="policy", policy=p)[0]
            m = np.array([[get(s, p)[main] for p in POLICIES] for s in seeds])[allidx].mean(axis=1)
            best = np.minimum(m[:, POLICIES.index("recompute")], m[:, POLICIES.index("lru")])
            rel = m / best[:, None] - 1
            pol[f"{tier}/{w['name']}"] = {p: {"cost": full(m[:, i]), "excess": full(rel[:, i]), "time": float(np.mean([get(s, p)["time"] for s in seeds])),
                                              "h": float(np.mean([get(s, p)["h"] for s in seeds])),
                                              "writes_per_request": float(np.mean([get(s, p)["writes"] / get(s, p)["requests"] for s in seeds]))}
                                          for i, p in enumerate(POLICIES)}
            for i, p in enumerate(POLICIES):
                excess[p].append(rel[:, i])
    res["policies"] = pol
    res["policy_excess"] = {p: full(np.mean(v, axis=0)) for p, v in excess.items()}
    g = res["policy_excess"]["cachecross_gate"]
    verdicts["H8i"] = {"verdict": bounded(g, a["policy_margin"]), "gate_excess": g, **{f"{p}_excess": res["policy_excess"][p] for p in POLICIES if p != "cachecross_gate"}}
    res["controller"] = {p: mean_ci([select(data[s], group="policies", kind="controller", policy=p)[0][main] for s in seeds])
                         for p in ("recompute", "lru", "lfu", "cachecross_gate", "cachecross_admit")}

    if not session_valid:
        for v in verdicts.values():
            v["verdict"] = "ambiguous"
    if cfg.get("mode") == "smoke":
        for v in verdicts.values():
            v["verdict"] = None
    res["verdicts"] = verdicts
    res["sensitivity"] = sensitivities(cfg, cells, tiers, main)
    return res


def sensitivities(cfg, cells, tiers, main) -> dict[str, Any]:
    """Energy outside the CPU package is not measured. These rows ask how far assumed values would move the threshold."""
    size, s = cfg["workload"]["rows"] * COLS * 4, cfg["analysis"]["sensitivity"]
    out: dict[str, Any] = {"dram": [], "ssd": [], "holding": []}
    if main != "energy":
        return out
    for t in tiers:
        for p in POINTS:
            c = cells[f"{t}/{p}"]
            e_c, e_w, e_r = (c["energy"]["units"][o]["mean"] for o in OPS)
            for d in s["dram_nanojoules_per_byte"]:  # a write moves the line in and out of memory, a read moves it in
                x = d * 1e-9 * size
                out["dram"].append({"cell": f"{t}/{p}", "nJ_per_byte": d, "h": predicted_position(e_c, e_w + 2 * x, e_r + x)})
            if t == "disk":
                for w in s["ssd_active_watts"]:
                    tm = {o: c["time"]["units"][o]["mean"] for o in OPS}
                    out["ssd"].append({"cell": f"{t}/{p}", "watts": w, "h": predicted_position(e_c, e_w + w * tm["write"], e_r + w * tm["read"])})
            if t == "ram":  # time a stored result may wait for its next use before holding it costs more than it saves
                for w in s["dram_watts_per_gib"]:
                    out["holding"].append({"cell": f"{t}/{p}", "W_per_GiB": w, "seconds": max(e_c - e_r, 0.0) / (w * size / 2 ** 30)})
    return out


def _json_safe(o):
    if isinstance(o, dict):
        return {k: _json_safe(v) for k, v in o.items()}
    if isinstance(o, (list, tuple)):
        return [_json_safe(v) for v in o]
    if isinstance(o, (float, np.floating)):
        return float(o) if math.isfinite(o) else None
    if isinstance(o, np.integer):
        return int(o)
    return bool(o) if isinstance(o, np.bool_) else o


def analyze(cfg: dict, name: str, root: Path | None = None, folder: Path | None = None) -> dict[str, Any]:
    """The registered analysis, plus the same analysis without the background correction, saved side by side."""
    res = analyze_session(cfg, name, root)
    if res["measured"]:
        alt = analyze_session(cfg, name, root, estimator="median")
        res["uncorrected"] = {"verdicts": {k: {q: v[q] for q in ("verdict", "outcome", "error") if q in v} for k, v in alt["verdicts"].items()},
                              "error_by_tier": alt["verdicts"].get("H8", {}).get("error_by_tier"),
                              "cells": {k: {q: c["energy"][q] for q in ("h_pred", "h_obs", "error")} for k, c in alt["cells"].items()},
                              "energy_minus_time_by_tier": alt["verdicts"].get("H8g", {}).get("energy_minus_time_by_tier")}
        res["verdicts_that_change_without_correction"] = [k for k, v in res["verdicts"].items() if v["verdict"] != alt["verdicts"][k]["verdict"]]
    save(res, folder)
    return res


def save(res: dict, folder: Path | None = None) -> None:
    folder = folder or RESULTS / "processed"
    folder.mkdir(parents=True, exist_ok=True)
    dump(folder / "analysis.json", _json_safe(res))
    cur = res["currency"]
    unit = "J" if cur == "energy" else "s"
    with open(folder / "per_tier_costs.csv", "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["tier", "point", "decoder_width", "result_bytes", "operation", f"cost_{unit}", "ci_low", "ci_high", "seconds",
                    "source_tag", "boundary", "session"])
        for c in res["cells"].values():
            for op, v in c[cur]["units"].items():
                w.writerow([c["tier"], c["point"], c["width"], 64 * COLS * 4, op, v["mean"], v["lo"], v["hi"], c["time"]["units"][op]["mean"],
                            res["source_tag"], "CPU package, net of idle and background" if cur == "energy" else "wall time", res["session"]])
    with open(folder / "seed_level_results.csv", "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["seed", "tier", "point", "currency", "h_predicted", "h_observed", "absolute_error"])
        for c in res["cells"].values():
            for q in ("energy", "time", "gross"):
                if q in c:
                    e = c[q]["per_seed"]
                    for i, s in enumerate(res["seeds"]):
                        w.writerow([s, c["tier"], c["point"], q, e["h_pred"][i], e["h_obs"][i], e["error"][i]])


__all__ = ["analyze", "analyze_session", "save", "load_blocks", "observed_position"]
