"""Writes experiment.ipynb. The notebook calls the package; it contains no second copy of the experiment."""
from pathlib import Path

import nbformat as nbf

C = []
md = lambda s: C.append(nbf.v4.new_markdown_cell(s.strip()))
code = lambda s: C.append(nbf.v4.new_code_cell(s.strip()))

md("""# CacheCross: store or recompute?

**Question.** Does a break-even hit rate computed from separately measured compute, write and read energies predict where a running cache starts to save energy?

**H8 (primary).** The mean absolute error of the predicted break-even over the diagnostic cells is at most 0.1. Nine secondary hypotheses (H8a to H8i) cover tier, access pattern, result size, additivity, finite reuse, calibration, latency, a frozen CNN and a caching policy. The protocol was frozen before any stream was measured.

**How this notebook works.** It (1) checks the mathematics, (2) runs the whole experiment at toy size on *this* machine, and (3) recomputes the published results from the saved raw measurements. A hosted runtime has no readable CPU energy counter, so step 2 reports **time only** there and never presents it as energy. The toy run supports no claim.""")
md("## 1. Environment and installation")
code("""
import os, subprocess, sys
from pathlib import Path
here = Path.cwd()
ROOT = next((p for p in (here, here.parent) if (p / "src" / "cachecross").is_dir()), None)
if ROOT is None:
    subprocess.run(["git", "clone", "--depth", "1", "https://github.com/dspraneeth07/Store-Recompute-Energy-Crossover.git"], check=True)
    ROOT = here / "Store-Recompute-Energy-Crossover"
os.chdir(ROOT)
missing = [m for m, i in (("psutil", "psutil"), ("PyYAML", "yaml"), ("scipy", "scipy"), ("matplotlib", "matplotlib"), ("torch", "torch")) if subprocess.run([sys.executable, "-c", f"import {i}"], capture_output=True).returncode]
if missing:
    subprocess.run([sys.executable, "-m", "pip", "install", "-q", *missing], check=True)
sys.path.insert(0, str(ROOT / "src"))
import cachecross._paths
import json, math, tempfile
import numpy as np
import matplotlib.pyplot as plt
from cachecross.validation import load_config, environment, check_frozen
environment()
""")
md("## 2. Reproducibility\nThe frozen protocol and configuration are hashed. This cell stops if either has changed.")
code("""
print("protocol digest:", check_frozen())
full, small = load_config("config.yaml"), load_config("config.small.yaml")
print("session 1 seeds", full["seeds"], "| session 2 seeds", load_config("config.session2.yaml")["seeds"])
""")
md("""## 3. Mathematics
$S(h)=h e_r+(1-h)(e_c+e_w)$, so storing beats recomputing above $h^*=e_w/(e_c+e_w-e_r)$ when $e_r<e_c$. One write is repaid after $m^*=e_w/(e_c-e_r)$ reuses, and a result must be requested more than $N^*=1+m^*$ times.""")
code("""
from cachecross.crossover_model import *
rng = np.random.default_rng(0)
for e_c, e_w, e_r in rng.uniform(0.01, 10, (2000, 3)):
    r, h = regime(e_c, e_w, e_r), threshold(e_c, e_w, e_r)
    if r == "INTERIOR":
        assert 0 < h < 1 and abs(gap(h, e_c, e_w, e_r)) < 1e-9
        m = break_even_reuses(e_c, e_w, e_r)
        assert math.isclose(h, m / (1 + m)) and math.isclose(break_even_requests(e_c, e_w, e_r), 1 / (1 - h))
        assert math.isclose(h, threshold(7 * e_c, 7 * e_w, 7 * e_r))      # a common factor cancels
    else:
        assert e_r >= e_c and (gap(np.linspace(0, 0.999, 50), e_c, e_w, e_r) > 0).all()
print("2000 random cases agree with the algebra")
""")
md("## 4. Calibration: is there an energy counter here?")
code("""
from cachecross.energy_measurement import Recorder
rec = Recorder(require_energy=False)
print("energy measured on this machine:", rec.measured, "| source:", rec.source_tag)
rec.close()
""")
md("## 5. Requests: a stream with an exact hit rate, and seven access patterns")
code("""
from cachecross import request_generator as rg
for name in rg.PATTERNS:
    cal, stream = rg.pattern_with_calibration(name, 20000, 20000, 1024, np.random.default_rng(1))
    from cachecross.cache_policies import simulate_lru
    p = np.bincount(cal, minlength=1024) / len(cal)
    print(f"{name:15s} LRU with 20% of the keys: hit rate {simulate_lru(stream.tolist(), 205) / 20000:.2f}, stationary model {rg.che_hit_rate(p, 205):.2f}")
""")
md("## 6. Storage tiers: what is written is read back bit for bit")
code("""
from cachecross.memory_tiers import open_tier
from cachecross.computation import Codes, Decoder, aligned
d = Decoder(Codes(64, 64, 0), 64, 0)
a, b = aligned(d.result_shape), aligned(d.result_shape)
for t in ("ram", "page_cache", "disk"):
    try:
        s = open_tier(t, 16, d.result_shape)
    except OSError as e:
        print(t, "not available on this file system:", e); continue
    d.compute(3, a); s.write(5, a); s.read(5, b); assert np.array_equal(a, b); s.close(); print(t, "ok")
""")
md("## 7. The options: always recompute, always store, LRU and LFU")
code("""
from cachecross.cache_policies import Recompute, Lru, Lfu
_, stream = rg.pattern_with_calibration("zipf_1.2", 1, 3000, 256, np.random.default_rng(2)); keys = (stream % 64).tolist()
for label, cls, cap in (("always recompute", Recompute, 16), ("store everything", Lru, 64), ("LRU", Lru, 16), ("LFU", Lfu, 16)):
    t = open_tier("ram", max(cap, 16), d.result_shape); s = cls(d.compute, t, cap, d.result_shape); s.serve(keys)
    print(f"{label:17s} hit rate {s.hits / s.requests:.2f}  writes per request {s.writes / s.requests:.2f}"); t.close()
""")
md("## 8. CacheCross: a gate and an admission rule driven by the break-even")
code("""
from cachecross.cache_policies import CrossGate, CrossAdmit
for h_star in (0.3, 0.95):
    t = open_tier("ram", 16, d.result_shape); g = CrossGate(d.compute, t, 16, d.result_shape, h_star, 200); g.serve(keys)
    print(f"gate with h* = {h_star}: hit rate {g.hits / g.requests:.2f}, writes per request {g.writes / g.requests:.2f}"); t.close()
""")
md("## 9. The experiment at toy size on this machine\nSession, analysis and report, about one minute. Synthetic decoders, sizes, patterns, policies and, if the data are present, the frozen CNN.")
code("""
from cachecross.smoke import run_smoke
toy = run_smoke(small, Path(tempfile.mkdtemp()))
assert toy["metrics"]["verdict"] is None      # a toy run never carries a verdict
cur = toy["analysis"]["currency"]
for k, c in toy["analysis"]["cells"].items():
    print(f"{k:18s} {cur}: predicted {c[cur]['h_pred']['mean']:.2f}  observed {c[cur]['h_obs']['mean']:.2f}")
""")
md("## 10. Accounting: the published raw measurements\nEvery segment has its energy, time, request count and the load of other programs.")
code("""
from cachecross.analysis import analyze_session, load_blocks
cfg = load_config("config.session2.yaml")
info, blocks = load_blocks("session-2", ROOT / "results" / "raw")
print(len(blocks), "blocks,", sum(len(b["rows"]) for b in blocks), "rows, source", info["source_tag"])
[(b["seed"], b["valid"], round(b["reference_cv"], 3)) for b in blocks]
""")
md("## 11. Crossover estimation and statistics\nThe frozen analysis, run again from the raw files: seed bootstrap with 10,000 resamples.")
code("""
res = analyze_session(cfg, "session-2", ROOT / "results" / "raw")
h8 = res["verdicts"]["H8"]
print(h8["verdict"], "|", h8["outcome"], "|", {k: round(v, 3) for k, v in h8["error"].items()})
for t, c in h8["error_by_tier"].items(): print(f"  {t:11s}", {k: round(v, 3) for k, v in c.items()})
{k: v["verdict"] for k, v in res["verdicts"].items()}
""")
md("## 12. Ablations: calibration method, result size, energy against latency")
code("""
v = res["verdicts"]
print("error with single-slot unit costs:", round(v["H8f"]["hot_error"]["mean"], 3), "| with FLOP and byte coefficients:", round(res["ledger_error"]["mean"], 3))
for z in res["size"]: print(z["bytes"] // 1024, "KiB: predicted", round(z["h_pred"]["mean"], 2), "observed", round(z["h_obs"]["mean"], 2))
print("energy minus latency break-even:", {t: round(c["mean"], 3) for t, c in v["H8g"]["energy_minus_time_by_tier"].items()})
""")
md("## 13. Frozen CNN and policies")
code("""
for k, c in res["cnn"].items(): print(f"{k:20s} predicted {c['h_pred']['mean']:.2f}  observed {c['h_obs']['mean']:.2f}")
{p: f"{100 * c['mean']:+.1f}%" for p, c in res["policy_excess"].items()}      # against the better of recompute and LRU
""")
md("## 14. Figures and tables")
code("""
from cachecross import reporting
out = Path(tempfile.mkdtemp())
res["uncorrected"] = None
reporting.draw(json.loads(json.dumps(res, default=float)), None, out)
from IPython.display import Image, display
for f in sorted(out.glob("*.png"))[:6]: display(Image(str(f), width=820))
""")
md("## 15. Automated validation: do the recomputed numbers match the published ones?")
code("""
published = json.loads((ROOT / "metrics.json").read_text(encoding="utf-8"))
assert math.isclose(published["test_statistic"]["value"], h8["error"]["mean"], rel_tol=1e-9)
assert math.isclose(published["test_statistic"]["ci_high"], h8["error"]["hi"], rel_tol=1e-9)
assert published["verdict"] == h8["verdict"] and published["scientific_verdict"] == h8["outcome"]
print("published verdict and interval reproduced from the raw data")
""")
md("## 16. Export")
code("""
(out / "verdicts.json").write_text(json.dumps(res["verdicts"], indent=1, default=float), encoding="utf-8")
print("written to", out)
""")
md("""## 17. Interpretation
- The rule predicted the break-even within the registered bound on average. RAM and page cache met the bound alone; the bypassed disk did not, so the outcome is *partially validated*.
- Streams that mix hits and misses cost more than the sum of the unit costs. The true break-even is a little higher than predicted.
- On disk, saving energy and saving time need different hit rates.
- Session 1 was invalid, and its estimates had been seen before session 2 was declared (`AMENDMENT-1.md`).
- One laptop, one thread, CPU package energy only. Nothing here is a universal constant or concerns general intelligence.""")
nb = nbf.v4.new_notebook(cells=C, metadata={"kernelspec": {"name": "python3", "display_name": "Python 3", "language": "python"}, "language_info": {"name": "python"}})
for i, c in enumerate(nb.cells):
    c["id"] = f"cell-{i:02d}"
nbf.write(nb, Path(__file__).with_name("experiment.ipynb"))
print(len(C), "cells")
