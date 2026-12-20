"""The computations whose results are stored or recomputed.

Decoder. Key k owns a small frozen code X_k (rows x 16). Its result is Y_k = relu(X_k A) B with frozen A (16 x m) and
B (m x 512): a compact code expanded into a large feature block. m, the hidden width, sets the cost almost linearly and
leaves the size of the result unchanged. Everything is float32, single-threaded and bit-for-bit repeatable.
"""
from __future__ import annotations

import mmap

import numpy as np

CODE = 16
COLS = 512


def aligned(shape, dtype=np.float32) -> np.ndarray:
    """A page-aligned array, which unbuffered disk I/O requires."""
    n = int(np.prod(shape)) * np.dtype(dtype).itemsize
    return np.frombuffer(mmap.mmap(-1, max(n, mmap.PAGESIZE)), dtype=np.uint8, count=n).view(dtype).reshape(shape)


class Codes:
    """The frozen codes of every key in the universe."""

    def __init__(self, keys: int, rows: int, seed: int) -> None:
        self.keys, self.rows = keys, rows
        self.table = np.random.default_rng([seed, 1, rows]).standard_normal((keys, rows, CODE), dtype=np.float32)
        self.views = list(self.table)


class Decoder:
    def __init__(self, codes: Codes, width: int, seed: int) -> None:
        g = np.random.default_rng([seed, 2, width])
        self.codes, self.width = codes, width
        self.a = (g.standard_normal((CODE, width), dtype=np.float32) / np.sqrt(CODE)).astype(np.float32)
        self.b = (g.standard_normal((width, COLS), dtype=np.float32) / np.sqrt(width)).astype(np.float32)
        hidden = np.empty((codes.rows, width), np.float32)
        views, a, b, matmul, maximum = codes.views, self.a, self.b, np.matmul, np.maximum

        def compute(key: int, out: np.ndarray) -> None:
            matmul(views[key], a, out=hidden)
            maximum(hidden, 0.0, out=hidden)
            matmul(hidden, b, out=out)

        self.compute = compute
        self.result_shape = (codes.rows, COLS)
        self.result_bytes = codes.rows * COLS * 4
        self.flops = 2 * codes.rows * width * (CODE + COLS)


class FrozenCnn:
    """A small CIFAR-10 CNN whose weights are frozen. A key is an image; a result is the activation at one cut point."""

    CUTS = {"shallow": 1, "deep": 3}

    def __init__(self, state: dict, images: np.ndarray, cut: str) -> None:
        import torch

        self.net = build_cnn()
        self.net.load_state_dict({k: torch.from_numpy(np.array(v)) for k, v in state.items()})
        self.net.eval()
        front = self.net[: 3 * self.CUTS[cut]]
        self.rest = self.net[3 * self.CUTS[cut]:]
        self.images = torch.from_numpy(images)
        views = list(self.images.split(1))
        with torch.no_grad():
            y = front(views[0])
        self.result_shape = tuple(y.shape)
        self.result_bytes = y.numel() * 4
        from_numpy, no_grad = torch.from_numpy, torch.no_grad

        def compute(key: int, out: np.ndarray) -> None:
            with no_grad():
                from_numpy(out).copy_(front(views[key]))

        self.compute = compute
        self.flops = None

    def logits(self, feature: np.ndarray) -> np.ndarray:
        import torch

        with torch.no_grad():
            return self.rest(torch.from_numpy(np.array(feature))).numpy()


def build_cnn():
    import torch.nn as nn

    def block(i, o):
        return [nn.Conv2d(i, o, 3, padding=1), nn.ReLU(), nn.MaxPool2d(2)]

    return nn.Sequential(*block(3, 32), *block(32, 64), *block(64, 64), nn.Flatten(), nn.Linear(64 * 16, 10))
