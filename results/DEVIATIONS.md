# Deviations and events, GAI-008

All times are IST, 2026-12-20. The protocol was frozen and published before session 1.

## Before the freeze

1. The first pilot attempt was refused by the energy sensor check (a load step of only 15.87 W on a noisy idle). No window was measured. The check was changed to eight unpinned threads with up to four logged attempts, and the pilot was then run. The log of the refused attempt was overwritten by the log of the successful one.

## Session 1

2. **Session 1 is invalid.** Six of ten blocks were valid; the protocol requires eight. Blocks 0, 1, 3 and 5 exceeded the 10% limit on the variation of the reference kernel (0.121, 0.129, 0.108, 0.113). No block was repeated and no limit was changed. By the frozen rule H8 is **not identifiable** and every secondary hypothesis is returned as ambiguous. Estimates from the six valid blocks are descriptive only.
3. At about 10:05, during block 1, other programs were shut down on the machine (nine containers, Docker Desktop, two development servers, Teams, OneDrive). This may have disturbed block 1.
4. A status check read the session log at 11:11:34, about 20 s before block 3 was saved (11:11:55), so it overlapped the closing reference windows of that block. Three of those four windows show 1.5 to 2.7 cores of load from other programs. The check, or the use of the machine around it, may have caused the failure of block 3 (0.108 against a limit of 0.10).
5. Block 5 failed with little load from other programs (median 0.18 cores). Its first reference window at each end ran faster than the rest, as expected when a processor leaves idle. The cause was not tested.
6. Blocks 0 to 4 hold 3476 windows and blocks 5 to 9 hold 2792. This is by design: the CNN part uses seeds 0 to 4.

The estimates of session 1 were seen from 13:11 onward, before any decision about a second session. A second session, if run, must be declared as an amendment before it starts, use new seeds, and be reported together with session 1.

## Session 2

7. Session 2 ran under `AMENDMENT-1.md`, published at 13:35 before its first window. It waited until the browser was closed (about 13:46) and ended at about 16:05. All ten blocks were valid (reference variation 0.015 to 0.086) and no block was repeated.
8. The session log was not read while the session ran. The author typed one message on the machine during it.

## After session 2

9. `src/cachecross/reporting.py` was written after both sessions. It draws figures and writes `metrics.json`. It adds three counts that are labelled post hoc: correct store or recompute choices, the cost of streams relative to the sum of unit costs, and the same choices for the access patterns. Adding it changes the digest of the source folder; the code that measured and decided has the digest recorded in both `session.json` files.
10. Two design defects were found while writing up. Zipf 1.2, high locality and clustered streams never fell below the threshold at any cache size, so their registered crossing is placed at 0 by rule and the error of H8b is inflated. Finite-reuse streams on disk could begin with keys left from the previous segment (hit rate 0.13 at N = 1 where 0 was intended). Verdicts were left as the protocol gives them.
