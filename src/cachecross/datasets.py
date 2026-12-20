"""CIFAR-10 images and the frozen CNN. The network is trained once, before any measurement, and never changes again."""
from __future__ import annotations

import hashlib
import pickle
import tarfile
import urllib.request
from pathlib import Path

import numpy as np

from ._paths import DATA_CACHES, EXPERIMENT_ROOT, SCRATCH

URL = "https://www.cs.toronto.edu/~kriz/cifar-10-python.tar.gz"
MD5 = "c58f30108f718f92721af3b95e74349a"
WEIGHTS = EXPERIMENT_ROOT / "data" / "cnn_weights.npz"


def available() -> bool:
    """The frozen weights and a local copy of CIFAR-10 are both present."""
    return WEIGHTS.exists() and any((c / "cifar-10").exists() for c in DATA_CACHES)


def cifar10(train: bool = False) -> dict[str, np.ndarray]:
    root = next((c / "cifar-10" for c in DATA_CACHES if (c / "cifar-10").exists() and any((c / "cifar-10").rglob("test_batch"))), None)
    if root is None:
        root = SCRATCH / "cifar-10"
        root.mkdir(parents=True, exist_ok=True)
        archive = root / "cifar-10-python.tar.gz"
        urllib.request.urlretrieve(URL, archive)
        if hashlib.md5(archive.read_bytes()).hexdigest() != MD5:
            raise RuntimeError("CIFAR-10 checksum mismatch")
        with tarfile.open(archive) as t:
            t.extractall(root, filter="data")

    def load(name: str):
        with open(next(root.rglob(name)), "rb") as f:
            d = pickle.load(f, encoding="bytes")
        x = d[b"data"].reshape(-1, 3, 32, 32).astype(np.float32) / 255.0
        return (x - 0.4734) / 0.2516, np.array(d[b"labels"])

    x, y = load("test_batch")
    out = {"x_test": x.astype(np.float32), "y_test": y}
    if train:
        parts = [load(f"data_batch_{i}") for i in range(1, 6)]
        out["x_train"] = np.concatenate([a for a, _ in parts]).astype(np.float32)
        out["y_train"] = np.concatenate([b for _, b in parts])
    return out


def train_cnn(cfg: dict, path: Path = WEIGHTS) -> dict:
    import torch
    import torch.nn.functional as F

    from .computation import build_cnn

    c, d = cfg["cnn"]["train"], cifar10(train=True)
    torch.manual_seed(c["seed"])
    net = build_cnn()
    x, y = torch.from_numpy(d["x_train"]), torch.from_numpy(d["y_train"])
    opt = torch.optim.Adam(net.parameters(), lr=c["lr"])
    steps = c["epochs"] * (len(x) // c["batch"])
    sched = torch.optim.lr_scheduler.OneCycleLR(opt, c["lr"], total_steps=steps)
    g, done = torch.Generator().manual_seed(c["seed"]), 0
    while done < steps:
        for idx in torch.randperm(len(x), generator=g).split(c["batch"]):
            if done == steps or len(idx) < c["batch"]:
                break
            xb = x[idx].flip(3) if done % 2 else x[idx]
            opt.zero_grad()
            F.cross_entropy(net(xb), y[idx]).backward()
            opt.step()
            sched.step()
            done += 1
    net.eval()
    with torch.no_grad():
        acc = float((net(torch.from_numpy(d["x_test"])).argmax(1).numpy() == d["y_test"]).mean())
    path.parent.mkdir(parents=True, exist_ok=True)
    np.savez_compressed(path, test_accuracy=acc, **{k: v.numpy() for k, v in net.state_dict().items()})
    return {"test_accuracy": acc, "steps": steps, "parameters": sum(p.numel() for p in net.parameters())}


def load_cnn() -> tuple[dict, np.ndarray]:
    if not WEIGHTS.exists():
        raise FileNotFoundError("run `python -m cachecross.cli train-cnn` first")
    with np.load(WEIGHTS) as z:
        state = {k: z[k] for k in z.files if k != "test_accuracy"}
    return state, cifar10()["x_test"]
