"""Figures, metrics.json and the cost table, all read from the saved analysis. Nothing is measured or decided here.

Added after the protocol was frozen. It only formats what `analysis.py` wrote, and computes three post hoc
descriptions that are labelled as such: the share of correct store/recompute choices, the cost of streams relative
to the sum of their parts, and the same share for the access patterns.
"""
from __future__ import annotations

import csv
import json
import math
from pathlib import Path
from typing import Any

import numpy as np

from ._paths import EXPERIMENT_ROOT, RESULTS
from .validation import environment, preregistration_hash, source_digest

SESSION = "session-2"                 # the session that gives the verdicts (AMENDMENT-1.md)
EARLIER = "session-1"                 # invalid, descriptive only
TIERS = ("ram", "page_cache", "disk")
POINTS = ("low", "mid", "high")
NAME = {"ram": "RAM", "page_cache": "page cache", "disk": "disk"}
COLOR = {"ram": "#0072B2", "page_cache": "#D55E00", "disk": "#009E73"}
MARK = {"ram": "o", "page_cache": "s", "disk": "^"}
INK, MUTED, GRID, LIGHT = "#222222", "#666666", "#E4E4E4", "#B8B8B8"
PATTERN = {"uniform": "uniform", "zipf_0.8": "Zipf 0.8", "zipf_1.2": "Zipf 1.2", "high_locality": "high locality",
           "low_locality": "low locality", "clustered": "clustered", "phase_shifted": "phase-shifted"}
POLICY = {"recompute": "always recompute", "lru": "LRU", "lfu": "LFU", "cachecross_gate": "CacheCross gate",
          "cachecross_admit": "CacheCross admission", "clairvoyant": "clairvoyant"}


# ------------------------------------------------------------------------------------------------ post hoc numbers ---
def choices(curve: dict, h_pred: float) -> tuple[int, int]:
    """(correct, total) over the hit rates of one cell: the rule stores above h_pred; storing is right if it cost less."""
    right = [(h > h_pred) == (c < curve["recompute"]) for h, c in zip(curve["h"], curve["cost"])]
    return sum(right), len(right)


def post_hoc(a: dict) -> dict[str, Any]:
    out: dict[str, Any] = {"label": "post hoc, descriptive; not part of the frozen protocol"}
    per = {}
    for k, c in a["cells"].items():
        e = c["energy"]
        per[k] = choices({**e["curve"], "recompute": e["recompute"]["mean"]}, e["h_pred"]["mean"])
    out["choices_by_cell"] = per
    own = [v for k, v in per.items() if not k.endswith("shared")]
    out["choices_correct"], out["choices_total"] = sum(v[0] for v in own), sum(v[1] for v in own)
    over = {}
    for t in sorted({c["tier"] for c in a["cells"].values()}):
        rel = [np.array(c["energy"]["curve"]["cost"]) / np.array(c["energy"]["curve"]["model"]) - 1
               for k, c in a["cells"].items() if c["tier"] == t and not k.endswith("shared")]
        mixed = np.array([r[1:-1] for r in rel])
        ends = np.array([[r[0], r[-1]] for r in rel])
        over[t] = {"mixed_streams": float(mixed.mean()), "pure_streams": float(ends.mean())}
    out["stream_cost_over_model"] = over
    if a.get("patterns") and "ram/mid" in a["cells"]:
        star = a["cells"]["ram/mid"]["energy"]["h_pred"]["mean"]
        for x, tag in (("h", "realised"), ("h_stationary", "stationary")):
            r = {p: choices({"h": v[x], "cost": v["cost"], "recompute": v["recompute"]}, star) for p, v in a["patterns"].items()}
            out[f"pattern_choices_{tag}"] = {"by_pattern": r, "correct": sum(v[0] for v in r.values()), "total": sum(v[1] for v in r.values())}
        out["patterns_never_below_threshold"] = [p for p, v in a["patterns"].items() if min(v["h"]) > star]
    return out


# ------------------------------------------------------------------------------------------------------- figures ------
def _style():
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    plt.rcParams.update({
        "font.size": 8, "axes.titlesize": 8.5, "axes.labelsize": 8, "legend.fontsize": 7, "xtick.labelsize": 7,
        "ytick.labelsize": 7, "axes.edgecolor": MUTED, "axes.labelcolor": INK, "xtick.color": MUTED, "ytick.color": MUTED,
        "axes.spines.top": False, "axes.spines.right": False, "axes.grid": True, "grid.color": GRID, "grid.linewidth": 0.5,
        "axes.axisbelow": True, "savefig.dpi": 300, "font.family": "DejaVu Sans", "lines.linewidth": 1.4, "legend.frameon": False})
    return plt


def _err(c: dict) -> list[list[float]]:
    return [[max(c["mean"] - c["lo"], 0.0)], [max(c["hi"] - c["mean"], 0.0)]]


def fig_curves(plt, a, _):
    fig, ax = plt.subplots(3, 3, figsize=(7.16, 5.6), sharex=True)
    for i, t in enumerate(TIERS):
        for j, p in enumerate(POINTS):
            c, x = a["cells"][f"{t}/{p}"], ax[i, j]
            e = c["energy"]
            base, h = e["recompute"]["mean"], np.array(e["curve"]["h"])
            sem = np.array(e["curve"]["sd"]) / math.sqrt(len(a["seeds"])) / base
            x.axhline(1, color=INK, lw=1.2, label="always recompute")
            x.plot(h, np.array(e["curve"]["model"]) / base, "--", color=MUTED, lw=1.1, label="sum of the three unit costs")
            x.errorbar(h, np.array(e["curve"]["cost"]) / base, yerr=sem, fmt=MARK[t] + "-", color=COLOR[t], ms=3.2, lw=1.2, elinewidth=0.7, label="stream, measured")
            for which, st in (("h_pred", "--"), ("h_obs", "-")):
                if e[which]["mean"] < 1:
                    x.axvline(e[which]["mean"], color=MUTED if st == "--" else COLOR[t], ls=st, lw=0.9)
            obs = f"{e['h_obs']['mean']:.2f}" if e["h_obs"]["mean"] < 1 else "never"
            x.set_title(f"{NAME[t]}, width {c['width']}", fontsize=8)
            x.text(0.03, 0.05, f"predicted {e['h_pred']['mean']:.2f}\nobserved {obs}", transform=x.transAxes, ha="left", va="bottom", fontsize=6.8, color=INK,
                   bbox={"fc": "white", "ec": "none", "pad": 1.0, "alpha": 0.85})
            x.set_ylim(0, 2.3 if j else 1.5)
            if i == 2:
                x.set_xlabel("hit rate")
            if j == 0:
                x.set_ylabel("energy per request\n(recompute = 1)")
    hd, lb = ax[0, 0].get_legend_handles_labels()
    fig.legend(hd, lb, ncol=3, loc="lower center", fontsize=7, bbox_to_anchor=(0.5, -0.035))
    fig.tight_layout()
    return fig


def fig_tiers(plt, a, old):
    fig, (l, r) = plt.subplots(1, 2, figsize=(7.16, 3.0))
    l.plot([0, 1], [0, 1], color=INK, lw=1)
    l.fill_between([0, 1], [-0.1, 0.9], [0.1, 1.1], color=GRID, alpha=0.7, lw=0)
    for t in TIERS:
        for s, data in (("s2", a), ("s1", old)):
            if data is None:
                continue
            es = [data["cells"][f"{t}/{p}"]["energy"] for p in POINTS]
            xs, ys = [e["h_pred"]["mean"] for e in es], [e["h_obs"]["mean"] for e in es]
            if s == "s2":
                l.errorbar(xs, ys, xerr=np.hstack([_err(e["h_pred"]) for e in es]), yerr=np.hstack([_err(e["h_obs"]) for e in es]),
                           fmt=MARK[t], color=COLOR[t], ms=5, elinewidth=0.8, label=NAME[t], zorder=3)
            else:
                l.plot(xs, ys, MARK[t], mfc="none", mec=COLOR[t], ms=4, alpha=0.6)
    l.plot([], [], "o", mfc="none", mec=MUTED, ms=4, label="session 1 (invalid)")
    l.set(xlim=(0, 1.04), ylim=(0, 1.04), xlabel="predicted break-even hit rate", ylabel="observed break-even hit rate")
    l.set_title("(a) Nine preregistered cells; band: ±0.1")
    l.legend(loc="upper left", fontsize=6.5)
    for i, t in enumerate(TIERS):
        e = a["cells"][f"{t}/shared"]["energy"]
        r.errorbar([i - 0.1], [e["h_pred"]["mean"]], yerr=_err(e["h_pred"]), fmt="D", mfc="white", color=MUTED, ms=5, elinewidth=0.9, label="predicted" if i == 0 else None)
        r.errorbar([i + 0.1], [e["h_obs"]["mean"]], yerr=_err(e["h_obs"]), fmt=MARK[t], color=COLOR[t], ms=5.5, elinewidth=0.9, label="observed" if i == 0 else None)
        r.annotate(f"{e['h_obs']['mean']:.2f}" if e["h_obs"]["mean"] < 1 else "never pays", (i + 0.17, e["h_obs"]["mean"] - 0.015), fontsize=7, color=INK)
    r.set(xticks=range(3), xticklabels=[NAME[t] for t in TIERS], ylim=(0, 1.08), xlim=(-0.5, 2.75), ylabel="break-even hit rate")
    r.set_title(f"(b) One computation (width {a['cells']['ram/shared']['width']}) in three tiers")
    r.legend(loc="upper left", fontsize=6.5)
    fig.tight_layout()
    return fig


def fig_patterns(plt, a, _):
    star = a["cells"]["ram/mid"]["energy"]["h_pred"]["mean"]
    hue = {"uniform": "#0072B2", "zipf_0.8": "#56B4E9", "zipf_1.2": "#009E73", "high_locality": "#E69F00", "low_locality": "#CC79A7",
           "clustered": "#D55E00", "phase_shifted": "#222222"}
    marks = dict(zip(hue, "osD^vPX"))
    fig, ax = plt.subplots(1, 2, figsize=(7.16, 3.1), sharey=True)
    for x, key, title in ((ax[0], "h", "(a) Against the hit rate the cache reached"), (ax[1], "h_stationary", "(b) Against a stationary hit-rate model")):
        for p, v in a["patterns"].items():
            x.plot(v[key], np.array(v["cost"]) / v["recompute"] - 1, marks[p] + ("-" if v["stationary"] else "--"), color=hue[p], ms=3.8, lw=0.9, label=PATTERN[p])
        x.axhline(0, color=INK, lw=1)
        x.axvline(star, color=MUTED, ls="--", lw=1)
        x.text(star + 0.012, 0.6, f"h* = {star:.2f}", fontsize=6.5, color=INK)
        x.text(0.02, -0.72, "storing costs less", fontsize=6.5, color=MUTED)
        x.set_xlabel("hit rate")
        x.set_title(title)
    ax[0].set_ylabel("LRU energy relative to recomputing")
    ax[0].set_ylim(-0.8, 0.7)
    hd, lb = ax[1].get_legend_handles_labels()
    fig.legend(hd, lb, ncol=7, fontsize=6.5, loc="lower center", bbox_to_anchor=(0.5, -0.06), columnspacing=1.2, handletextpad=0.5)
    fig.tight_layout()
    return fig


def fig_size(plt, a, _):
    fig, (l, r) = plt.subplots(1, 2, figsize=(7.16, 2.8))
    shade = ["#9ECAE1", "#4292C6", "#08519C"]
    for z, c, m in zip(a["size"], shade, "os^"):
        l.plot(z["curve"]["h"], np.array(z["curve"]["cost"]) / z["curve"]["recompute"], m + "-", color=c, ms=3.5, label=f"{z['bytes'] // 1024} KiB")
    l.axhline(1, color=INK, lw=1.1)
    l.set(xlabel="hit rate", ylabel="energy per request (recompute = 1)", ylim=(0, None))
    l.set_title("(a) Same operation count, three result sizes")
    l.legend(title="result size", title_fontsize=7)
    x = np.arange(len(a["size"]))
    for i, z in enumerate(a["size"]):
        r.errorbar([i - 0.08], [z["h_pred"]["mean"]], yerr=_err(z["h_pred"]), fmt="D", mfc="white", color=MUTED, ms=5, elinewidth=0.9, label="predicted" if i == 0 else None)
        r.errorbar([i + 0.08], [z["h_obs"]["mean"]], yerr=_err(z["h_obs"]), fmt="o", color=COLOR["ram"], ms=5, elinewidth=0.9, label="observed" if i == 0 else None)
    r.set(xticks=x, xticklabels=[f"{z['bytes'] // 1024} KiB" for z in a["size"]], ylim=(0, 1.08), xlim=(-0.5, 2.5), ylabel="break-even hit rate", xlabel="result size")
    r.set_title("(b) Break-even; 1 means storing never pays")
    r.legend(loc="upper left")
    fig.tight_layout()
    return fig


def fig_error(plt, a, old):
    v = a["verdicts"]["H8"]
    rows = [("all diagnostic cells", v["error"], INK, "o")]
    rows += [(f"{NAME[t]}: all", v["error_by_tier"][t], COLOR[t], MARK[t]) for t in TIERS if v["error_by_tier"].get(t)]
    rows += [(f"{NAME[k.split('/')[0]]}, width {a['cells'][k]['width']}", a["cells"][k]["energy"]["error"], COLOR[k.split("/")[0]], MARK[k.split("/")[0]]) for k in v["diagnostic_cells"]]
    fig, x = plt.subplots(figsize=(3.5, 3.5))
    n = len(rows)
    x.axvspan(0, a_bound(a), color=GRID, alpha=0.7, lw=0)
    for i, (lab, c, col, m) in enumerate(rows):
        x.errorbar([c["mean"]], [n - 1 - i], xerr=_err(c), fmt=m, color=col, ms=5 if i < 4 else 3.8, elinewidth=1.4 if i < 4 else 0.8)
    if old:
        x.plot([old["verdicts"]["H8"]["error"]["mean"]], [n - 1 + 0.28], "o", mfc="none", mec=MUTED, ms=4)
        x.annotate("session 1", (old["verdicts"]["H8"]["error"]["mean"] + 0.006, n - 1 + 0.2), fontsize=6, color=MUTED)
    x.axhline(n - 4.5, color=LIGHT, lw=0.6)
    x.set(yticks=range(n), yticklabels=[r[0] for r in rows][::-1], xlim=(0, 0.2), ylim=(-0.6, n - 0.3), xlabel="|predicted − observed| break-even hit rate")
    x.set_title("Error with 95% intervals; grey: bound of 0.1", fontsize=7.5)
    x.grid(axis="y", visible=False)
    fig.tight_layout()
    return fig


def a_bound(_):
    return 0.1


def fig_costs(plt, a, _):
    fig, ax = plt.subplots(1, 3, figsize=(7.16, 2.7))
    ops, w = ("compute", "write", "read"), 0.26
    for j, (cur, scale, lab) in enumerate((("energy", 1e3, "net energy per operation (mJ)"), ("time", 1e6, "time per operation (µs)"))):
        for i, t in enumerate(TIERS):
            u = a["cells"][f"{t}/shared"][cur]["units"]
            ax[j].bar(np.arange(3) + (i - 1) * w, [u[o]["mean"] * scale for o in ops], w * 0.92, color=COLOR[t], label=NAME[t],
                      yerr=np.hstack([np.array(_err(u[o])) * scale for o in ops]), error_kw={"elinewidth": 0.7, "ecolor": INK})
        ax[j].set_yscale("log")
        ax[j].set_ylabel(lab)
    for i, t in enumerate(TIERS):
        p = a["net_power_w"][t]
        ax[2].bar(np.arange(3) + (i - 1) * w, [p[o]["mean"] for o in ops], w * 0.92, color=COLOR[t], yerr=np.hstack([_err(p[o]) for o in ops]),
                  error_kw={"elinewidth": 0.7, "ecolor": INK})
    ax[2].set_ylabel("net package power (W)")
    for x, s in zip(ax, "abc"):
        x.set_xticks(range(3), ops)
        x.grid(axis="x", visible=False)
        x.set_title(f"({s})", loc="left")
    ax[0].legend(fontsize=6.5, loc="upper left")
    ax[0].set_ylim(None, 14)
    fig.tight_layout()
    return fig


def fig_energy_time(plt, a, _):
    keys = [f"{t}/{p}" for t in TIERS for p in POINTS]
    fig, x = plt.subplots(figsize=(3.5, 3.0))
    for i, k in enumerate(keys):
        t, c = k.split("/")[0], a["cells"][k]
        e, s, y = c["energy"]["h_obs"], c["time"]["h_obs"], len(keys) - 1 - i
        x.plot([e["mean"], s["mean"]], [y, y], color=LIGHT, lw=1.6, zorder=1)
        x.errorbar([e["mean"]], [y], xerr=_err(e), fmt=MARK[t], color=COLOR[t], ms=4.5, elinewidth=0.8, label="energy" if i == 0 else None)
        x.errorbar([s["mean"]], [y], xerr=_err(s), fmt=MARK[t], mfc="white", color=COLOR[t], ms=4.5, elinewidth=0.8, label="latency" if i == 0 else None)
    x.set(yticks=range(len(keys)), yticklabels=[f"{NAME[k.split('/')[0]]}, width {a['cells'][k]['width']}" for k in keys][::-1], xlim=(0.15, 1.04), xlabel="observed break-even hit rate")
    x.set_title("Filled: energy. Open: latency", fontsize=7.5)
    x.grid(axis="y", visible=False)
    fig.tight_layout()
    return fig


def fig_policies(plt, a, _):
    loads = list(a["policies"])
    shown = ("recompute", "lru", "lfu", "cachecross_gate", "cachecross_admit", "clairvoyant")
    hue = dict(zip(shown, ("#999999", "#0072B2", "#56B4E9", "#D55E00", "#E69F00", "#222222")))
    marks = dict(zip(shown, "xosDP*"))
    fig, x = plt.subplots(figsize=(7.16, 2.9))
    for i, p in enumerate(shown):
        ex = [a["policies"][w][p]["excess"] for w in loads] + [a["policy_excess"][p]]
        x.errorbar(np.arange(len(ex)) + (i - 2.5) * 0.12, [e["mean"] * 100 for e in ex], yerr=np.hstack([_err(e) for e in ex]) * 100, fmt=marks[p], color=hue[p], ms=4.5,
                   elinewidth=0.7, ls="none", label=POLICY[p])
    x.axhline(0, color=INK, lw=1)
    x.axhline(5, color=MUTED, lw=0.8, ls="--")
    x.axvline(len(loads) - 0.5, color=LIGHT, lw=0.8)
    x.set_xticks(range(len(loads) + 1), [f"{NAME[w.split('/')[0]]}\n{w.split('/')[1].replace('_', ' ')}" for w in loads] + ["mean of\neight"])
    x.set_ylabel("energy relative to the better of\nrecomputing and LRU (%)")
    x.legend(ncol=3, fontsize=6.5, loc="upper right")
    x.grid(axis="x", visible=False)
    fig.tight_layout()
    return fig


def fig_finite(plt, a, _):
    fig, (l, r) = plt.subplots(1, 2, figsize=(7.16, 2.8))
    for t, f in a["finite"].items():
        l.plot(f["n"], np.array(f["cost"]) / f["recompute"], MARK[t] + "-", color=COLOR[t], ms=4, label=f"{NAME[t]}, predicted N* = {f['requests_predicted']:.1f}")
    l.axhline(1, color=INK, lw=1.1)
    l.set(xlabel="requests per result, N", ylabel="energy per request (recompute = 1)", ylim=(0, None), xticks=[1, 2, 4, 6, 8, 12])
    l.set_title("(a) Results requested exactly N times")
    l.legend(fontsize=6.5)
    if a.get("cnn"):
        ks = list(a["cnn"])
        for i, k in enumerate(ks):
            c, t = a["cnn"][k], k.split("/")[0]
            r.errorbar([i - 0.1], [c["h_pred"]["mean"]], yerr=_err(c["h_pred"]), fmt="D", mfc="white", color=MUTED, ms=4.5, elinewidth=0.8, label="predicted" if i == 0 else None)
            r.errorbar([i + 0.1], [c["h_obs"]["mean"]], yerr=_err(c["h_obs"]), fmt=MARK[t], color=COLOR[t], ms=4.5, elinewidth=0.8, label="observed" if i == 0 else None)
        r.set_xticks(range(len(ks)), [f"{NAME[k.split('/')[0]].replace(' ', chr(10))}\n{k.split('/')[1]}" for k in ks], fontsize=6.5)
        r.set(ylabel="break-even hit rate", ylim=(-0.02, 0.8))
        r.set_title("(b) Activations of a frozen CNN")
        r.legend(loc="upper left", fontsize=6.5)
    fig.tight_layout()
    return fig


def fig_design(plt, a, _):
    """The path from frozen protocol to verdict."""
    from matplotlib.patches import FancyBboxPatch
    fig, x = plt.subplots(figsize=(7.16, 2.55))
    x.set(xlim=(0, 100), ylim=(0, 36))
    x.axis("off")

    def box(cx, cy, w, h, head, body, col):
        x.add_patch(FancyBboxPatch((cx - w / 2, cy - h / 2), w, h, boxstyle="round,pad=0.2,rounding_size=1", fc="white", ec=col, lw=1.2))
        x.text(cx, cy + h / 2 - 2.3, head, ha="center", va="center", fontsize=7, weight="bold", color=INK)
        x.text(cx, cy - 1.5, body, ha="center", va="center", fontsize=6, color=INK, linespacing=1.35)

    def arrow(x0, y0, x1, y1):
        x.annotate("", (x1, y1), (x0, y0), arrowprops={"arrowstyle": "-|>", "color": MUTED, "lw": 1.1})
    box(9.5, 18, 18, 15, "Frozen protocol", "hypotheses, bounds,\nwidths, seeds;\nhashed and public", MUTED)
    box(34.5, 27.5, 25, 14, "Unit costs, each alone", "compute, write, read over\nthe working set of RAM,\npage cache and disk", COLOR["ram"])
    box(34.5, 8, 25, 14, "Running cache", "real lookups and evictions,\n11 hit rates, and always\nrecompute as the reference", COLOR["page_cache"])
    box(64, 27.5, 24, 14, "Predicted break-even", "h* = e_w / (e_c + e_w − e_r),\nfrom the unit costs alone", COLOR["ram"])
    box(64, 8, 24, 14, "Observed break-even", "where the stream\nstarts to cost less\nthan recomputing", COLOR["page_cache"])
    box(89.5, 18, 18.5, 15, "Decision", "|predicted − observed|\nagainst 0.1, interval\nover ten seeds", COLOR["disk"])
    for p in ((18.9, 21, 21.7, 25), (18.9, 15, 21.7, 11), (47.3, 27.5, 51.6, 27.5), (47.3, 8, 51.6, 8), (76.4, 25, 79.9, 21.5), (76.4, 10.5, 79.9, 14.5)):
        arrow(*p)
    return fig


FIGURES = [(1, "cost-curves", fig_curves, "cells"), (2, "crossover-by-tier", fig_tiers, "cells"), (3, "access-patterns", fig_patterns, "patterns"),
           (4, "result-size", fig_size, "size"), (5, "prediction-error", fig_error, "cells"), (6, "energy-breakdown", fig_costs, "net_power_w"),
           (7, "energy-vs-latency", fig_energy_time, "energy_vs_time"), (8, "policies", fig_policies, "policies"),
           (9, "finite-and-cnn", fig_finite, "finite"), (10, "design", fig_design, "cells")]


def draw(a: dict, old: dict | None, out: Path) -> list[str]:
    plt = _style()
    out.mkdir(parents=True, exist_ok=True)
    done = []
    for n, slug, f, need in FIGURES:
        if not a.get(need):
            continue
        fig = f(plt, a, old)
        for ext in ("png", "pdf"):
            meta = {"Software": None} if ext == "png" else {"CreationDate": None}
            fig.savefig(out / f"GAI-008_fig{n:02d}_{slug}.{ext}", bbox_inches="tight", metadata=meta)
        plt.close(fig)
        done.append(slug)
    return done


# ------------------------------------------------------------------------------------------------ machine-readable ----
def threshold_table(a: dict, path: Path) -> None:
    """One row per tier and operating point, for GAI-033 and GAI-036. Energy is CPU package energy only."""
    with path.open("w", newline="", encoding="utf-8") as f:
        w = csv.writer(f, lineterminator="\n")
        w.writerow(["tier", "point", "decoder_width", "result_bytes", "compute_J", "write_J", "read_J", "compute_s", "write_s", "read_s",
                    "h_star_predicted", "h_star_observed", "h_star_observed_low", "h_star_observed_high", "h_star_latency_observed",
                    "break_even_reuses", "source_tag", "boundary", "session"])
        for k, c in a["cells"].items():
            e, t = c["energy"], c["time"]
            u, s = e["units"], t["units"]
            d = u["compute"]["mean"] - u["read"]["mean"]
            w.writerow([c["tier"], c["point"], c["width"], 131072] + [f"{u[o]['mean']:.6g}" for o in ("compute", "write", "read")]
                       + [f"{s[o]['mean']:.6g}" for o in ("compute", "write", "read")]
                       + [f"{e['h_pred']['mean']:.4f}"] + [f"{e['h_obs'][q]:.4f}" for q in ("mean", "lo", "hi")] + [f"{t['h_obs']['mean']:.4f}"]
                       + [f"{u['write']['mean'] / d:.4f}" if d > 0 else "never", a["source_tag"], "CPU package, net of idle and background", a["session"]])


def q(c: dict | None, unit: str, **extra) -> dict:
    c = c or {"mean": None, "lo": None, "hi": None}
    return {"value": c["mean"], "ci_low": c["lo"], "ci_high": c["hi"], "unit": unit, **extra}


def load(folder: Path, name: str) -> dict | None:
    for p in (folder / name / "analysis.json", folder / "analysis.json"):
        if p.exists():
            d = json.loads(p.read_text(encoding="utf-8"))
            if d.get("session") == name:
                return d
    return None


def build_metrics(cfg: dict, a: dict, old: dict | None, smoke: bool) -> dict[str, Any]:
    measured, v = bool(a["measured"]), a["verdicts"]
    h8 = v.get("H8") or {}
    label = "SMOKE_ONLY" if smoke else ("MEASURED_CPU_PACKAGE" if measured else "NOT_MEASURED")
    cells, cur = a["cells"], "energy" if measured else "time"
    mid = cells.get("ram/mid") or next(iter(cells.values()))
    out = {
        "schema_version": "0.2.0", "experiment_id": "GAI-008", "experiment_name": "CacheCross", "project_id": "GAI-008",
        "status": "SMOKE_ONLY" if smoke else ("COMPLETE" if a["session_valid"] else "INVALID_SESSION"),
        "execution_status": "SMOKE_ONLY" if smoke else ("COMPLETE" if a["session_valid"] else "INVALID_SESSION"),
        "mode": "smoke" if smoke else "full", "measurement_mode": "direct CPU package energy (RAPL through the Windows Energy Meter Interface)" if measured else "no energy measured",
        "energy_label": label, "verdict": None if smoke else h8.get("verdict"), "scientific_verdict": None if smoke else h8.get("outcome"),
        "criterion": {"statistic": "mean |h*_predicted - h*_observed| over the diagnostic cells, upper 95% bound", "op": "<=", "threshold": 0.1},
        "test_statistic": {"name": "mean_absolute_break_even_error", "value": (h8.get("error") or {}).get("mean"),
                           "ci_low": (h8.get("error") or {}).get("lo"), "ci_high": (h8.get("error") or {}).get("hi")},
        "quantities": {
            "construct": q(mid[cur]["h_pred"], "predicted break-even hit rate, RAM, width 16"),
            "energy_joules": q(mid["energy"]["units"]["compute"], "J net CPU package energy to compute one 128 KiB result, RAM cell, width 16 (measured)", source_tag=a["source_tag"])
            if measured else q(None, "not measured"),
            "task_performance": q(h8.get("error"), "mean absolute error of the predicted break-even hit rate"),
            "wall_time_seconds": q({"mean": 60 * sum(b["minutes"] for b in a["blocks"]), "lo": None, "hi": None}, "s of measurement, all blocks of the session"),
            "flops": q({"mean": 2.0 * cfg["workload"]["rows"] * mid["width"] * (16 + 512), "lo": None, "hi": None}, "FLOP per result, RAM cell, width 16 (analytic)"),
            "peak_memory_bytes": q({"mean": float(cfg["workload"]["slots"] * cfg["workload"]["rows"] * 512 * 4), "lo": None, "hi": None},
                                   "B of stored results per tier by construction; the process peak was not recorded")},
        "energy": {"source_tag": a["source_tag"] if measured else None, "kind": "measured" if measured else None,
                   "boundary": "CPU package; excludes DRAM modules, SSD, display and power supply", "sampling_interval_s": None,
                   "idle_baseline_w": float(np.mean([b["idle_floor_w"] for b in a["blocks"] if b.get("idle_floor_w") is not None])) if measured else None,
                   "drift_w": None, "uncertainty_j": None, "session_valid": a["session_valid"],
                   "valid_block_fraction": float(np.mean([b["valid"] for b in a["blocks"]]))},
        "environment": {**environment(), "device": "cpu"}, "software_environment": environment(), "replicates": [],
        "hardware": {"cpu": "Intel Core Ultra 9 275HX", "pinned": "one performance core, one thread"} if not smoke else None,
        "hypotheses": {k: {"verdict": None if smoke else x["verdict"], **({"outcome": x["outcome"]} if "outcome" in x else {})} for k, x in v.items()},
        "tiers": sorted({c["tier"] for c in cells.values()}),
        "predicted_crossover": {k: c[cur]["h_pred"] for k, c in cells.items()}, "observed_crossover": {k: c[cur]["h_obs"] for k, c in cells.items()},
        "prediction_error": {k: c[cur]["error"] for k, c in cells.items()}, "per_tier_costs": {k: c[cur]["units"] for k, c in cells.items()},
        "access_pattern_results": {k: {x: y for x, y in p.items() if x.startswith(("error", "crossover", "stationary"))} for k, p in (a.get("patterns") or {}).items()},
        "result_size_ablation": [{x: z[x] for x in ("bytes", "width", "flops", "h_pred", "h_obs", "error")} for z in a.get("size") or []],
        "seed_level_statistics": {k: {"seeds": a["seeds"], **c[cur]["per_seed"]} for k, c in cells.items()},
        "confidence_intervals": "95% percentile bootstrap over seeds, 10,000 resamples; every {mean, lo, hi} triple",
        "baseline_comparisons": {"policy_excess_over_best_of_recompute_and_lru": a.get("policy_excess"), "error_minus_constant_predictions": h8.get("advantage_over_constants"),
                                 "error_with_hot_unit_costs": (v.get("H8f") or {}).get("hot_error"), "error_with_flop_and_byte_coefficients": a.get("ledger_error")},
        "energy_accounting": {"net_power_w": a.get("net_power_w"), "verdicts_that_change_without_background_correction": a.get("verdicts_that_change_without_correction"),
                              "modelled_sensitivities": a.get("sensitivity")},
        "resource_accounting": {"latency_break_even": {k: c["time"]["h_obs"] for k, c in cells.items()}, "energy_minus_latency": a.get("energy_vs_time")},
        "post_hoc": post_hoc(a) if measured else None,
        "sessions": [{"name": EARLIER, "valid": False, "use": "descriptive only", "error": old["verdicts"]["H8"]["error"]}] if old else [],
        "limitations": ["one laptop and one CPU package counter", "DRAM, SSD and supply energy not measured", "one thread, results of 4 to 512 KiB",
                        "synthetic decoders and one small CNN", "session 1 was invalid and had been seen before session 2"],
        "deviations": "results/DEVIATIONS.md and AMENDMENT-1.md",
        "preregistration_hash": preregistration_hash(), "source_sha256": source_digest()}
    if not smoke:
        out["environment"]["source_sha256_of_sessions"] = "b53536de8df2721cf76c62a0c4d9dc10c42b2b4791341f93bb8a5782a4c6ca64"
    return out


def report(cfg: dict, folder: Path | None = None, out: Path | None = None, simulated_or_smoke: bool = False) -> dict[str, Any]:
    folder, out = Path(folder or RESULTS / "processed"), Path(out or EXPERIMENT_ROOT)
    if simulated_or_smoke:
        a, old = json.loads((folder / "analysis.json").read_text(encoding="utf-8")), None
    else:
        a, old = load(folder, SESSION), load(folder, EARLIER)
        if a is None:
            raise FileNotFoundError(f"no analysis of {SESSION} in {folder}: run `python -m cachecross.cli analyze` first")
    m = build_metrics(cfg, a, old, simulated_or_smoke)
    full = all(f"{t}/{p}" in a["cells"] for t in TIERS for p in (*POINTS, "shared")) and a["measured"] and not simulated_or_smoke
    if full:
        m["figures"] = draw(a, old, out / "figures")
        threshold_table(a, (folder / SESSION if (folder / SESSION).is_dir() else folder) / "cost_table_for_GAI-033_GAI-036.csv")
    (out / "metrics.json").write_text(json.dumps(m, indent=1, default=str, allow_nan=False) + "\n", encoding="utf-8", newline="\n")
    return m


__all__ = ["report", "draw", "post_hoc", "choices", "build_metrics", "threshold_table"]
