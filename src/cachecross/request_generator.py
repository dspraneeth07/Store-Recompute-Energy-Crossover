"""Request streams. Every stream is a function of its seed.

Controlled streams fix the hit rate of a FIFO cache exactly in expectation: with probability h the next request is a key
drawn uniformly from the keys now in the cache, otherwise it is the next key of a cycle twice as long as the cache, which
FIFO order guarantees is absent. The cache performs a real lookup; nothing is simulated.

Pattern streams draw from a fixed universe with no control over hits; the hit rate is then an outcome and is recorded.
"""
from __future__ import annotations

import numpy as np

PATTERNS = ("uniform", "zipf_0.8", "zipf_1.2", "high_locality", "low_locality", "clustered", "phase_shifted")
STATIONARY = ("uniform", "zipf_0.8", "zipf_1.2", "high_locality", "low_locality")


def controlled(h: float, n: int, slot_key: list[int], pointer: int, universe: int, rng: np.random.Generator) -> list[int]:
    """n requests against a full FIFO cache whose slots hold slot_key and whose next victim is `pointer`."""
    slots = len(slot_key)
    cells = list(slot_key)
    nxt = (cells[pointer - 1] + 1) % universe
    hit = (rng.random(n) < h).tolist()
    pick = rng.integers(0, slots, n).tolist()
    out = [0] * n
    for t in range(n):
        if hit[t]:
            out[t] = cells[pick[t]]
        else:
            out[t] = cells[pointer] = nxt
            pointer = pointer + 1 if pointer + 1 < slots else 0
            nxt = nxt + 1 if nxt + 1 < universe else 0
    return out


def finite_reuse(requests_per_key: int, n: int, first_key: int, universe: int, active: int, rng: np.random.Generator) -> list[int]:
    """Every key is requested exactly `requests_per_key` times and then never again; `active` keys are interleaved."""
    keys = (first_key + np.arange(-(-n // requests_per_key))) % universe
    groups = [keys[i:i + active] for i in range(0, len(keys), active)]
    return np.concatenate([rng.permutation(np.repeat(g, requests_per_key)) for g in groups])[:n].tolist()


def _zipf(universe: int, s: float) -> np.ndarray:
    p = 1.0 / np.arange(1, universe + 1) ** s
    return p / p.sum()


def _draw(p: np.ndarray, n: int, perm: np.ndarray, rng: np.random.Generator) -> np.ndarray:
    return perm[np.minimum(np.searchsorted(np.cumsum(p), rng.random(n)), len(p) - 1)]


def popularity(name: str, universe: int) -> np.ndarray:
    if name == "uniform":
        return np.full(universe, 1.0 / universe)
    if name.startswith("zipf_"):
        return _zipf(universe, float(name[5:]))
    share, keys = {"high_locality": (0.9, 0.05), "low_locality": (0.6, 0.4)}[name]
    hot = max(1, int(round(keys * universe)))
    return np.concatenate([np.full(hot, share / hot), np.full(universe - hot, (1 - share) / (universe - hot))])


def pattern_with_calibration(name: str, n_calibration: int, n: int, universe: int,
                             rng: np.random.Generator) -> tuple[np.ndarray, np.ndarray]:
    """(calibration requests, stream). Both follow the same law, except that the phase-shifted stream is calibrated in its
    first phase only: that is the situation of a controller tuned before the workload changes."""
    perm = rng.permutation(universe)
    if name == "clustered":  # bursts: a window of 2% of the keys serves all requests, then the window jumps
        width = max(2, universe // 50)
        burst = 8 * width

        def draw(m: int) -> np.ndarray:
            parts = [perm[(rng.integers(0, width, burst) + rng.integers(universe)) % universe] for _ in range(-(-m // burst))]
            return np.concatenate(parts)[:m]
        return draw(n_calibration), draw(n)
    if name == "phase_shifted":  # concentrated, flat, concentrated on other keys, flat
        hot, flat = _zipf(universe, 1.2), np.full(universe, 1.0 / universe)
        size = np.diff(np.linspace(0, n, 5).astype(int))
        stream = [_draw(hot, size[0], perm, rng), _draw(flat, size[1], perm, rng),
                  _draw(hot, size[2], rng.permutation(universe), rng), _draw(flat, size[3], perm, rng)]
        return _draw(hot, n_calibration, perm, rng), np.concatenate(stream)
    p = popularity(name, universe)
    return _draw(p, n_calibration, perm, rng), _draw(p, n, perm, rng)


def che_hit_rate(p: np.ndarray, capacity: int) -> float:
    """Hit rate of an LRU cache under independent requests with probabilities p (Che approximation)."""
    p = p[p > 0]
    if capacity >= len(p):
        return 1.0
    if capacity <= 0:
        return 0.0
    lo, hi = 0.0, 1.0
    while (1 - np.exp(-p * hi)).sum() < capacity:
        hi *= 2
    for _ in range(80):
        mid = 0.5 * (lo + hi)
        lo, hi = (mid, hi) if (1 - np.exp(-p * mid)).sum() < capacity else (lo, mid)
    return float((p * (1 - np.exp(-p * hi))).sum())
