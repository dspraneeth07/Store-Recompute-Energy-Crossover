# Amendment 1 to the GAI-008 protocol: a second, shorter session

Written on 2026-12-20, after session 1 and before any measurement of session 2. The frozen protocol in `PREREGISTRATION.md` is not edited.

## Why

Session 1 was invalid: six of ten blocks passed the validity rule and eight were required (blocks 0, 1, 3 and 5 exceeded the 10% limit on the reference kernel). Under the frozen rule H8 is not identifiable from session 1. Other programs were being shut down during block 1, and a status check overlapped the end of block 3. Details are in `results/DEVIATIONS.md`.

## What was already known

**The estimates of session 1 had been seen when this amendment was written.** In its six valid blocks the mean error of the predicted break-even was 0.063, with a 95% interval of 0.054 to 0.086. The decision to run again follows from the validity rule, but it was not made blind to these values. Readers should weigh session 2 accordingly.

## What changes

| Item | Session 1 | Session 2 |
|---|---|---|
| Seeds | 0 to 9 | 10 to 19 |
| CNN seeds | 0 to 4 | 10 to 14 |
| Rounds per cell | 8 | 4 |

The session is shortened because the machine must stand idle for its whole length. The choice of four rounds used session 1: with only the first four rounds of its valid blocks the interval for the primary error was 0.055 to 0.094, and with only the last four it was 0.053 to 0.093. Estimates for a single seed are noisier with four rounds.

The settings are in `config.session2.yaml`, which differs from `config.yaml` in these three lines only.

## What does not change

Hypotheses, bounds, decision rules, outcome classes, operating points, segment length, estimators, the analysis without background correction, the measurement and analysis code, and every validity limit: 10% on the reference kernel, two cores of median foreign load, zero mismatches, eight valid blocks of ten. No block is repeated.

## Rules for reporting

1. Both sessions are reported. Session 1 stays invalid and its estimates are labelled descriptive.
2. The verdicts come from session 2 alone. The sessions are not pooled for any verdict.
3. If session 2 is also invalid, H8 is reported as not identifiable and this study ends there. A later attempt would be a new study with its own protocol.
4. No status check is made while session 2 runs.
