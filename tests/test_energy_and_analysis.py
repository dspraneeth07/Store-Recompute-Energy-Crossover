import json

import numpy as np
import pytest

from cachecross import energy_measurement as em
from cachecross.analysis import analyze_session, bounded
from cachecross.experiment_runner import gate
from cachecross.simulate import dry_run, write_session
from cachecross.validation import load_config, validate_config


def rows_with_bursts(power, n=40, seed=0):
    g = np.random.default_rng(seed)
    f = g.exponential(0.8, n)
    return [{"kind": "idle", "t": i, "wall_s": 0.5, "foreign_cores": x, "energy_j": (10 + 7 * x) * 0.5} for i, x in enumerate(f)] + [
        {"kind": "unit", "t": i, "wall_s": 0.25, "foreign_cores": x, "energy_j": (10 + 7 * x + power) * 0.25} for i, x in enumerate(g.exponential(0.8, 8))]


def test_background_correction_recovers_the_workload_power():
    rows = rows_with_bursts(20.0)
    floor, slope = em.idle_model(rows)
    assert floor == pytest.approx(10) and slope == pytest.approx(7)
    net = em.net_energy(rows)
    assert [net(r) for r in rows if r["kind"] == "unit"] == pytest.approx([5.0] * 8)


def test_net_energy_is_not_clipped_at_zero():
    net = em.net_energy(rows_with_bursts(0.0))
    assert net({"energy_j": 1.0, "wall_s": 1.0, "foreign_cores": 0.0}) < 0


def test_a_flat_or_negative_background_slope_falls_back_to_the_median():
    rows = [{"kind": "idle", "wall_s": 1.0, "foreign_cores": f, "energy_j": 12 - f} for f in np.linspace(0, 2, 20)]
    assert em.idle_model(rows)[1] == 0.0


def test_no_sensor_means_no_joules(monkeypatch):
    class Meterless:
        source_tag, backend = "NOT_MEASURED", None
    monkeypatch.setattr(em, "_validated_meter", lambda: (Meterless(), {"reasons": ["none"]}))
    assert em.Recorder(require_energy=False).measured is False
    with pytest.raises(RuntimeError):
        em.Recorder(require_energy=True)


def test_gate_rejects_unstable_busy_or_wrong_blocks():
    cfg = load_config()
    ref = lambda e: {"kind": "reference", "energy_j": e, "calls": 1, "wall_s": 1}
    work = lambda f: {"kind": "unit", "foreign_cores": f}
    check = lambda m: {"kind": "check", "mismatches": m}
    good = [ref(1.0), ref(1.02), work(0.5), check(0)]
    assert gate(good, cfg, True)["valid"]
    assert not gate([ref(1.0), ref(1.5), work(0.5), check(0)], cfg, True)["valid"]
    assert not gate([ref(1.0), ref(1.02), work(3.0), check(0)], cfg, True)["valid"]
    assert not gate([ref(1.0), ref(1.02), work(0.5), check(1)], cfg, True)["valid"]


def test_decision_rule():
    assert [bounded({"lo": a, "hi": b}, 0.1) for a, b in ((0, 0.1), (0.05, 0.2), (0.11, 0.2))] == ["supported", "ambiguous", "refuted"]


@pytest.fixture(scope="module")
def quick():
    cfg = load_config()
    cfg["analysis"]["bootstrap"] = 200
    cfg["energy"]["rounds"] = 4
    cfg["seeds"] = [0, 1, 2, 3, 4]
    return cfg


def test_analysis_returns_the_planted_verdicts(quick, tmp_path):
    out = dry_run(quick, tmp_path)
    assert all(v["pass"] for v in out.values()), json.dumps(out, indent=1)


def test_invalid_session_cannot_support_anything(quick, tmp_path):
    write_session(quick, tmp_path / "s")
    for f in sorted((tmp_path / "s").glob("block*.json"))[:2]:
        b = json.loads(f.read_text(encoding="utf-8"))
        f.write_text(json.dumps({**b, "valid": False}), encoding="utf-8")
    r = analyze_session(quick, "s", tmp_path)
    assert not r["session_valid"] and r["verdicts"]["H8"]["outcome"] == "not identifiable"
    assert {v["verdict"] for v in r["verdicts"].values()} == {"ambiguous"}


def test_configuration_errors_are_caught():
    cfg = load_config()
    for key, value in (("seeds", [0, 100]), ("hit_rates", [0.0, 0.5]), ("seeds", [1, 1])):
        with pytest.raises(ValueError):
            validate_config({**cfg, key: value})
