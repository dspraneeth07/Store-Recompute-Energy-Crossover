from collections import OrderedDict

import numpy as np
import pytest

from cachecross import request_generator as rg
from cachecross.cache_policies import (CrossAdmit, CrossGate, Fifo, Lfu, Lru, Recompute, Scripted, check_outputs,
                                       clairvoyant_ops, simulate_lru)
from cachecross.computation import Codes, Decoder
from cachecross.memory_tiers import open_tier, unavailable_tiers

U = 64


@pytest.fixture(params=["ram", "page_cache", "disk"])
def setting(request):
    codes = Codes(2 * U, 8, 0)
    d = Decoder(codes, 4, 0)
    tier = open_tier(request.param, U, d.result_shape)
    yield d, tier
    tier.close()


def stream(name="zipf_0.8", n=600, seed=0):
    return rg.pattern_with_calibration(name, 10, n, U, np.random.default_rng(seed))[1].tolist()


def test_every_policy_returns_exactly_the_recomputed_result(setting):
    d, tier = setting
    keys, args = stream(), (d.compute, tier, 12, d.result_shape)
    for s in (Recompute(*args), Lru(*args), Lfu(*args), Lru(d.compute, tier, U, d.result_shape), CrossGate(*args, 0.2, 50),
              CrossAdmit(*args, [1.5, 0.3], [k % 2 for k in range(U)])):
        assert check_outputs(s, keys) == 0, s.name
        c = s.counts()
        assert c["requests"] == len(keys) and c["hits"] + c["computes"] == len(keys)
    s = Scripted(*args)
    s.load(clairvoyant_ops(keys, 12))
    assert check_outputs(s, keys) == 0 and s.hits > 0


def test_results_are_deterministic_and_size_is_independent_of_cost():
    a, b = (np.empty((8, 512), np.float32) for _ in range(2))
    Decoder(Codes(4, 8, 3), 16, 3).compute(2, a)
    Decoder(Codes(4, 8, 3), 16, 3).compute(2, b)
    assert np.array_equal(a, b) and a.any()
    assert Decoder(Codes(4, 8, 3), 4, 3).result_bytes == Decoder(Codes(4, 8, 3), 64, 3).result_bytes


def test_controlled_stream_hits_at_the_requested_rate(setting):
    d, tier = setting
    s = Fifo(d.compute, tier, U, d.result_shape)
    s.prefill()
    g = np.random.default_rng(0)
    for h in (0.0, 0.3, 1.0):
        s.reset_counts()
        s.serve(rg.controlled(h, 2000, s.slot_key, s.pointer, 2 * U, g))
        assert s.hits / s.requests == pytest.approx(h, abs=0.04)
        assert s.hits == 2000 if h == 1 else True
        assert s.hits == 0 if h == 0 else True
    assert sorted(s.where.values()) == list(range(U)) and all(s.slot_key[v] == k for k, v in s.where.items())
    assert check_outputs(s, rg.controlled(0.5, 60, s.slot_key, s.pointer, 2 * U, g)) == 0


def test_lru_matches_a_reference_and_lfu_keeps_the_frequent_key(setting):
    d, tier = setting
    keys = stream("zipf_1.2", 1500)
    s = Lru(d.compute, tier, 10, d.result_shape)
    s.serve(keys)
    ref, hits = OrderedDict(), 0
    for k in keys:
        hits += k in ref
        ref.pop(k, None)
        ref[k] = 0
        if len(ref) > 10:
            ref.popitem(last=False)
    assert s.hits == hits == simulate_lru(keys, 10)
    f = Lfu(d.compute, tier, 2, d.result_shape)
    f.serve([1, 1, 1, 2, 3, 4, 5, 1])
    assert 1 in f.where and f.hits == 3


def test_clairvoyant_never_does_worse_than_lru_and_bypasses_single_use_keys():
    keys = stream("low_locality", 3000)
    ops = clairvoyant_ops(keys, 16)
    assert sum(o >= 0 for o in ops) >= simulate_lru(keys, 16)
    assert all(o == -1 for o in clairvoyant_ops(list(range(50)), 8))


def test_gate_opens_only_above_the_threshold(setting):
    d, tier = setting
    keys = stream("uniform", 3000)
    shut = CrossGate(d.compute, tier, 16, d.result_shape, 0.6, 200)  # hit rate would be about 0.25
    shut.serve(keys)
    wide = CrossGate(d.compute, tier, 16, d.result_shape, 0.1, 200)
    wide.serve(keys)
    assert shut.writes == 0 and not shut.open and wide.open and wide.hits > 0


def test_admission_waits_for_the_break_even_number_of_requests(setting):
    d, tier = setting
    s = CrossAdmit(d.compute, tier, 8, d.result_shape, [2.5, float("inf")], [0, 1])
    s.serve([0, 0, 0])
    assert s.writes == 0
    s.serve([0])
    assert s.writes == 1  # ceil(2.5) = 3 earlier requests
    s.serve([0, 1, 1, 1, 1, 1])
    assert s.hits == 1 and s.writes == 1


def test_finite_streams_request_each_key_exactly_n_times():
    keys = rg.finite_reuse(4, 64, 5, 100, 8, np.random.default_rng(0))
    assert set(np.unique(keys, return_counts=True)[1]) == {4}


@pytest.mark.parametrize("name", ["uniform", "zipf_1.2", "high_locality"])
def test_che_approximation_tracks_lru_on_stationary_streams(name):
    keys = rg.pattern_with_calibration(name, 10, 40000, 400, np.random.default_rng(1))[1].tolist()
    assert rg.che_hit_rate(rg.popularity(name, 400), 80) == pytest.approx(simulate_lru(keys, 80) / len(keys), abs=0.02)


def test_streams_repeat_for_a_seed_and_phases_really_shift():
    for name in rg.PATTERNS:
        a, b = (rg.pattern_with_calibration(name, 100, 4000, 256, np.random.default_rng(7))[1] for _ in range(2))
        assert np.array_equal(a, b) and a.min() >= 0 and a.max() < 256
    q = np.split(rg.pattern_with_calibration("phase_shifted", 100, 4000, 256, np.random.default_rng(7))[1], 4)
    top = [np.bincount(x, minlength=256).max() / len(x) for x in q]
    assert min(top[0], top[2]) > 5 * max(top[1], top[3])


def test_gpu_memory_is_reported_as_unavailable():
    assert "gpu_ram" in unavailable_tiers()
    with pytest.raises(KeyError):
        open_tier("gpu_ram", 4, (8, 512))
