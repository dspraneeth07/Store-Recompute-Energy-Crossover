"""The reported numbers come from the saved analysis, and the post hoc counts are what they say."""
import json
from pathlib import Path

from cachecross import reporting

ROOT = Path(__file__).resolve().parents[1]
A = json.loads((ROOT / "results/processed/session-2/analysis.json").read_text(encoding="utf-8"))
OLD = json.loads((ROOT / "results/processed/session-1/analysis.json").read_text(encoding="utf-8"))
M = json.loads((ROOT / "metrics.json").read_text(encoding="utf-8"))


def test_metrics_match_the_analysis():
    e = A["verdicts"]["H8"]["error"]
    assert [M["test_statistic"][k] for k in ("value", "ci_low", "ci_high")] == [e["mean"], e["lo"], e["hi"]]
    assert M["verdict"] == A["verdicts"]["H8"]["verdict"] and M["scientific_verdict"] == A["verdicts"]["H8"]["outcome"]


def test_the_invalid_session_gives_no_verdict():
    assert not OLD["session_valid"] and OLD["verdicts"]["H8"]["outcome"] == "not identifiable"
    assert {v["verdict"] for v in OLD["verdicts"].values()} == {"ambiguous"}


def test_choices_counts_both_kinds_of_error():
    curve = {"h": [0.0, 0.4, 0.6, 1.0], "cost": [2.0, 0.9, 1.1, 0.5], "recompute": 1.0}
    assert reporting.choices(curve, 0.5) == (2, 4)


def test_schema_keys_are_present():
    for k in ("experiment_id", "experiment_name", "execution_status", "measurement_mode", "hardware", "software_environment", "hypotheses", "tiers",
              "predicted_crossover", "observed_crossover", "prediction_error", "per_tier_costs", "access_pattern_results", "result_size_ablation",
              "seed_level_statistics", "confidence_intervals", "baseline_comparisons", "energy_accounting", "resource_accounting", "limitations",
              "deviations", "scientific_verdict"):
        assert M[k] is not None, k
