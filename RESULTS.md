# Results: GAI-008 CacheCross

Every number here is taken from `results/processed/`. Brackets and "to" ranges are 95% bootstrap intervals over ten seeds. Energy is net CPU package energy (`measured_windows_emi_rapl_pkg`); memory modules, the drive and the power supply are not measured.

## Outcome

| | |
|:--|:--|
| Primary hypothesis H8 | **supported**: mean error of the predicted break-even 0.043 (0.035 to 0.077), bound 0.1 |
| Registered outcome class | **partially validated**: RAM 0.025 (0.013 to 0.053) and page cache 0.021 (0.014 to 0.075) pass alone, disk 0.102 (0.053 to 0.150) does not |
| Session behind the verdicts | session 2, declared in `AMENDMENT-1.md`; 10 of 10 blocks valid, 135 minutes |
| Session 1 | **invalid** (6 of 10 blocks valid, 8 needed); descriptive estimate 0.063 (0.054 to 0.086) |

The estimates of session 1 had been seen when session 2 was declared. The limits, rules and code did not change; the seeds and the number of rounds did.

| | Tested | Estimate | Verdict |
|:--|:--|:--|:--|
| H8 | mean error at most 0.1 | 0.043 (0.035 to 0.077) | supported |
| H8a | tiers differ in the predicted order | 3 of 3 pairs | supported |
| H8b | larger error for non-stationary patterns | +0.196 (0.151 to 0.278) | supported, inflated (see below) |
| H8c | break-even rises with result size | +0.85 (0.79 to 0.93) | supported |
| H8d | error rises with non-additivity | rank correlation 0.21 (0.03 to 0.37) | supported; ambiguous without background correction |
| H8e | finite reuse, error at most 0.1 | 0.128 (0.049 to 0.173) | ambiguous |
| H8f | single-slot unit costs predict worse | +0.348 (0.317 to 0.355) | supported |
| H8g | on disk, energy break-even below latency break-even | lower by 0.155 (0.125 to 0.192) | supported |
| H8h | CNN activations, error at most 0.1 | 0.100 (0.080 to 0.138) | ambiguous |
| H8i | gate within 5% of the better of recompute and LRU | 3.2% less (1.9 to 4.2%) | supported |

Secondary hypotheses are not corrected for multiplicity.

## Figures

![Cost curves](figures/GAI-008_fig01_cost-curves.png)
**Figure 1. Store and recompute cost against hit rate.** Energy per request (recompute = 1). Dashed curve: sum of the three unit costs. Vertical lines: predicted (dashed) and observed (solid) break-even.

![Break-even by tier](figures/GAI-008_fig02_crossover-by-tier.png)
**Figure 2. Break-even by tier.** At width 64 storing pays above 0.30 in RAM, above 0.49 in page cache, and never on disk.

![Access patterns](figures/GAI-008_fig03_access-patterns.png)
**Figure 3. Access patterns.** With the hit rate the cache reached, the rule picks the cheaper option at 56 of 56 points. With a modelled hit rate it does so at 48.

![Result size](figures/GAI-008_fig04_result-size.png)
**Figure 4. Result size at a fixed operation count.** The observed break-even moves from 0.15 at 32 KiB to "never" at 512 KiB.

![Prediction error](figures/GAI-008_fig05_prediction-error.png)
**Figure 5. Prediction error** with 95% intervals; the grey area is the registered bound.

![Energy breakdown](figures/GAI-008_fig06_energy-breakdown.png)
**Figure 6. Energy, time and power of each operation** (mJ, µs, W).

Further figures: [energy against latency](figures/GAI-008_fig07_energy-vs-latency.png), [policies](figures/GAI-008_fig08_policies.png), [finite reuse and CNN](figures/GAI-008_fig09_finite-and-cnn.png), [design](figures/GAI-008_fig10_design.png).

## Answers to the ten questions

1. **Does the formula predict the break-even?** On average yes, to 0.043 in hit rate. Observed values followed predicted ones with slope 0.94 (0.85 to 1.02).
2. **Is it better than a guess?** The best constant chosen in hindsight gives 0.175.
3. **Where does it fail?** On the bypassed disk, and for CNN activations on disk: predicted 0.31, observed 0.69.
4. **Why?** Streams of only hits or only misses match the model within 1.8% on average per tier. Mixed streams cost 6.3% more in RAM, 4.6% in page cache and 11.4% on disk (post hoc). The mechanism was not isolated.
5. **Does the tier matter?** Yes. A write costs 0.15 mJ in RAM, 0.51 mJ in page cache and 4.23 mJ on disk, against about 0.84 mJ to compute the same result at width 64.
6. **Does result size matter?** Yes, across the whole range of the break-even.
7. **Does the access pattern matter?** Only through the hit rate. The threshold itself held for all seven patterns.
8. **Is saving energy the same as saving time?** In RAM yes. On disk no: at width 560 storing saves energy above a hit rate of 0.74 and never saves time.
9. **Can it drive a policy?** The gate used 3.2% less energy than the better of recomputing and LRU. LFU was better on several skewed workloads and a clairvoyant policy used 17.8% less.
10. **How far does it generalise?** Not shown. One laptop, one thread, package energy only.

## Negative or unexpected findings

- Session 1 failed its validity rule.
- The disk tier does not meet the bound on its own, and it rests on two cells because the third left the diagnostic range.
- **The registered pattern errors are inflated.** Zipf 1.2, high locality and clustered never fell below the threshold at any tested cache size. The protocol places such a case at 0, which charges 0.52 to each even though storing won at every point, as predicted.
- **The finite-reuse streams on disk were flawed.** Some first requests found keys left from the previous segment, so the hit rate at N = 1 was 0.13 and not 0.
- H8d depends on the background correction.
- Coefficients per FLOP and per byte from GAI-003 gave an error of 0.272, and single-slot costs 0.391.
- Storing every result used the least package energy, but with space for the whole key set; the energy of that memory was not measured.

## Limitations

One machine and one counter without an external meter; DRAM, drive and supply energy not measured (an assumed 5 W drive would move the middle disk threshold from 0.64 to 0.96; an assumed 0.3 nJ per byte would move the middle RAM threshold from 0.52 to 0.69); one thread; results of 4 to 512 KiB; synthetic decoders and one small CNN.

## For GAI-033 and GAI-036

`results/processed/session-2/cost_table_for_GAI-033_GAI-036.csv` holds unit costs, thresholds and break-even reuse counts per tier. Use them as measured values for this machine, not as constants. A controller should (1) calibrate over its own working set, (2) observe its hit rate, (3) add a margin of about 0.05 in memory and 0.1 on a bypassed disk, and (4) carry separate thresholds for energy and latency.
