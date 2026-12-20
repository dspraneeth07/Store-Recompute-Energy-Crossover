"""Command line.

    python -m cachecross.cli train-cnn          train and freeze the CNN (once, before any measurement)
    python -m cachecross.cli pilot              unit-cost pilot on its own seeds; no request stream
    python -m cachecross.cli session            the measured session (refuses to start unless the protocol is frozen)
    python -m cachecross.cli analyze            every estimate, interval and verdict from the raw windows
    python -m cachecross.cli report             metrics.json, tables and figures from the analysis
    python -m cachecross.cli smoke --out DIR    the whole path at toy size; supports no claim
    python -m cachecross.cli telemetry          which energy sensor this machine offers
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path

from . import _paths  # noqa: F401  (sets thread limits before NumPy loads)


def main() -> None:
    ap = argparse.ArgumentParser(prog="cachecross", description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("command", choices=["train-cnn", "pilot", "session", "analyze", "report", "smoke", "telemetry", "hash"])
    ap.add_argument("--config", default=None)
    ap.add_argument("--name", default="session-1")
    ap.add_argument("--out", default=None)
    a = ap.parse_args()
    from .validation import load_config, preregistration_hash, source_digest

    cfg = load_config(a.config or ("config.small.yaml" if a.command == "smoke" else "config.yaml"))
    if a.command == "hash":
        print(preregistration_hash(), source_digest())
    elif a.command == "telemetry":
        from .energy_measurement import Recorder

        r = Recorder(require_energy=False)
        print(json.dumps({"source_tag": r.source_tag, "measured": r.measured, **r.instrument}, indent=1, default=str))
        r.close()
    elif a.command == "train-cnn":
        from .datasets import train_cnn

        print(train_cnn(cfg))
    elif a.command == "pilot":
        from .experiment_runner import run_pilot

        print(run_pilot(cfg))
    elif a.command == "session":
        from .experiment_runner import run_session

        print(run_session(cfg, a.name))
    elif a.command == "analyze":
        from .analysis import analyze

        print(json.dumps({k: {q: v[q] for q in ("verdict", "outcome", "error") if q in v} for k, v in analyze(cfg, a.name)["verdicts"].items()}, indent=1))
    elif a.command == "report":
        from .reporting import report

        report(cfg)
    else:
        from .smoke import run_smoke

        run_smoke(cfg, Path(a.out) if a.out else None)


if __name__ == "__main__":
    main()
