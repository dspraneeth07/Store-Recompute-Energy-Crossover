<div align="center">

<img src="assets/logo.svg" width="116" alt="CacheCross logo">

<h1>Store or Recompute? A Preregistered Test of the Energy Break-Even of Caching on a CPU</h1>

<p><em>Can three separately measured energies predict the hit rate at which a running cache starts to save energy? Tested in memory, in the page cache and on a solid-state drive.</em></p>

<p>
<a href="https://www.python.org/"><img src="https://img.shields.io/badge/Python-3.14-3776AB?logo=python&logoColor=white" alt="Python: 3.14"></a>
<a href="https://numpy.org/"><img src="https://img.shields.io/badge/NumPy-2.5-013243?logo=numpy&logoColor=white" alt="NumPy: 2.5"></a>
<a href="tests/"><img src="https://img.shields.io/badge/Tests-46%20passing-2ea44f" alt="Tests: 46 passing"></a>
<a href="https://colab.research.google.com/github/dspraneeth07/Store-Recompute-Energy-Crossover/blob/main/notebooks/experiment.ipynb"><img src="https://colab.research.google.com/assets/colab-badge.svg" alt="Open in Colab"></a>
<a href="LICENSE"><img src="https://img.shields.io/badge/License-Apache%202.0-0a7bbb" alt="License: Apache 2.0"></a>
</p>

<p><a href="#summary">Summary</a> &nbsp;|&nbsp; <a href="#method">Method</a> &nbsp;|&nbsp; <a href="#result">Result</a> &nbsp;|&nbsp; <a href="#reproduce">Reproduce</a> &nbsp;|&nbsp; <a href="#repository-layout">Repository layout</a> &nbsp;|&nbsp; <a href="#researcher">Researcher</a> &nbsp;|&nbsp; <a href="#citation">Citation</a> &nbsp;|&nbsp; <a href="#license">License</a></p>

</div>

---

## Summary

A stored result must be read back, and a discarded one must be computed again. Which costs less energy depends on how often the result is requested. If computing, writing and reading one result cost e<sub>c</sub>, e<sub>w</sub> and e<sub>r</sub>, storing starts to pay at the hit rate

**h\* = e<sub>w</sub> / (e<sub>c</sub> + e<sub>w</sub> − e<sub>r</sub>)**

The arithmetic goes back to the five-minute rule of 1987. It assumes that a running cache costs the sum of its parts. This study tests that assumption against measured CPU package energy. The mean error of the predicted break-even was **0.043 in hit rate** (95% interval 0.035 to 0.077), inside the preregistered bound of 0.1. Memory and page cache met the bound on their own. The bypassed disk did not, so the registered outcome is **partially validated**.

## Method

| | |
|:--|:--|
| **Workload** | One result is a 64 × 512 float32 block (128 KiB), computed as relu(XA)B with frozen random matrices; the inner width sets the cost and leaves the size unchanged |
| **Storage tiers** | Process memory; a file through the operating system's page cache; a file on an NVMe drive with the page cache bypassed. 512 MiB each, about 14 times the last-level cache |
| **Prediction** | Computing, writing and reading, each measured alone over the tier's working set |
| **Observation** | A real cache with real lookups and evictions at eleven hit rates, against always recomputing |
| **Also tested** | Three result sizes, seven access patterns, finite reuse, activations of a frozen CNN, six caching policies |
| **Energy** | CPU package energy (Intel RAPL, read through the Windows Energy Meter Interface and accepted only after a load-response test), net of idle power and the load of other programs. Memory modules and the drive are not included |
| **Statistics** | Ten seeds, shuffled rounds of 0.25 s segments, 10,000 bootstrap resamples of seeds, and a mandatory second analysis without the background correction |

<p align="center"><img src="assets/GAI-008_fig10_design.png" width="86%" alt="Design: a frozen protocol, unit costs that give a predicted break-even, a running cache that gives an observed one, and a decision."></p>
<p align="center"><sub>Unit costs give the predicted break-even, streams through a running cache give the observed one, and the protocol fixed the comparison beforehand.</sub></p>

## Result

| Hypothesis | What was tested | Result | Verdict |
|:--|:--|:--|:--|
| H8 (primary) | Mean error of the predicted break-even is at most 0.1 | 0.043, 95% interval 0.035 to 0.077 | Supported; outcome partially validated |
| H8a | The three tiers differ in the predicted order | 3 of 3 pairs | Supported |
| H8b | Larger error for non-stationary access patterns | +0.196 (0.151 to 0.278) | Supported, but inflated by the design |
| H8c | The break-even rises with result size | +0.85 (0.79 to 0.93) | Supported |
| H8d | Error rises with departure from additivity | rank correlation 0.21 (0.03 to 0.37) | Supported; ambiguous without the background correction |
| H8e | Finite reuse, error at most 0.1 | 0.128 (0.049 to 0.173) | Ambiguous |
| H8f | Single-buffer unit costs predict worse | +0.348 (0.317 to 0.355) | Supported |
| H8g | On disk the energy break-even lies below the latency break-even | lower by 0.155 (0.125 to 0.192) | Supported |
| H8h | CNN activations, error at most 0.1 | 0.100 (0.080 to 0.138) | Ambiguous |
| H8i | A gate driven by h\* stays within 5% of the better of recomputing and LRU | 3.2% less energy (1.9 to 4.2%) | Supported |

- By tier, the error was 0.025 in memory, 0.021 in the page cache and **0.102 on disk** (0.053 to 0.150), where the interval passes the bound.
- Streams of only hits or only misses cost what the model says, within 1.8% on average per tier. **Mixed streams cost 4.6% to 11.4% more**, so the true break-even lies slightly above the predicted one (post hoc).
- **Saving energy is not saving time.** At one disk operating point, storing saves energy above a hit rate of 0.74 and never saves time.
- Given the hit rate the cache reached, h\* picked the cheaper option at 56 of 56 points across seven access patterns; given a modelled hit rate, at 48 (post hoc).

<p align="center"><img src="assets/GAI-008_fig01_cost-curves.png" width="86%" alt="Energy per request against hit rate for nine cells, with predicted and observed break-even."></p>
<p align="center"><sub>Energy per request against hit rate, relative to always recomputing. Dashed curve: sum of the unit costs. Vertical lines: predicted (dashed) and observed (solid) break-even.</sub></p>

[RESULTS.md](RESULTS.md) has every figure, the negative findings and the limitations. The results describe one laptop, one thread and CPU package energy.

### Preregistration and the two sessions

The protocol, configuration and code were public in this repository before the first stream was measured (commit `adfe4cb`). The study was not registered with OSF.

| Files | SHA-256 |
|:--|:--|
| `PREREGISTRATION.md` + `config.yaml` | <code>670d9fbde42aa8f94a942c63963298cd1e5ba09946dd1f809d9b19ac961e86e6</code> |

**Session 1 was invalid**: six of ten blocks passed the validity rule and eight were needed. **Session 2** was declared in [AMENDMENT-1.md](AMENDMENT-1.md) before it ran, with ten new seeds and half the rounds. The estimates of session 1 had been seen by then, as the amendment states. All ten blocks of session 2 were valid, and it alone gives the verdicts. Both sessions are in `results/`, and every event is listed in [results/DEVIATIONS.md](results/DEVIATIONS.md).

**Timeline:** protocol published, session 1, amendment published and session 2, all on 20 December 2026

## Reproduce

The results were produced with Python 3.14 and the versions in `requirements.txt`. The tests and the analysis run on any recent computer.

```bash
git clone https://github.com/dspraneeth07/Store-Recompute-Energy-Crossover.git
cd Store-Recompute-Energy-Crossover
python -m venv .venv
source .venv/bin/activate        # Windows: .venv\Scripts\activate
pip install -r requirements.txt
```

Every block starts from the repository root.

**1. Run the tests** <sub>(46 tests, about two minutes)</sub>

```bash
python -m pytest tests -q
```

**2. Check the preregistration hash**

```bash
python verify_preregistration.py
```

**3. Recompute every verdict from the raw measurements** <sub>(about 15 seconds; matches the published numbers exactly)</sub>

```bash
cd src
python -m cachecross.cli analyze --config config.session2.yaml --name session-2
```

**4. Redraw the figures and `metrics.json`**

```bash
cd src
python -m cachecross.cli report
```

### Running the experiment again

**Toy run of the whole pipeline** <sub>(about one minute, supports no claim; reports time only where no energy counter is readable)</sub>

```bash
cd src
python -m cachecross.cli smoke
```

**Measured session** <sub>(about 2.5 hours on an idle machine with a readable CPU energy counter; stays waiting while a browser is open)</sub>

```bash
cd src
python -m cachecross.cli session --config config.session2.yaml --name my-session
```

| Output | Reproducible? |
|:--|:--|
| Break-evens, intervals and verdicts | Exactly, from the saved raw measurements |
| Streams, cache contents and hit counts for a given number of requests | Exactly, given the seeds |
| Energy and time | No: they depend on the machine and its load |

Unit costs and thresholds for reuse in other work are in [`results/processed/session-2/cost_table_for_GAI-033_GAI-036.csv`](results/processed/session-2/cost_table_for_GAI-033_GAI-036.csv).

## Repository layout

```
Store-Recompute-Energy-Crossover/
├── src/
│   ├── cachecross/             # the experiment; `cli.py` is the entry point
│   └── jouleledger/            # energy instrument: sensor readers and validation
├── shared/                     # energy window used by the experiment
├── tests/                      # 46 tests
├── notebooks/                  # executed notebook: checks, toy run, published analysis
├── results/                    # pilot and both sessions: raw data, analysis, deviations
├── figures/                    # figures as PNG and PDF
├── data/                       # weights of the frozen CNN
├── prereg/                     # preregistration (PDF)
├── assets/                     # images shown in this README
├── PREREGISTRATION.md          # frozen protocol
├── AMENDMENT-1.md              # second session, declared before it ran
├── RESULTS.md                  # full results
├── MATHEMATICAL_AUDIT.md       # derivations and domain of the break-even
├── LITERATURE_REVIEW.md        # audit of 52 sources
├── config.yaml                 # preregistered configuration
├── config.session2.yaml        # configuration of session 2
├── config.small.yaml           # toy run
├── metadata.yaml               # recorded hash and sessions
├── metrics.json                # machine-readable results
├── verify_preregistration.py   # recomputes the preregistration hash
├── requirements.txt            # exact package versions
├── CITATION.cff                # citation metadata
└── LICENSE                     # Apache License 2.0
```

## Researcher

<table>
<tr>
<td width="168" align="center" valign="top">
<img src="assets/author.jpg" width="150" alt="Dhadi Sai Praneeth Reddy">
</td>
<td valign="top">

**Dhadi Sai Praneeth Reddy**<br>
B.Tech. student, Department of Computer Science and Engineering<br>
Vasavi College of Engineering (Autonomous), Hyderabad, India

Research on the measurement of general intelligence and its physical cost, energy-aware machine learning, agentic and multi-agent AI systems, cognitive security and sovereign language models. Every study is run under a preregistered protocol, and its code, raw measurements and analysis are released in full.

<a href="mailto:dspraneeth07@gmail.com">dspraneeth07@gmail.com</a> &nbsp;|&nbsp; <a href="https://orcid.org/0009-0002-1272-4666">ORCID 0009-0002-1272-4666</a> &nbsp;|&nbsp; <a href="https://dspraneeth07.in">dspraneeth07.in</a> &nbsp;|&nbsp; <a href="https://github.com/dspraneeth07">GitHub</a>

</td>
</tr>
</table>

## Citation

If you use this code or these results, please cite:

```bibtex
@misc{reddy2026store,
  author       = {Dhadi Sai Praneeth Reddy},
  title        = {Store or Recompute? A Preregistered Test of the Energy Break-Even of Caching on a CPU},
  year         = {2026},
  howpublished = {\url{https://github.com/dspraneeth07/Store-Recompute-Energy-Crossover}},
  note         = {Code, data and preregistration}
}
```

Machine-readable metadata is in `CITATION.cff`.

## License

Code: Apache License 2.0 (`LICENSE`). Documentation, figures and results: CC BY 4.0.
