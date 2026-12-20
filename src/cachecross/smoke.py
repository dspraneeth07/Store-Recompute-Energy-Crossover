"""The whole path at toy size, in a temporary folder: session, analysis and report. It checks code and supports no claim."""
from __future__ import annotations

import tempfile
from pathlib import Path

from . import datasets


def run_smoke(cfg: dict, out: Path | None = None) -> dict:
    from .analysis import analyze
    from .experiment_runner import run_session

    root = Path(out) if out else Path(tempfile.mkdtemp(prefix="cachecross-smoke-"))
    groups = ("primary", "size", "cnn") if datasets.available() else ("primary", "size")
    run_session(cfg, "smoke", enforce=False, groups=groups, root=root)
    res = analyze(cfg, "smoke", root, root / "processed")
    from .reporting import report

    metrics = report(cfg, root / "processed", root, simulated_or_smoke=True)
    print(f"smoke run finished in {root}; mode {metrics['mode']}, verdict {metrics['verdict']}, energy label {metrics['energy_label']}")
    return {"root": root, "analysis": res, "metrics": metrics}
