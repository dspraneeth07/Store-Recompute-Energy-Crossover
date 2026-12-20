"""The pilot and the measured session.

Pilot: unit costs only (compute, write, read) on seeds that are never used again. It never replays a request stream, so it
cannot see a measured break-even. It sets the decoder widths of the operating points and nothing else.

Session: one block per seed. A block holds idle windows spread over its length, reference-kernel windows at both ends, and
these groups in shuffled order. Inside a cell every condition is measured in several short segments, arranged in complete
rounds whose order is shuffled, so a burst of background activity or a slow drift touches all conditions alike:
    primary    tier x operating point: three unit costs measured separately, then streams at eleven hit rates
    size       result-size ablation at a fixed operation count
    patterns   seven access patterns, LRU capacity sweep (RAM)
    policies   seven serving policies on four workloads (RAM and disk)
    finite     every key requested exactly N times
    cnn        activations of a frozen CNN at two cut points
"""
from __future__ import annotations

import json
import os
import time
from pathlib import Path
from typing import Any, Callable

import numpy as np

from . import request_generator as rg
from ._paths import RESULTS
from .cache_policies import (CrossAdmit, CrossGate, Fifo, Lfu, Lru, Recompute, Scripted, check_outputs, clairvoyant_ops,
                             simulate_lru)
from .computation import Codes, Decoder, FrozenCnn
from .crossover_model import break_even_reuses, predicted_position
from .energy_measurement import Recorder, combine, net_energy, prepare_process, running_browsers, unpinned, wait_for_quiet
from .memory_tiers import open_tier, unavailable_tiers
from .validation import check_frozen, environment

CHUNK_SECONDS = 0.04
POLICIES = ("recompute", "store_all", "lru", "lfu", "cachecross_gate", "cachecross_admit", "clairvoyant")


def dump(path: Path, obj: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(path.suffix + ".tmp")
    tmp.write_text(json.dumps(obj, indent=1, default=lambda o: o.item() if hasattr(o, "item") else str(o)), encoding="utf-8")
    os.replace(tmp, path)


def quick_seconds(fn: Callable[[list[int]], None], keys: list[int]) -> float:
    """Rough cost of one request, used only to size chunks."""
    t0 = time.perf_counter()
    fn(keys)
    return max((time.perf_counter() - t0) / len(keys), 1e-7)


def keyed_window(rec: Recorder, serve, make_keys: Callable[[int], list[int]], seconds: float, per_request: float,
                 **meta: Any) -> dict[str, Any]:
    """Serve keys in chunks for at least `seconds`. Keys are generated before the window opens; if they run out, more
    are generated inside it and the row is flagged (`refills`)."""
    chunk = max(4, int(CHUNK_SECONDS / per_request))
    keys = make_keys(chunk * max(4, int(2.2 * seconds / CHUNK_SECONDS)))
    state = {"at": 0, "refills": 0, "keys": keys}

    def step() -> None:
        a = state["at"]
        if a + chunk > len(state["keys"]):
            state["keys"], a = make_keys(len(keys)), 0
            state["refills"] += 1
        serve(state["keys"][a:a + chunk])
        state["at"] = a + chunk

    row = rec.window(step, seconds, **meta)
    row.update(requests=row["calls"] * chunk, refills=state["refills"])
    return row


class Stream:
    """Controlled hit-rate keys that always continue from the server's real cache content."""

    def __init__(self, server: Fifo, universe: int, rng: np.random.Generator) -> None:
        self.server, self.universe, self.rng = server, universe, rng

    def keys(self, h: float) -> Callable[[int], list[int]]:
        def make(n: int) -> list[int]:
            return rg.controlled(h, n, self.server.slot_key, self.server.pointer, self.universe, self.rng)
        return make

    def next_keys(self, n: int) -> list[int]:
        first = self.server.slot_key[self.server.pointer - 1] + 1
        return [(first + i) % self.universe for i in range(n)]


def unit_windows(rec: Recorder, server: Fifo, stream: Stream, seconds: float, which: str, hot: bool, **meta) -> None:
    """One operation alone. In-tier: over the tier's whole working set, as the stream uses it. Hot: always slot 0."""
    out, compute, tier = server.out, server.compute, server.tier
    if hot:
        k0 = server.slot_key[0]
        compute(k0, out)  # slot 0 is rewritten with its own result, so the cache stays correct
        op = {"compute": lambda: compute(k0, out), "write": lambda: tier.write(0, out), "read": lambda: tier.read(0, out)}[which]

        def serve(keys):
            for _ in keys:
                op()

        def make(n):
            return [0] * n
    elif which == "compute":
        def serve(keys):
            for k in keys:
                compute(k, out)
        make = stream.next_keys
    elif which == "write":
        compute(server.slot_key[server.pointer], out)
        serve, make = server.write_only, stream.next_keys
    else:
        serve, make = server.serve, stream.keys(1.0)
    keyed_window(rec, serve, make, seconds, quick_seconds(serve, make(24)), kind="unit", op=which, hot=hot, **meta)


def unit_costs(rec: Recorder, meta: dict) -> dict[str, float]:
    """In-tier unit costs of one cell, for the controllers. Joules if measured, otherwise seconds."""
    rows = [r for r in rec.rows if r["kind"] == "unit" and not r["hot"] and all(r.get(k) == v for k, v in meta.items())]
    net = net_energy(rec.rows) if rec.measured else (lambda r: r["wall_s"])
    return {op: combine([(net(r), r["wall_s"], r["requests"]) for r in rows if r["op"] == op]) for op in {r["op"] for r in rows}}


def rounds(rec: Recorder, energy: dict, jobs: list, rng: np.random.Generator):
    """Yield every job once per round, in a new random order each round, with one idle segment opening each round."""
    for r in range(energy["rounds"]):
        rec.idle(energy["round_idle_seconds"])
        for i in rng.permutation(len(jobs)):
            yield r, jobs[i]


def run_cell(rec: Recorder, store, compute, shape, grid: list[float], rng: np.random.Generator, universe: int, hot: bool,
             energy: dict, **meta) -> dict[str, float]:
    """Unit costs measured separately, then recompute and cached streams, all in one shuffled order."""
    server = Fifo(compute, store, store.slots, shape)
    server.prefill()
    stream = Stream(server, universe, rng)
    plain = Recompute(compute, store, store.slots, shape)
    jobs: list[tuple] = [("unit", op, False) for op in ("compute", "write", "read")]
    if hot:
        jobs += [("unit", op, True) for op in ("compute", "write", "read")]
    jobs += [("recompute", None, None)] * 2 + [("stream", h, None) for h in grid]
    seconds = energy["segment_seconds"]
    for r, (kind, a, b) in rounds(rec, energy, jobs, rng):
        if kind == "unit":
            unit_windows(rec, server, stream, seconds, a, b, round=r, **meta)
        elif kind == "recompute":
            recompute_window(rec, plain, universe, rng, seconds, round=r, **meta)
        else:
            make = stream.keys(a)
            per = quick_seconds(server.serve, make(48))
            server.reset_counts()
            row = keyed_window(rec, server.serve, make, seconds, per, kind="stream", h_nominal=a, round=r, **meta)
            row.update(hits=server.hits, writes=server.writes, h=server.hits / server.requests)
    server.prefill()  # the write calibration stored one constant result under many keys; refill before checking values
    keys = stream.keys(0.5)(24)
    rec.rows.append({"kind": "check", "mismatches": check_outputs(server, keys), "checked": len(keys), **meta})
    return unit_costs(rec, meta)


def recompute_window(rec, plain: Recompute, universe: int, rng, seconds: float, **meta) -> None:
    def make(n):
        return rng.integers(0, universe, n).tolist()
    keyed_window(rec, plain.serve, make, seconds, quick_seconds(plain.serve, make(24)), kind="recompute", **meta)


# ---------------------------------------------------------------- groups of one block --------------------------------
def group_tier(rec, cfg, seed, rng, tier_name, calib) -> None:
    c, sec = cfg["workload"], cfg["energy"]["segment_seconds"]
    codes = Codes(2 * c["slots"], c["rows"], seed)
    tier = open_tier(tier_name, c["slots"], (c["rows"], 512))
    points = dict(cfg["operating_points"][tier_name], shared=cfg["operating_points"]["shared"])
    try:
        for name in [list(points)[i] for i in rng.permutation(len(points))]:
            d = Decoder(codes, points[name], seed)
            rec.idle(cfg["energy"]["idle_gap_seconds"])
            calib[(tier_name, name)] = run_cell(rec, tier, d.compute, d.result_shape, cfg["hit_rates"], rng, codes.keys, True, cfg["energy"],
                                                group="primary", tier=tier_name, point=name, width=points[name], rows=c["rows"])
        rec.idle(cfg["energy"]["idle_gap_seconds"])
        if tier_name in cfg["policies"]["tiers"]:
            classes = cfg["policies"]["tiers"][tier_name]["classes"]
            servers = {}  # compute cost of each key class, for the per-key policy
            for name, width in classes.items():
                d = Decoder(codes, width, seed)
                servers[name] = Fifo(d.compute, tier, tier.slots, d.result_shape)
                servers[name].slot_key, servers[name].pointer = list(range(tier.slots)), 0
            for r, name in rounds(rec, cfg["energy"], list(classes), rng):
                unit_windows(rec, servers[name], Stream(servers[name], codes.keys, rng), sec, "compute", False, round=r,
                             group="classes", tier=tier_name, point=name, width=classes[name], rows=c["rows"])
            for name in classes:
                calib[(tier_name, name)] = unit_costs(rec, {"group": "classes", "tier": tier_name, "point": name})
            group_policies(rec, cfg, seed, rng, tier, tier_name, codes, calib)
        if tier_name in cfg["finite"]["tiers"]:
            rec.idle(cfg["energy"]["idle_gap_seconds"])
            group_finite(rec, cfg, seed, rng, tier, tier_name, codes)
        if tier_name == "ram":
            rec.idle(cfg["energy"]["idle_gap_seconds"])
            group_patterns(rec, cfg, seed, rng, tier, codes)
    finally:
        tier.close()


def group_finite(rec, cfg, seed, rng, tier, tier_name, codes) -> None:
    f, sec = cfg["finite"], cfg["energy"]["segment_seconds"]
    d = Decoder(codes, cfg["operating_points"][tier_name][f["point"]], seed)
    server = Fifo(d.compute, tier, tier.slots, d.result_shape)
    server.prefill()
    meta = dict(group="finite", tier=tier_name, point=f["point"], width=d.width, rows=codes.rows)
    plain = Recompute(d.compute, tier, tier.slots, d.result_shape)
    jobs = [0, 0] + list(f["requests_per_key"])
    for r, n_req in rounds(rec, cfg["energy"], jobs, rng):
        if n_req == 0:
            recompute_window(rec, plain, codes.keys, rng, sec, round=r, **meta)
            continue

        def make(n, n_req=n_req):
            first = (server.slot_key[server.pointer - 1] + 1) % codes.keys
            return rg.finite_reuse(n_req, n, first, codes.keys, f["active_keys"], rng)

        per = quick_seconds(server.serve, make(48 * n_req))
        server.reset_counts()
        row = keyed_window(rec, server.serve, make, sec, per, kind="finite", requests_per_key=n_req, round=r, **meta)
        row.update(hits=server.hits, writes=server.writes, h=server.hits / server.requests)


def group_patterns(rec, cfg, seed, rng, tier, codes) -> None:
    p = cfg["patterns"]
    d = Decoder(codes, cfg["operating_points"]["ram"][p["point"]], seed)
    u, shape = p["universe"], d.result_shape
    for name in [p["names"][i] for i in rng.permutation(len(p["names"]))]:
        calibration, stream = rg.pattern_with_calibration(name, p["calibration_requests"], p["warm_requests"] + p["requests"], u,
                                                          np.random.default_rng([seed, 5, rg.PATTERNS.index(name)]))
        est = np.bincount(calibration, minlength=u) / len(calibration)
        warm, timed = stream[:p["warm_requests"]].tolist(), stream[p["warm_requests"]:].tolist()
        meta = dict(group="patterns", tier="ram", point=p["point"], width=d.width, rows=codes.rows, pattern=name)
        jobs = [None, None] + list(p["capacity_fractions"])
        for i in rng.permutation(len(jobs)):
            if jobs[i] is None:
                s = Recompute(d.compute, tier, tier.slots, shape)
                row = rec.window(lambda: s.serve(timed), 0.0, kind="recompute", **meta)
                row["requests"] = len(timed)
                continue
            cap = max(2, int(round(jobs[i] * u)))
            s = Lru(d.compute, tier, cap, shape)
            s.serve(warm)
            s.reset_counts()
            row = rec.window(lambda: s.serve(timed), 0.0, kind="pattern", capacity=cap, **meta)
            row.update(requests=len(timed), hits=s.hits, writes=s.writes, h=s.hits / s.requests,
                       h_stationary=rg.che_hit_rate(est, cap))
        rec.idle(cfg["energy"]["idle_gap_seconds"])


def build_policy(name, compute, tier, cap, universe, shape, h_star, epoch, reuses, classes, stream, choose_store):
    if name == "recompute":
        return Recompute(compute, tier, cap, shape)
    if name == "store_all":
        return Lru(compute, tier, universe, shape)
    if name == "cachecross_gate":
        return CrossGate(compute, tier, cap, shape, h_star, epoch)
    if name == "cachecross_admit":
        return CrossAdmit(compute, tier, cap, shape, reuses, classes)
    if name == "clairvoyant":
        s = Scripted(compute, tier, cap, shape)
        s.load(clairvoyant_ops(stream, cap) if choose_store else [-1] * len(stream))
        return s
    return {"lru": Lru, "lfu": Lfu}[name](compute, tier, cap, shape)


class NullTier:
    read = write = staticmethod(lambda slot, array: None)


def group_policies(rec, cfg, seed, rng, tier, tier_name, codes, calib) -> None:
    p = cfg["policies"]
    t = p["tiers"][tier_name]
    u, shape = t["universe"], (codes.rows, 512)
    mid = Decoder(codes, cfg["operating_points"][tier_name][p["point"]], seed)
    pair = [Decoder(codes, w, seed).compute for w in t["classes"].values()]
    unit = calib[(tier_name, p["point"])]
    e_w, e_r = unit["write"], unit["read"]
    for wi, w in enumerate(p["workloads"]):
        g = np.random.default_rng([seed, 6, wi, len(tier_name)])
        _, stream = rg.pattern_with_calibration(w["pattern"], 1, t["warm_requests"] + t["requests"], u, g)
        stream = stream.tolist()
        warm, timed = stream[:t["warm_requests"]], stream[t["warm_requests"]:]
        cap = int(round(w["capacity_fraction"] * u))
        if w["mixed"]:
            classes = g.integers(0, 2, u).tolist()

            def compute(k, out, classes=classes):
                pair[classes[k]](k, out)
            costs = [calib[(tier_name, c)]["compute"] for c in t["classes"]]
        else:
            classes, compute, costs = [0] * u, mid.compute, [unit["compute"]]
        h_star = predicted_position(float(np.mean([costs[classes[k]] for k in warm])), e_w, e_r)
        h_star = h_star if np.isfinite(h_star) else 1.0
        reuses = [break_even_reuses(c, e_w, e_r) for c in costs]
        choose = w["mixed"] or simulate_lru(stream, cap) / len(stream) > h_star
        args = (cap, u, shape, h_star, t["epoch"], reuses, classes, stream, choose)
        meta = dict(group="policies", tier=tier_name, point=p["point"], workload=w["name"])
        for name in [POLICIES[i] for i in rng.permutation(len(POLICIES))]:
            s = build_policy(name, compute, tier, *args)
            s.serve(warm)
            s.reset_counts()
            row = rec.window(lambda: s.serve(timed), 0.0, kind="policy", policy=name, h_star_used=h_star, **meta)
            row.update(**s.counts(), h=s.hits / s.requests, switches=getattr(s, "switches", None))
            if name != "clairvoyant":
                rec.rows.append({"kind": "check", "mismatches": check_outputs(s, stream[-12:]), "checked": 12, "policy": name, **meta})
        if wi == 0 and tier_name == "ram":  # directory work alone: the same policies with the three operations removed
            for name in ("recompute", "lru", "lfu", "cachecross_gate", "cachecross_admit"):
                s = build_policy(name, lambda k, out: None, NullTier, *args)
                s.serve(warm)
                row = rec.window(lambda: s.serve(timed), cfg["energy"]["controller_seconds"], kind="controller", policy=name, **meta)
                row["requests"] = row["calls"] * len(timed)
        rec.idle(cfg["energy"]["idle_gap_seconds"])


def group_size(rec, cfg, seed, rng) -> None:
    for a in cfg["size_ablation"]["cells"]:
        codes = Codes(2 * a["slots"], a["rows"], seed)
        d = Decoder(codes, a["width"], seed)
        tier = open_tier("ram", a["slots"], d.result_shape)
        rec.idle(cfg["energy"]["idle_gap_seconds"])
        try:
            run_cell(rec, tier, d.compute, d.result_shape, cfg["hit_rates"], rng, codes.keys, False,
                     cfg["energy"], group="size", tier="ram", point=f"rows{a['rows']}", width=a["width"], rows=a["rows"])
        finally:
            tier.close()


def group_cnn(rec, cfg, seed, rng) -> None:
    from .datasets import load_cnn

    c = cfg["cnn"]
    state, images = load_cnn()
    images = images[np.random.default_rng([seed, 7]).permutation(len(images))[:2 * c["slots"]]]
    for tier_name in [c["tiers"][i] for i in rng.permutation(len(c["tiers"]))]:
        for cut in c["cuts"]:
            net = FrozenCnn(state, images, cut)
            tier = open_tier(tier_name, c["slots"], net.result_shape)
            rec.idle(cfg["energy"]["idle_gap_seconds"])
            try:
                run_cell(rec, tier, net.compute, net.result_shape, c["hit_rates"], rng, len(images), False,
                         cfg["energy"], group="cnn", tier=tier_name, point=cut, width=0, rows=0)
            finally:
                tier.close()


# ---------------------------------------------------------------- drivers --------------------------------------------
def reference(rec: Recorder, cfg: dict, where: str) -> None:
    """A fixed matrix product on eight threads, unpinned: a large load whose energy per call shows how stable the machine is."""
    import torch

    g = torch.Generator().manual_seed(0)
    a, b = torch.randn(768, 768, generator=g), torch.randn(768, 768, generator=g)
    with unpinned(8):
        for _ in range(20):
            a @ b
        for _ in range(cfg["energy"]["reference_windows"]):
            rec.window(lambda: a @ b, cfg["energy"]["reference_seconds"], kind="reference", at=where)


def run_block(rec: Recorder, cfg: dict, seed: int, groups) -> None:
    rng = np.random.default_rng([seed, 9])
    rec.idle(cfg["energy"]["idle_seconds"])
    reference(rec, cfg, "start")
    calib: dict = {}
    jobs: list[Callable[[], None]] = []
    if "primary" in groups:
        jobs += [lambda t=t: group_tier(rec, cfg, seed, rng, t, calib) for t in cfg["tiers"]]
    if "size" in groups:
        jobs.append(lambda: group_size(rec, cfg, seed, rng))
    if "cnn" in groups and seed in cfg["cnn"]["seeds"]:
        jobs.append(lambda: group_cnn(rec, cfg, seed, rng))
    for i in rng.permutation(len(jobs)):
        jobs[i]()
    reference(rec, cfg, "end")
    rec.idle(cfg["energy"]["idle_seconds"])


def gate(rows: list[dict], cfg: dict, measured: bool) -> dict[str, Any]:
    ref = [(r["energy_j"] if measured else r["wall_s"]) / r["calls"] for r in rows if r["kind"] == "reference"]
    work = [r["foreign_cores"] for r in rows if r["kind"] not in ("idle", "reference", "check")]
    cv, foreign = float(np.std(ref, ddof=1) / np.mean(ref)), float(np.median(work))
    bad = sum(r["mismatches"] for r in rows if r["kind"] == "check")
    reasons = []
    if cv > cfg["energy"]["max_reference_cv"]:
        reasons.append(f"reference CV {cv:.3f} above {cfg['energy']['max_reference_cv']}")
    if foreign > cfg["energy"]["max_median_foreign_cores"]:
        reasons.append(f"median foreign load {foreign:.2f} cores above {cfg['energy']['max_median_foreign_cores']}")
    if bad:
        reasons.append(f"{bad} stored results differ from recomputed ones")
    return {"reference_cv": cv, "median_foreign_cores": foreign, "mismatches": bad, "valid": not reasons, "reasons": reasons}


def run_session(cfg: dict, name: str, enforce: bool = True, groups=("primary", "size", "cnn"), root: Path | None = None) -> Path:
    out = (root or RESULTS / "raw") / name
    out.mkdir(parents=True, exist_ok=True)
    e = cfg["energy"]
    info: dict[str, Any] = {"session": name, "started": time.strftime("%Y-%m-%dT%H:%M:%S%z"),
                            "preregistration_sha256": check_frozen() if enforce else None,
                            "environment": environment(), "unavailable_tiers": unavailable_tiers()}
    if (out / "session.json").exists():
        info = json.loads((out / "session.json").read_text(encoding="utf-8"))
        info.setdefault("resumed", []).append(time.strftime("%Y-%m-%dT%H:%M:%S%z"))
    if enforce:
        info["quiet"] = wait_for_quiet(e["quiet_cpu_percent"], e["cooldown_seconds"], e["max_wait_seconds"])
    info["process"] = prepare_process()
    for b, seed in enumerate(cfg["seeds"]):
        done = out / f"block{b:02d}.json"
        if done.exists():
            continue
        if enforce and running_browsers():
            wait_for_quiet(e["quiet_cpu_percent"], e["cooldown_seconds"], e["max_wait_seconds"])
        rec = Recorder(require_energy=enforce and e["require_measured"])
        info.setdefault("instruments", {})[str(b)] = rec.instrument
        info.update(source_tag=rec.source_tag, measured=rec.measured)
        dump(out / "session.json", info)
        t0 = time.time()
        try:
            run_block(rec, cfg, int(seed), groups)
        finally:
            rec.close()
        v = gate(rec.rows, cfg, rec.measured)
        dump(done, {"block": b, "seed": int(seed), "started": t0, "minutes": (time.time() - t0) / 60, **v, "rows": rec.rows})
        print(f"block {b} seed {seed}: {'VALID' if v['valid'] else 'INVALID'} cv={v['reference_cv']:.3f} "
              f"foreign={v['median_foreign_cores']:.2f} windows={len(rec.rows)} {(time.time() - t0) / 60:.1f} min {v['reasons']}", flush=True)
    info["finished"] = time.strftime("%Y-%m-%dT%H:%M:%S%z")
    dump(out / "session.json", info)
    return out


def run_pilot(cfg: dict, seeds=None, path: Path | None = None) -> Path:
    """Unit costs over a grid of decoder widths, in the same segments and rounds as the session. No stream is replayed."""
    p, rows, e = cfg["pilot"], [], cfg["energy"]
    info = {"started": time.strftime("%Y-%m-%dT%H:%M:%S%z"), "environment": environment(), "process": prepare_process()}
    for seed in seeds or p["seeds"]:
        rng = np.random.default_rng([seed, 11])
        rec = Recorder(require_energy=e["require_measured"])
        rec.idle(3)
        reference(rec, cfg, "start")
        plan = [(t, cfg["workload"]["rows"], cfg["workload"]["slots"], p["widths"][t]) for t in cfg["tiers"]]
        plan += [("ram", a["rows"], a["slots"], a["widths"]) for a in p["sizes"]]
        for tier_name, rows_n, slots, widths in plan:
            codes = Codes(2 * slots, rows_n, seed)
            tier = open_tier(tier_name, slots, (rows_n, 512))
            decoders = {w: Decoder(codes, w, seed) for w in widths}
            server = Fifo(decoders[widths[0]].compute, tier, slots, decoders[widths[0]].result_shape)
            server.prefill()
            stream = Stream(server, codes.keys, rng)
            for r, (op, w) in rounds(rec, e, [("write", widths[0]), ("read", widths[0])] + [("compute", w) for w in widths], rng):
                server.compute = decoders[w].compute
                unit_windows(rec, server, stream, e["segment_seconds"], op, False, width=w, round=r, group="pilot", tier=tier_name,
                             rows=rows_n, slots=slots)
            tier.close()
        reference(rec, cfg, "end")
        rec.idle(3)
        rec.close()
        rows.append({"seed": seed, "instrument": rec.instrument, "gate": gate(rec.rows, cfg, rec.measured), "rows": rec.rows})
        print(f"pilot seed {seed}: cv={rows[-1]['gate']['reference_cv']:.3f} foreign={rows[-1]['gate']['median_foreign_cores']:.2f}", flush=True)
        dump(path or RESULTS / "raw" / "pilot" / "pilot.json", {**info, "seeds": rows})
    return path or RESULTS / "raw" / "pilot" / "pilot.json"
