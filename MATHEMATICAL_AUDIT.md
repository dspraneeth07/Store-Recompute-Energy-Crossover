# Mathematical audit: GAI-008 CacheCross

Costs are per request in one unit. e_c: compute one result. e_w: store it, with eviction and directory update. e_r: look it up and read it.

**Steady state.** S(h) = h e_r + (1 - h)(e_c + e_w). G(h) = S(h) - e_c = e_w - hD with D = e_c + e_w - e_r. G is linear, G(0) = e_w, G(1) = e_r - e_c.

**Proposition 1 (domain).** If e_w > 0 and e_r < e_c then h* = e_w/D lies strictly between 0 and 1. If e_r >= e_c storing does not pay at any h < 1. *Proof.* In the first case G changes sign once. In the second both ends are non-negative and G(0) > 0.

The formula returns h* >= 1 when e_r >= e_c and D > 0, and a negative number when D < 0. The negative value does not mean "always store". The code reports a regime and never clips.

**Reuse form.** m* = e_w/(e_c - e_r) and h* = m*/(1 + m*). *Check.* m*/(1 + m*) = e_w/(e_c - e_r + e_w).

**Finite horizon.** Stored: e_c + e_w + (N - 1)e_r. Recomputed: N e_c. Storing pays when N > 1 + m* = 1/(1 - h*).

**Proposition 2 (common power).** If e_i = P t_i with one P for all three operations, the energy and time break-evens are equal, because P cancels. Energy inferred as time x constant power cannot test an energy break-even.

**Proposition 3 (shift).** If streams cost a constant delta more than S(h), with D > 0, the break-even moves to h* + delta/D.

**Sensitivity.** dh*/de_w = (e_c - e_r)/D^2, dh*/de_c = -e_w/D^2, dh*/de_r = e_w/D^2.

**Holding cost.** A cost rho per request changes the threshold to (e_w + rho)/D. It is not measured here and is reported as a labelled sensitivity.

**Admission.** With selective admission the cost is h e_r + (1 - h)e_c + (writes per request)e_w. The plain h* does not describe that policy.

**What agreement shows.** Prediction and observation use the same counter and the same operations. Agreement shows that unit costs add in a mixed stream on this machine. It is not evidence for a physical law.

Two thousand random cost triples are checked against this algebra in the notebook, and `tests/test_crossover_math.py` covers the edge cases.
