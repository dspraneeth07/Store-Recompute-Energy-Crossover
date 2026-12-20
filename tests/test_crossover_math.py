import math

import numpy as np
import pytest

from cachecross import crossover_model as cm


def test_threshold_equates_the_two_policies():
    for e_c, e_w, e_r in ((10.0, 2.0, 1.0), (5.0, 4.0, 3.0), (2.0, 2.0, 1.9)):
        h = cm.threshold(e_c, e_w, e_r)
        assert cm.store_cost(h, e_c, e_w, e_r) == pytest.approx(e_c)
        assert cm.gap(h - 0.01, e_c, e_w, e_r) > 0 > cm.gap(h + 0.01, e_c, e_w, e_r)


def test_regimes_and_invalid_probabilities():
    assert cm.regime(10, 2, 1) == "INTERIOR"
    assert cm.regime(1, 2, 3) == "NEVER_STORE" and cm.threshold(1, 2, 2.5) > 1  # reading costs more than computing
    assert cm.regime(1, 2, 4) == "NEVER_STORE" and cm.threshold(1, 2, 4) < 0  # negative denominator, still never store
    assert cm.predicted_position(1, 2, 4) == 1.0  # so a negative h* must not be read as "always store"
    assert cm.regime(10, 0, 1) == "ALWAYS_STORE" and cm.predicted_position(10, 0, 1) == 0.0
    assert math.isnan(cm.threshold(1, 1, 2)) and cm.regime(1, 1, 2) == "NEVER_STORE"  # zero denominator
    assert cm.regime(2, 0, 2) == "UNDEFINED"
    assert math.isnan(cm.predicted_position(float("nan"), 1, 1))


def test_threshold_is_unchanged_by_a_common_factor():
    """A constant assumed power times time therefore tests a time model, never an energy model."""
    assert cm.threshold(3, 2, 1) == pytest.approx(cm.threshold(3 * 65, 2 * 65, 1 * 65))


def test_reuse_and_finite_horizon_forms_agree_with_the_threshold():
    e = (10.0, 3.0, 1.0)
    m, n, h = cm.break_even_reuses(*e), cm.break_even_requests(*e), cm.threshold(*e)
    assert h == pytest.approx(m / (1 + m)) and n == pytest.approx(1 / (1 - h))
    assert cm.finite_store_total(n, *e) == pytest.approx(n * e[0])
    assert cm.break_even_reuses(1, 2, 1) == math.inf
    # the first compute and write are counted once: one request stored costs exactly one miss
    assert cm.finite_store_total(1, *e) == e[0] + e[1]


def test_retention_moves_the_threshold_up():
    assert cm.threshold(10, 2, 1, rho=1) > cm.threshold(10, 2, 1)


def test_uncertainty_matches_simulation():
    g = np.random.default_rng(0)
    c, w, r = (g.normal(m, 0.05, 200000) for m in (10.0, 4.0, 1.0))
    assert cm.relative_uncertainty(10, 4, 1, 0.05, 0.05, 0.05) == pytest.approx(np.std(w / (c + w - r)), rel=0.02)


def test_decreasing_fit():
    assert cm.decreasing_fit(np.array([3.0, 1.0, 2.0, 0.0])).tolist() == [3.0, 1.5, 1.5, 0.0]


def test_observed_crossover_states():
    x = np.linspace(0, 1, 11)
    assert cm.observed_crossover(x, 0.35 - x)["h"] == pytest.approx(0.35)
    assert cm.observed_crossover(x, 2 - x)["state"] == "NEVER_PAYS"
    assert cm.observed_crossover(x, -1 - x)["state"] == "ALWAYS_PAYS"
    noisy = cm.observed_crossover([0, 0.25, 0.5, 0.75, 1], [1, -0.1, 0.3, -0.5, -1])
    assert noisy["raw_count"] == 2 and 0.25 <= noisy["h"] <= 0.75


def test_missing_crossings_are_charged_not_dropped():
    never = cm.observed_crossover([0, 1], [2, 1])
    assert cm.threshold_error(0.3, never) == pytest.approx(0.7)
    assert cm.threshold_error(1.0, never) == 0.0
    assert cm.threshold_error(float("nan"), never) == 1.0
