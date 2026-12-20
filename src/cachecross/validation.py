"""Configuration checks, the preregistration gate, and the environment record."""
from __future__ import annotations

import hashlib
import os
import platform
from pathlib import Path

import yaml

from ._paths import EXPERIMENT_ROOT


def load_config(path: str | Path = "config.yaml") -> dict:
    p = Path(path)
    if not p.is_absolute():
        p = EXPERIMENT_ROOT / p
    cfg = yaml.safe_load(p.read_text(encoding="utf-8"))
    validate_config(cfg)
    return cfg


def validate_config(cfg: dict) -> None:
    for key in ("seeds", "tiers", "workload", "operating_points", "hit_rates", "patterns", "policies", "finite",
                "size_ablation", "cnn", "energy", "analysis", "pilot"):
        if key not in cfg:
            raise ValueError(f"config is missing '{key}'")
    h = cfg["hit_rates"]
    if h[0] != 0.0 or h[-1] != 1.0 or h != sorted(set(h)):
        raise ValueError("hit rates must rise from 0 to 1 without repeats")
    if set(cfg["seeds"]) & set(cfg["pilot"]["seeds"]):
        raise ValueError("pilot seeds must not be session seeds")
    if len(set(cfg["seeds"])) != len(cfg["seeds"]):
        raise ValueError("repeated seeds")
    slots = cfg["workload"]["slots"]
    if max([cfg["patterns"]["universe"]] + [t["universe"] for t in cfg["policies"]["tiers"].values()]) > slots:
        raise ValueError("a universe may not exceed the number of slots, or 'store everything' would not fit")


def _lf(path: Path) -> str:
    return path.read_text(encoding="utf-8").replace("\r\n", "\n")


def preregistration_hash(root: Path = EXPERIMENT_ROOT) -> str:
    """sha256 of the frozen block of PREREGISTRATION.md, a separator and config.yaml."""
    block = _lf(root / "PREREGISTRATION.md").split("<!-- FROZEN:BEGIN -->")[1].split("<!-- FROZEN:END -->")[0]
    return hashlib.sha256((block + "\n---\n" + _lf(root / "config.yaml")).encode()).hexdigest()


def check_frozen(root: Path = EXPERIMENT_ROOT) -> str:
    entry = yaml.safe_load((root / "metadata.yaml").read_text(encoding="utf-8")).get("preregistration") or {}
    actual = preregistration_hash(root)
    if entry.get("sha256") != actual:
        raise SystemExit(f"preregistration not frozen or changed: recorded {entry.get('sha256')}, actual {actual}")
    return actual


def source_digest(root: Path = EXPERIMENT_ROOT, package: str = "cachecross") -> str:
    """sha256 over the package (relative path, zero byte, LF-normalised text, zero byte), sorted by path."""
    h = hashlib.sha256()
    base = root / "src" / package
    for f in sorted(base.rglob("*.py"), key=lambda p: p.relative_to(base).as_posix()):
        h.update(f.relative_to(base).as_posix().encode() + b"\0" + _lf(f).encode() + b"\0")
    return h.hexdigest()


def environment() -> dict:
    import numpy as np
    import psutil

    return {"python": platform.python_version(), "numpy": np.__version__, "platform": platform.platform(),
            "processor": platform.processor(), "logical_cpus": os.cpu_count(), "physical_cores": psutil.cpu_count(logical=False),
            "memory_bytes": psutil.virtual_memory().total, "source_sha256": source_digest()}
