# Preregistration: GAI-008 CacheCross

| | |
|---|---|
| State | Frozen before any request stream was measured |
| Frozen at | 2026-12-20 |
| sha256 | `670d9fbde42aa8f94a942c63963298cd1e5ba09946dd1f809d9b19ac961e86e6` |

The text between the FROZEN markers, together with `config.yaml`, is hashed. `python -m cachecross.cli hash` (from `src/`) recomputes the digest. The measured session refuses to start if it does not match. Anything that happens differently is written to `results/DEVIATIONS.md`; this block is never edited.

<!-- FROZEN:BEGIN -->
## 1. Question

A stored result can be read back; a discarded one must be computed again. Does a break-even hit rate computed from three separately measured costs (compute, write, read) predict the hit rate at which a running cache starts to save CPU package energy?

The break-even arithmetic is old: the five-minute rule of Gray and Putzolu (1987) already trades memory for processor time. This study tests whether the arithmetic survives contact with measured energy. It proposes no new rule and makes no claim of priority.

## 2. Model

Per request, with hit rate h and net energies e_c (compute one result), e_w (store it, including eviction and the directory update) and e_r (look it up and read it):

    store(h)     = h e_r + (1 - h)(e_c + e_w)
    recompute    = e_c
    gap(h)       = store(h) - recompute = e_w - h D,   D = e_c + e_w - e_r
    h*           = e_w / D

Domain. gap(0) = e_w and gap(1) = e_r - e_c, and the gap is linear, so its two ends decide everything. If e_w > 0 and e_r < e_c the break-even lies strictly between 0 and 1. If e_r >= e_c storing never pays at any hit rate, and h* is then above 1 or, when D < 0, negative; a negative value must not be read as "always store". If e_w <= 0 (a measurement failure, or free storage) storing always pays. h* is never clipped to hide these cases; for computing distances "never pays" is placed at 1 and "always pays" at 0.

Scale. Multiplying all three costs by one factor leaves h* unchanged. Energy estimated as time times an assumed constant power would therefore test a time model and nothing else. Energy here comes only from a validated counter.

Reuse form. One write is repaid after m* = e_w / (e_c - e_r) reuses, and h* = m*/(1 + m*).

Finite horizon. A result requested N times, the first time always a miss, costs e_c + e_w + (N - 1) e_r if stored and N e_c if not. Storing pays when N > N* = 1 + m* = 1/(1 - h*). The first compute and write are counted once. Filling the cache is excluded from steady-state windows; in finite-horizon windows every first request pays it.

Holding cost. Keeping a result costs energy for as long as it is kept. Memory refresh and device standby power lie outside the CPU package and are not measured here. They are treated by a labelled sensitivity calculation, never set to zero silently.

Not in the model: the cost of a failed lookup. It is inside the streams and not inside e_w. The controller windows bound it.

## 3. Hypotheses

Decisions use 95% percentile bootstrap intervals [L, U] over seeds. An error bound b is SUPPORTED if U <= b, REFUTED if L > b, AMBIGUOUS otherwise. A directional hypothesis that a quantity is positive is SUPPORTED if L > 0, REFUTED if U <= 0, AMBIGUOUS otherwise.

**H8 (primary).** The absolute error |h*_predicted - h*_observed|, averaged over the diagnostic cells (Section 5.1), is at most 0.1.

The outcome is also classed as:

- *Validated*: H8 is supported, U <= 0.1 in each of the three tiers separately, and no failure condition holds.
- *Falsified*: any failure condition holds: (1) L > 0.2 in at least two of the three tiers; (2) the model's mean error is not below that of every constant prediction (0, 0.5, 1, and the best constant chosen in hindsight), meaning the interval of the difference does not exclude zero; (3) the slope of observed on predicted break-evens across cells is not above zero; (4) L > 0.1 on these stationary streams.
- *Partially validated*: neither.
- *Not identifiable*: the session is invalid, or fewer than two cells are diagnostic in some tier.

Secondary hypotheses, each with its own rule. They are not corrected for multiplicity, and none can rescue H8.

- **H8a (tier).** For one computation, observed break-evens differ between tiers in the predicted direction for all three pairs of tiers (interval of the difference excludes zero). Refuted if no pair agrees; otherwise ambiguous.
- **H8b (access pattern).** With the hit rate supplied by a stationary model (Section 5.3) instead of observed, the error is larger for the non-stationary patterns (clustered, phase-shifted) than for the five stationary ones.
- **H8c (result size).** At a fixed operation count, the observed break-even is higher for 512 KiB results than for 32 KiB results.
- **H8d (additivity).** Across cells and seeds, the error rises with the departure of measured stream costs from the additive model (Spearman correlation above zero).
- **H8e (finite horizon).** With every key requested exactly N times, the break-even, expressed as (N - 1)/N, is within 0.1 of h*.
- **H8f (calibration context).** Costs measured by repeating one operation on one slot, which stays in the processor caches, predict worse than costs measured over the tier's working set.
- **H8g (energy against latency).** On the bypassed disk, the observed energy break-even lies below the observed latency break-even. The pilot's unit costs suggest this: the processor is nearly idle while it waits.
- **H8h (frozen CNN).** For activations of a frozen CNN the error is at most 0.1.
- **H8i (policy).** The workload-level CacheCross gate costs at most 5% more energy than the better of always recomputing and LRU, averaged over the eight policy workloads.

## 4. Workload

One result is 64 x 512 float32 values (131,072 bytes), computed as relu(X_k A) B from a 64 x 16 code X_k with frozen random A (16 x m) and B (m x 512). The width m sets the cost and leaves the size unchanged. Everything runs on one pinned performance core with one thread. The output buffer is the same for every policy, and results are compared bit for bit with fresh computations; one mismatch invalidates the block.

Three tiers: `ram` (an array in the process), `page_cache` (a local file through the operating system's page cache) and `disk` (a local NVMe file with the page cache bypassed and write-through on). Each holds 4096 results (512 MiB, about 14 times the L3 cache). `page_cache` and `disk` are the warm and cold forms of the same device. GPU memory is not used and not simulated.

## 5. Design

Ten seeds (0 to 9), one block per seed. The seed sets codes, weights, streams and all orders. Groups are shuffled within a block. Inside a cell every condition is measured in 0.25 s segments arranged in 8 complete rounds, each round in a new random order and opened by an idle segment.

**5.1 Primary cells.** Each tier at three widths chosen from the pilot for predicted break-evens near 0.25, 0.50 and 0.75, plus one width (64) shared by all tiers. In every cell, separately: compute alone, write alone and read alone, each over the tier's whole working set and through the same code path the streams use (calibration); the same three on a single slot ("hot"); always recompute, twice per round; and streams at hit rates 0, 0.1, ..., 1. The cache is FIFO and full. With probability h a request asks for a key drawn uniformly from those now stored, otherwise for the next key of a cycle twice as long as the cache, which FIFO order guarantees is absent. Lookups are real and the realised hit rate is recorded and used. A cell is *diagnostic* if its predicted break-even lies in [0.1, 0.9]; this uses the prediction only. H8 uses the diagnostic cells among the nine tier-specific ones.

**5.2 Result size.** RAM, results of 16, 64 and 256 rows with widths 64, 16 and 4, so the operation count is constant; 512 MiB stored in each case.

**5.3 Access patterns.** RAM, LRU, 4096 keys, capacity 5% to 100% of the keys, 16,000 warm-up and 100,000 timed requests: uniform, Zipf 0.8, Zipf 1.2, high locality (90% of requests to 5% of keys), low locality (60% to 40%), clustered (bursts within 2% of the keys) and phase-shifted (Zipf 1.2, uniform, Zipf 1.2 on other keys, uniform). The stationary hit-rate model is the Che approximation with key frequencies from 200,000 earlier requests of the same law, or of the first phase only for the phase-shifted stream. The error is computed twice: at the realised hit rate and at the modelled one.

**5.4 Policies.** RAM and disk, four workloads each (skewed, flat, shifting, and mixed compute costs): always recompute; store everything; LRU; LFU; the CacheCross gate, which opens when the hit rate seen by a key-only directory in the last epoch exceeds h*; CacheCross admission, which stores a key only after ceil(m*) earlier requests for it; and a clairvoyant comparator (Belady's rule with bypass) that sees the future and is an upper-bound comparator, not a policy. Both CacheCross policies use h* and m* from the calibration of the same seed and never see evaluation costs. The directory work of each policy is also timed alone.

**5.5 Finite horizon.** RAM and disk at the highest break-even: every key requested N times, N in {1, 2, 3, 4, 5, 6, 8, 12}.

**5.6 Frozen CNN.** Seeds 0 to 4. A three-block CIFAR-10 network trained once before this protocol was frozen (77.2% test accuracy), its activations after the first block (32 KiB) and the third (4 KiB) stored or recomputed per image, in all three tiers.

## 6. Measurement

Energy is CPU package energy from the on-chip RAPL counter, read through the Windows Energy Meter Interface with the instrument of companion study GAI-001, used only if the sensor passes its load-response check. It excludes the DRAM modules, the SSD, the display and the power supply. If no sensor passes, the study stops; no other quantity is ever reported as energy.

Net energy. In each block a straight line is fitted through the idle segments: power = floor + slope x (cores kept busy by other programs). Net energy of a segment is its energy minus that line times its duration, never clipped at zero. The segments of a condition are pooled into joules per request. Time is wall time per request.

Validity. A block is valid if the energy per call of a fixed eight-thread matrix product varies by at most 10% over eight 2 s windows at both ends of the block, the median load from other programs is at most two cores, and no stored result differs from its recomputation. The session is valid if at least 8 of 10 blocks are valid. Only valid blocks are analysed. No block is repeated. The session starts only when no browser runs and system load is below 15%.

## 7. Analysis

Costs are averaged over seeds; the prediction and the observed break-even are then computed from the averages. The observed break-even is the zero of the linear interpolation of the least-squares non-increasing fit to gap(h). The bootstrap resamples seeds 10,000 times and repeats all of this with the same resamples for every quantity. If a stream never crosses, the cell is kept and placed at 1 or 0 (Section 2). Nothing is dropped after its outcome is seen.

Reported with the primary result and unable to replace it: the error of a single seed's calibration; the lowest raw crossing and their number; the zero of a straight-line fit; gross energy; predictions from the FLOP and byte coefficients of companion study GAI-003; and a complete second analysis **without the background correction** (median idle power, median segment power). Verdicts that differ between the two analyses are listed in the paper.

Modelled sensitivities, labelled as such: assumed DRAM transfer energy of 0.1 and 0.3 nJ per byte, assumed SSD active power of 2 and 5 W, and assumed DRAM holding power of 0.1, 0.2 and 0.4 W per GiB.

The analysis code returned the planted verdict in three simulated worlds (rule true; misses cost more in streams than alone; break-even unrelated to unit costs) before this protocol was frozen.

## 8. Pilot

Seeds 100 to 104 measured only compute, write and read alone. No request stream was replayed at full size, so no break-even was seen. A toy software test with 256 slots and 0.03 s segments did replay streams; it checks code, and its numbers were not used. The pilot fixed the widths, showed that single 1 s windows were too noisy (idle power 10 to 25 W with bursts from other programs), and chose between six estimators by split-half agreement of unit costs: the background correction had the lowest split-half error in every tier (0.09 to 0.10, against 0.10 to 0.17).

Known weakness found in the pilot: during disk segments the system attributes about 0.2 more cores to "other programs" than during compute segments. Part of this is our own input and output. The correction may therefore understate disk costs by roughly 10 to 15%. This is why the uncorrected analysis is mandatory.

Sample size. The standard deviation of one seed's predicted threshold was 0.04 to 0.11 in the chosen cells. Assuming equal noise in the observation and averaging three cells per tier, ten seeds give a half-width of about 0.035 for a tier, one third of the bound.

## 9. Changes from the draft of 2026-11-08, all before any stream was measured

| Draft | This protocol | Reason |
|---|---|---|
| Time x 65 W allowed as a fallback | Validated counter required | A constant factor cancels in h* |
| One operating point with h* expected near 0 | Three per tier from the pilot | Near 0 the test cannot fail |
| Hits drawn at random, independent of cache content | A real cache with real lookups | The study is about a running cache |
| Unit costs on slot 0 | Over the tier's working set; slot 0 kept as H8f | One slot sits in the processor caches and is not the tier |
| Mean of per-seed errors | Error of seed-averaged costs; per-seed error also reported | One seed's threshold carries sensor noise of 0.04 to 0.11 |
| Seeds without a crossing dropped | Kept and charged | Dropping them favours the hypothesis |
| Two threads, ascending order, one idle window | One pinned core, shuffled rounds, idle segment per round | Drift and bursts |
| RAM only | RAM, page cache, disk; patterns, policies, sizes, horizons, CNN | Scope of the question |

Limits stated in advance: one laptop, one CPU package counter, synthetic decoders and one small CNN, 4 to 512 KiB results, one thread. Nothing here is a universal constant, and nothing here concerns general intelligence.
<!-- FROZEN:END -->
