"""Simulated sessions with a planted truth, to check that the analysis gives the right verdict. No measurement is involved
and nothing produced here is data.

Worlds:  additive   stream costs are exactly the mix of the unit costs
         penalty    every miss in a stream costs `size` x e_c more than its parts, so the true break-even moves up
         unrelated  streams break even at one half whatever the unit costs say
"""
from __future__ import annotations

import json
from pathlib import Path

import numpy as np

from . import request_generator as rg
from .crossover_model import store_cost
from .experiment_runner import POLICIES, dump

# joules and seconds per operation; compute is (fixed, per unit of decoder width). Plausible sizes, not measurements.
COST = {"ram": {"write": (1.7e-4, 9e-6), "read": (1.2e-4, 6e-6)}, "page_cache": {"write": (4.5e-4, 28e-6), "read": (3.3e-4, 21e-6)},
        "disk": {"write": (3.0e-3, 380e-6), "read": (3.7e-3, 380e-6)}}
COMPUTE = ((8e-5, 1.2e-5), (4e-6, 0.63e-6))


def write_session(cfg: dict, folder: Path, world: str = "additive", noise: float = 2.0, size: float = 0.6, seed: int = 0) -> None:
    folder.mkdir(parents=True, exist_ok=True)
    g = np.random.default_rng([seed, 77])
    e = cfg["energy"]

    def units(tier, width, scale=1.0):
        c = np.array([COMPUTE[0][0] + COMPUTE[0][1] * width, COMPUTE[1][0] + COMPUTE[1][1] * width])
        return np.array([c, np.array(COST[tier]["write"]) * scale, np.array(COST[tier]["read"]) * scale])  # (op, J|s)

    for b, s in enumerate(cfg["seeds"]):
        rows, t = [], [0.0]

        def segment(joules, seconds_each, seconds, **meta):
            """One segment: net power joules/seconds_each on top of an idle floor and bursts of other programs."""
            wall = max(seconds, 1e-3)
            n = max(1, int(round(wall / seconds_each))) if seconds_each else 1
            foreign = float(g.exponential(0.6))
            power = (joules / seconds_each if seconds_each else 0.0) + 10.0 + 7.0 * foreign + g.normal(0, noise)
            t[0] += wall
            row = {**meta, "t": t[0], "wall_s": wall, "cpu_s": wall, "calls": n, "energy_j": power * wall, "foreign_cores": foreign}
            rows.append(row)
            row["requests"] = n
            return row

        def idle(sec):
            segment(0.0, 0.0, sec, kind="idle")

        def stream(u, h):
            js = np.array([store_cost(h, *u[:, 0]), store_cost(h, *u[:, 1])])
            if world == "penalty":
                js = js + (1 - h) * size * u[0]
            if world == "unrelated":
                js = u[0] * (1 + 0.8 * (0.5 - h))
            return js

        def cell(u, grid, hot=False, **meta):
            for r in range(e["rounds"]):
                idle(e["round_idle_seconds"])
                for op, v in zip(("compute", "write", "read"), u):
                    segment(v[0], v[1], e["segment_seconds"], kind="unit", op=op, hot=False, round=r, **meta)
                    if hot:
                        k = 1.0 if op == "compute" else 0.4
                        segment(k * v[0], k * v[1], e["segment_seconds"], kind="unit", op=op, hot=True, round=r, **meta)
                for _ in range(2):
                    segment(u[0][0], u[0][1], e["segment_seconds"], kind="recompute", round=r, **meta)
                for h in grid:
                    x = stream(u, h)
                    row = segment(x[0], x[1], e["segment_seconds"], kind="stream", h_nominal=h, round=r, **meta)
                    row.update(hits=int(round(h * row["requests"])), writes=row["requests"] - int(round(h * row["requests"])))

        for at in ("start", "end"):
            for _ in range(e["reference_windows"]):
                segment(0.6, 0.006, e["reference_seconds"], kind="reference", at=at)
        rowsn = cfg["workload"]["rows"]
        for tier in cfg["tiers"]:
            pts = dict(cfg["operating_points"][tier], shared=cfg["operating_points"]["shared"])
            for name, w in pts.items():
                cell(units(tier, w), cfg["hit_rates"], True, group="primary", tier=tier, point=name, width=w, rows=rowsn)
        for c in cfg["size_ablation"]["cells"]:
            cell(units("ram", c["width"] * c["rows"] / 64, c["rows"] / 64), cfg["hit_rates"], group="size", tier="ram", point=f"rows{c['rows']}",
                 width=c["width"], rows=c["rows"])
        if s in cfg["cnn"]["seeds"]:
            for tier in cfg["cnn"]["tiers"]:
                for cut in cfg["cnn"]["cuts"]:
                    cell(units(tier, 150, 0.25), cfg["cnn"]["hit_rates"], group="cnn", tier=tier, point=cut, width=0, rows=0)
        for tier in cfg["finite"]["tiers"]:
            w = cfg["operating_points"][tier][cfg["finite"]["point"]]
            u, meta = units(tier, w), dict(group="finite", tier=tier, point=cfg["finite"]["point"], width=w, rows=rowsn)
            for r in range(e["rounds"]):
                idle(e["round_idle_seconds"])
                for _ in range(2):
                    segment(u[0][0], u[0][1], e["segment_seconds"], kind="recompute", round=r, **meta)
                for n in cfg["finite"]["requests_per_key"]:
                    x = stream(u, (n - 1) / n)
                    row = segment(x[0], x[1], e["segment_seconds"], kind="finite", requests_per_key=n, round=r, **meta)
                    row.update(hits=(n - 1) / n * row["requests"])
        p = cfg["patterns"]
        w = cfg["operating_points"]["ram"][p["point"]]
        u = units("ram", w)
        for name in p["names"]:
            cal, st = rg.pattern_with_calibration(name, p["calibration_requests"], min(8000, p["requests"]), p["universe"], np.random.default_rng([s, 5]))
            est = np.bincount(cal, minlength=p["universe"]) / len(cal)
            from .cache_policies import simulate_lru

            meta = dict(group="patterns", tier="ram", point=p["point"], width=w, rows=rowsn, pattern=name)
            for _ in range(2):
                segment(u[0][0], u[0][1], 1.0, kind="recompute", **meta)
            for f in p["capacity_fractions"]:
                cap = max(2, int(round(f * p["universe"])))
                h = simulate_lru(st.tolist(), cap) / len(st)
                x = stream(u, h)
                row = segment(x[0], x[1], 1.0, kind="pattern", capacity=cap, **meta)
                row.update(hits=h * row["requests"], h_stationary=rg.che_hit_rate(est, cap))
        for tier in cfg["policies"]["tiers"]:
            u = units(tier, cfg["operating_points"][tier]["mid"])
            for w in cfg["policies"]["workloads"]:
                for name in POLICIES:
                    h = {"recompute": None, "store_all": 0.9, "clairvoyant": 0.7}.get(name, 0.6)
                    x = u[0] if h is None else stream(u, h)
                    row = segment(x[0], x[1], 1.0, kind="policy", policy=name, group="policies", tier=tier, point="mid", workload=w["name"])
                    row.update(hits=(h or 0) * row["requests"], writes=(1 - (h or 1)) * row["requests"])
        for name in ("recompute", "lru", "lfu", "cachecross_gate", "cachecross_admit"):
            segment(3e-6, 2e-7, 1.0, kind="controller", policy=name, group="policies", tier="ram", point="mid", workload="skewed")
        for _ in range(12):
            idle(0.5)
        dump(folder / f"block{b:02d}.json", {"block": b, "seed": s, "minutes": 0.0, "valid": True, "reference_cv": 0.02, "median_foreign_cores": 0.5,
                                             "mismatches": 0, "reasons": [], "rows": rows})
    dump(folder / "session.json", {"session": folder.name, "measured": True, "source_tag": "SIMULATED", "simulated": True})


def dry_run(cfg: dict, root: Path) -> dict:
    """The verdict each world must produce."""
    from .analysis import analyze_session

    out = {}
    for world, expect in (("additive", ("supported", "validated")), ("penalty", ("refuted", "falsified")), ("unrelated", ("refuted", "falsified"))):
        write_session(cfg, root / world, world)
        v = analyze_session(cfg, world, root)["verdicts"]["H8"]
        out[world] = {"verdict": v["verdict"], "outcome": v["outcome"], "expected": expect, "error": v["error"],
                      "pass": (v["verdict"], v["outcome"]) == expect}
    (root / "dry_run.json").write_text(json.dumps(out, indent=1), encoding="utf-8")
    return out
