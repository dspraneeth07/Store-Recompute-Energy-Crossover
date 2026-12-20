"""Energy windows and session gates. Energy comes only from the shared, validated ledger (CPU package RAPL); time is never
converted into joules. When no sensor passes validation, energy fields are None and only resource costs are reported."""
from __future__ import annotations

import os
import sys
import time
from contextlib import contextmanager
from typing import Any, Callable

import numpy as np
import psutil

from . import _paths  # noqa: F401

BROWSERS = ("chrome.exe", "msedge.exe", "firefox.exe", "chrome", "firefox", "msedge")


def prepare_process() -> dict[str, Any]:
    """One performance core, high priority. Returns what was applied."""
    from shared import energy_ledger  # noqa: F401  (puts jouleledger on the path)
    from jouleledger.hardware import on_ac_power, performance_cores

    os.environ["CUDA_VISIBLE_DEVICES"] = "-1"
    import torch

    torch.set_num_threads(1)
    process, cores = psutil.Process(), performance_cores()
    applied: dict[str, Any] = {"performance_cores": cores, "ac_power": on_ac_power()}
    if hasattr(process, "cpu_affinity"):
        process.cpu_affinity([cores[-1]])
        applied["pinned_to"] = cores[-1]
    if sys.platform == "win32":
        process.nice(psutil.HIGH_PRIORITY_CLASS)
        applied["priority"] = "high"
    return applied


def running_browsers() -> list[str]:
    return sorted({p.info["name"] for p in psutil.process_iter(["name"]) if (p.info["name"] or "").lower() in BROWSERS})


def wait_for_quiet(cpu_percent: float, cooldown: float, max_wait: float) -> dict[str, Any]:
    t0 = time.time()
    while time.time() - t0 < max_wait:
        browsers, load = running_browsers(), psutil.cpu_percent(interval=10)
        if load < cpu_percent and not browsers:
            time.sleep(cooldown)
            return {"waited_seconds": time.time() - t0, "load_percent_at_start": load}
        print(f"waiting for a quiet machine: browsers={browsers} load={load:.0f}%", flush=True)
        time.sleep(20)
    raise RuntimeError("the machine did not become quiet")


@contextmanager
def unpinned(threads: int):
    """Let the process use every core and `threads` PyTorch threads, then restore its pinning and thread count."""
    import torch

    process = psutil.Process()
    cores = process.cpu_affinity() if hasattr(process, "cpu_affinity") else None
    before = torch.get_num_threads()
    if cores is not None:
        process.cpu_affinity(list(range(psutil.cpu_count())))
    torch.set_num_threads(min(threads, psutil.cpu_count(logical=False) or 1))
    try:
        yield
    finally:
        torch.set_num_threads(before)
        if cores is not None:
            process.cpu_affinity(cores)


def _validated_meter(attempts: int = 4):
    """Open and validate the sensor on several cores, so the load step is large enough to judge the sensor rather than the
    quietness of the machine. Every refused attempt is kept in the report."""
    from shared.energy_ledger import open_meter

    refused = []
    with unpinned(8):
        for _ in range(attempts):
            meter, report = open_meter()
            if report.valid or report.sensor is None:
                break
            refused.append(report.reasons)
            time.sleep(10)
    return meter, {**report.to_dict(), "refused_attempts": refused}


class Recorder:
    """Measures windows and keeps every row, including rows that turn out to be useless."""

    def __init__(self, require_energy: bool) -> None:
        self.meter, self.instrument = _validated_meter()
        from shared.energy_ledger import MEASURED_TAGS

        self.source_tag = self.meter.source_tag
        self.measured = self.source_tag in MEASURED_TAGS
        if require_energy and not self.measured:
            raise RuntimeError("no validated CPU energy counter: " + "; ".join(self.instrument["reasons"]))
        self.process = psutil.Process()
        self.rows: list[dict[str, Any]] = []
        self.t0 = time.perf_counter()

    def window(self, fn: Callable[[], Any], seconds: float, **meta: Any) -> dict[str, Any]:
        io0, start = self.process.io_counters(), time.perf_counter()
        w = self.meter.measure(fn, seconds)
        io1 = self.process.io_counters()
        row = {**meta, "t": 0.5 * (start + time.perf_counter()) - self.t0, "wall_s": w.wall_s, "cpu_s": w.cpu_s,
               "calls": w.calls, "energy_j": w.energy_total_j, "foreign_cores": w.foreign_cores,
               "io_read_bytes": io1.read_bytes - io0.read_bytes, "io_write_bytes": io1.write_bytes - io0.write_bytes}
        self.rows.append(row)
        return row

    def idle(self, seconds: float, **meta: Any) -> dict[str, Any]:
        time.sleep(0.1)
        return self.window(lambda: time.sleep(0.02), seconds, kind="idle", **meta)

    def close(self) -> None:
        if self.meter.backend is not None:
            self.meter.backend.close()


ESTIMATOR = "corrected"


def idle_model(rows: list[dict[str, Any]]) -> tuple[float, float]:
    """(floor in W, W per busy foreign core): a straight line through the idle segments of one block."""
    idle = [r for r in rows if r["kind"] == "idle"]
    f, p = np.array([r["foreign_cores"] for r in idle]), np.array([r["energy_j"] / r["wall_s"] for r in idle])
    if len(idle) < 10 or np.ptp(f) == 0:
        return float(np.median(p)), 0.0
    slope, floor = np.polyfit(f, p, 1)
    return (float(floor), float(slope)) if slope > 0 else (float(np.median(p)), 0.0)


def net_energy(rows: list[dict[str, Any]], estimator: str | None = None) -> Callable[[dict], float]:
    """Net joules of a window, never clipped at zero.

    corrected: subtract the idle floor and the power of other programs, which is proportional to the CPU time they used
               during the window; both coefficients come from the idle segments of the same block.
    median:    subtract the median idle power only (the uncorrected sensitivity analysis).
    """
    if (estimator or ESTIMATOR) == "corrected":
        floor, slope = idle_model(rows)
        return lambda r: r["energy_j"] - (floor + slope * r["foreign_cores"]) * r["wall_s"]
    p = float(np.median([r["energy_j"] / r["wall_s"] for r in rows if r["kind"] == "idle"]))
    return lambda r: r["energy_j"] - p * r["wall_s"]


def combine(segments: list[tuple[float, float, int]], estimator: str | None = None) -> float:
    """Cost per request of one condition from its segments (amount, seconds, requests): pooled amount over pooled
    requests, or, for the uncorrected analysis, median power times pooled seconds per request."""
    amount, sec, n = (np.array(x, dtype=float) for x in zip(*segments))
    if (estimator or ESTIMATOR) == "median":
        return float(np.median(amount / sec) * sec.sum() / n.sum())
    return float(amount.sum() / n.sum())
