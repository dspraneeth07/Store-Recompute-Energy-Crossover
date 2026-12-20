# Literature review: GAI-008 CacheCross

Audit date: 2026-12-20. Written before any GAI-008 measurement; it contains no results of this study. Each entry was checked online against a primary record: Crossref DOI metadata (api.crossref.org), a proceedings page (usenix.org), an author's page, or an arXiv record. Keys match `paper/references.bib`. The bibliography holds 52 entries. Twelve are copied unchanged from the bibliography of the earlier studies, one is the author's own GAI-003 preprint, and 39 are new. The total is above the 35 to 45 target because the measurement sources were already held.

"Depth read" uses four levels. "Full text, targeted" means the full text was obtained and searched for the energy, break-even and method passages, not read line by line. "Abstract" means the abstract only. "Metadata" means the bibliographic record only, so any description of content is the standard one and is marked as such. "Repository audit" means the depth was set in the GAI-001 or GAI-003 `LITERATURE_AUDIT.md`, and the description here comes from that audit.

Study recap. A request stream can be served by storing results, at a cost per request of h e_r + (1 - h)(e_c + e_w), or by recomputing, at e_c. Setting the two equal gives the break-even hit rate h* = e_w / (e_c + e_w - e_r). The same point can be written as m* = e_w / (e_c - e_r) reuses per write, or N* = 1 + m* requests per stored item, with h* = m* / (1 + m*). These hold only when e_c > e_r. GAI-008 measures e_c, e_w and e_r in isolation with the CPU-package energy counter (Windows Energy Meter Interface, Intel Core Ultra 9 275HX), predicts h*, and then measures the break-even in replayed streams. Three serving paths are used: RAM, a local file served from the OS page cache, and a local NVMe file with the page cache bypassed. Access patterns, LRU and LFU, a threshold-based admission controller, item size, a frozen-CNN feature cache, and the gap between the energy and latency break-evens are also tested.


## 1. Break-even rules for keeping data

### gray1987five
- Title: The 5 Minute Rule for Trading Memory for Disc Accesses and the 10 Byte Rule for Trading Memory for CPU Time
- Authors: Jim Gray, Franco Putzolu
- Venue: Proceedings of the 1987 ACM SIGMOD International Conference on Management of Data, 395 to 398, 1987
- DOI: 10.1145/38713.38755
- Problem studied: When should an item stay in main memory, and when is memory worth spending to save processor time?
- Method: Price ratios of processors, memory and disc accesses.
- Finding: An item accessed about every five minutes or more often should be memory resident, and it makes economic sense to spend ten bytes of memory to save one instruction per second. The abstract states that the results depend on current price ratios.
- Relation to GAI-008: The origin of the break-even argument. The second rule is already a store-against-compute rule, so GAI-008 cannot present that idea as new.
- What GAI-008 can add: Measured joules in place of prices, and a test of the prediction in a replayed stream.
- Depth read: Abstract.

### graefe2009five
- Title: The Five-Minute Rule 20 Years Later (and How Flash Memory Changes the Rules)
- Authors: Goetz Graefe
- Venue: Communications of the ACM 52(7), 48 to 59, 2009
- DOI: 10.1145/1538788.1538805
- Problem studied: The rule with flash placed between RAM and disk.
- Method: Updated price and performance ratios.
- Finding: The single rule becomes a set of rules, one for each adjacent pair of levels. Standard description; the record's abstract is one line.
- Relation to GAI-008: Precedent for one break-even per storage path.
- What GAI-008 can add: An energy break-even for each of three serving paths on one machine.
- Depth read: Abstract (one line).

### appuswamy2019five
- Title: The Five-Minute Rule 30 Years Later and Its Impact on the Storage Hierarchy
- Authors: Raja Appuswamy, Goetz Graefe, Renata Borovica-Gajic, Anastasia Ailamaki
- Venue: Communications of the ACM 62(11), 114 to 120, 2019
- DOI: 10.1145/3318163
- Problem studied: How the break-even interval has moved with newer DRAM, SSD and disk.
- Method: The same economic formula with newer prices and device rates.
- Finding: A search excerpt of the article gives a DRAM to SSD break-even interval that grew about tenfold between 2007 and 2018. The figure was not checked in the article itself and should not be quoted from here.
- Relation to GAI-008: Shows that such thresholds are tied to hardware and date.
- What GAI-008 can add: One dated, hardware-specific energy threshold, stated as such.
- Depth read: Abstract (one line) and search excerpt.

### zhang2026five
- Title: Five-Minute Rule 40 Years Later: A First-Principles Revisit for Modern Memory Hierarchy
- Authors: Tong Zhang, Vikram Sharma Mailthody, Fei Sun, Linsen Ma, Chris J. Newburn, Teresa Zhang, Yang Liu, Jiangpeng Li, Hao Zhong, Wen-Mei Hwu
- Venue: 2026 ACM/IEEE 53rd Annual International Symposium on Computer Architecture (ISCA), 228 to 242, 2026
- DOI: 10.1109/ISCA66397.2026.00031 (arXiv 2511.03944)
- Problem studied: The rule once host cost, DRAM bandwidth and SSD device limits are included.
- Method: Analytical cost model plus a calibrated SSD simulator.
- Finding: The authors report that the DRAM to flash threshold falls from minutes to a few seconds for GPU hosts with very high-IOPS SSDs. A search of the arXiv text for energy, joule, watt and power found no energy version of the rule.
- Relation to GAI-008: The most recent revisit, and still priced in money.
- What GAI-008 can add: The host-side energy cost of reads and writes, measured.
- Depth read: Full text, targeted (arXiv version).


## 2. Memoization and its energy

### michie1968memo
- Title: "Memo" Functions and Machine Learning
- Authors: Donald Michie
- Venue: Nature 218(5136), 19 to 22, 1968
- DOI: 10.1038/218019a0
- Problem studied: Functions that remember their own results. Standard description.
- Method: Conceptual proposal. Standard description.
- Finding: The usual origin of the term memoization.
- Relation to GAI-008: Historical source for option A.
- What GAI-008 can add: Nothing to the technique.
- Depth read: Metadata.

### suresh2015intercepting
- Title: Intercepting Functions for Memoization: A Case Study Using Transcendental Functions
- Authors: Arjun Suresh, Bharath Narasimha Swamy, Erven Rohou, André Seznec
- Venue: ACM Transactions on Architecture and Code Optimization 12(2), 2015
- DOI: 10.1145/2751559
- Problem studied: Memoizing pure library functions without source code.
- Method: Linker-level interception, evaluated on x86-64 and ARM Cortex-A9.
- Finding: Gains of up to 50% on Intel Ivy Bridge and up to 10% on ARM Cortex-A9 on standard benchmarks that call the functions heavily.
- Relation to GAI-008: Function-level memoization measured in time. The gain depends on call cost against lookup cost.
- What GAI-008 can add: The same comparison in energy, with a predicted threshold.
- Depth read: Abstract. The full text could not be opened, so whether it states a profitability condition was not checked.

### citron2005look
- Title: "Look It Up" or "Do the Math": An Energy, Area, and Timing Analysis of Instruction Reuse and Memoization
- Authors: Daniel Citron, Dror G. Feitelson
- Venue: Power-Aware Computer Systems, Lecture Notes in Computer Science, 101 to 116, Springer, 2005
- DOI: 10.1007/978-3-540-28641-7_8
- Problem studied: Whether on-chip tables that store instruction results pay for their own energy, area and delay.
- Method: Energy, area and timing analysis of lookup tables on SPEC CPU2000 workloads.
- Finding: With well-chosen tables, reuse can be exploited at small penalty. Confidence counters that filter out instructions with failed lookups cut energy further. The paper identifies the conditions under which memoization is beneficial.
- Relation to GAI-008: The closest precedent for asking when looking up costs less energy than computing. The confidence counters are an early admission filter driven by lookup success.
- What GAI-008 can add: Software-level caching of large results on a commercial CPU, with counter-based energy and a stream-level check of the prediction.
- Depth read: Abstract, from the publisher's page.

### li2005exploiting
- Title: Exploiting a Computation Reuse Cache to Reduce Energy in Network Processors
- Authors: Bengu Li, Ganesh Venkatesh, Brad Calder, Rajiv Gupta
- Venue: High Performance Embedded Architectures and Compilers, Lecture Notes in Computer Science, 251 to 265, Springer, 2005
- DOI: 10.1007/11587514_17
- Problem studied: Caching query answers as an energy device and not as a latency device.
- Method: Simulation with the Nepsim energy models, extended for the reuse cache. Workloads are IP lookup, packet classification and NAT.
- Finding: Hit rates between 52% and 89% for a 64-entry cache. Combined with fetch gating, 17% to 38% energy savings for the micro-engines.
- Relation to GAI-008: Result caching evaluated by energy, with hit rates reported, twenty years ago.
- What GAI-008 can add: Measured energy, and a test of where the saving changes sign.
- Depth read: Full text, targeted.

### agosta2011dynamic
- Title: Dynamic Memoization for Energy Efficiency in Financial Applications
- Authors: Giovanni Agosta, Marco Bessi, Eugenio Capra, Chiara Francalanci
- Venue: 2011 International Green Computing Conference and Workshops, 1 to 8, 2011
- DOI: 10.1109/IGCC.2011.6008559
- Problem studied: Cutting software energy by tabulating pure functions automatically.
- Method: Prototype that identifies pure functions and stores the results of the most frequent calls, tested on financial functions.
- Finding: Average savings of 74% in energy and 79% in time.
- Relation to GAI-008: Software memoization evaluated for energy. Choosing the most frequent invocations is a selection rule based on reuse.
- What GAI-008 can add: A threshold predicted from separately measured unit energies, and the region where storing loses.
- Depth read: Abstract.

### agosta2012automatic
- Title: Automatic Memoization for Energy Efficiency in Financial Applications
- Authors: Giovanni Agosta, Marco Bessi, Eugenio Capra, Chiara Francalanci
- Venue: Sustainable Computing: Informatics and Systems 2(2), 105 to 115, 2012
- DOI: 10.1016/j.suscom.2012.02.002
- Problem studied: The journal paper that follows the 2011 conference paper.
- Method: Memoization without source refactoring, per a search excerpt.
- Finding: A search excerpt of the abstract gives average savings of 49% in energy and 47% in time. No abstract was found in OpenAlex, so these two numbers are not confirmed at a primary source and should not be quoted.
- Relation to GAI-008: As above. The related doctoral thesis (see the not-cited list) describes a trade-off module, and it may contain an energy criterion.
- What GAI-008 can add: To be settled after the full paper is read.
- Depth read: Metadata and search excerpt.

### pinto2018memoization
- Title: Memoization for Saving Energy in Android Applications: When and How to Do It
- Authors: Adriano Pinto, Marco Couto, Jácome Cunha
- Venue: Author manuscript, listed by the authors as submitted. The copy carries a 2018 conference template.
- URL: https://docentes.fct.unl.pt/jmc-cunha/publications/memoization-saving-energy-android-applications-when-and-how-di-it
- Problem studied: When memoizing a method saves energy on a phone.
- Method: 18 methods, with and without memoization, 25 repetitions, 10 to 50 invocations, energy from the Trepn profiler on one phone.
- Finding: 13 methods used less energy, 3 were unpredictable and 2 used more. Gains tended to grow with the number of invocations for the methods suited to memoization.
- Relation to GAI-008: A direct precedent for varying the number of calls and finding methods on both sides of the break-even.
- What GAI-008 can add: A predicted break-even. The manuscript classifies methods after measuring both versions and does not predict a threshold from unit costs.
- Depth read: Full text, targeted.

### besnard2019framework
- Title: A Framework for Automatic and Parameterizable Memoization
- Authors: Loïc Besnard, Pedro Pinto, Imane Lasri, João Bispo, Erven Rohou, João M. P. Cardoso
- Venue: SoftwareX 10, article 100322, 2019
- DOI: 10.1016/j.softx.2019.100322
- Problem studied: Automatic memoization of C and C++ functions.
- Method: Source-to-source compiler plus a memoization library, with execution time and energy reported for four benchmarks.
- Finding: The abstract states an impact on time and energy without numbers. A search excerpt says energy was read with a tool based on Intel RAPL counters and tabulated by table size and update policy. This was not confirmed in the paper.
- Relation to GAI-008: Probably the closest match in instrument: CPU energy of software memoization.
- What GAI-008 can add: A predicted and then tested break-even, storage paths other than RAM, and controlled hit rates. This is conditional on reading the full text.
- Depth read: Abstract and search excerpt.


## 3. Storing against recomputing

### akturk2017amnesiac
- Title: AMNESIAC: Amnesic Automatic Computer
- Authors: Ismail Akturk, Ulya R. Karpuzcu
- Venue: Proceedings of ASPLOS 2017, 811 to 824, 2017
- DOI: 10.1145/3037697.3037741
- Problem studied: Recomputing data instead of storing and loading it, to save energy.
- Method: Proof-of-concept design for energy-efficient recomputation.
- Finding: Recomputing data can use less energy than storing and retrieving it. The paper sets out practical limits and design guidelines.
- Relation to GAI-008: The same question at the level of individual loads.
- What GAI-008 can add: Coarse results (arrays and features), write cost and reuse count, on unmodified hardware.
- Depth read: Abstract.

### akturk2021trading
- Title: Trading Computation for Communication: A Taxonomy of Data Recomputation Techniques
- Authors: Ismail Akturk, Ulya R. Karpuzcu
- Venue: IEEE Transactions on Emerging Topics in Computing 9(1), 496 to 506, 2021
- DOI: 10.1109/TETC.2018.2883286 (arXiv 1709.06555)
- Problem studied: When recomputation is more energy efficient than a load.
- Method: Taxonomy plus a characterisation with a compiler pass that uses a probabilistic energy cost per load, built from cache hit and miss rates and energy-per-instruction estimates.
- Finding: The energy of the avoided load sets the budget for recomputation, so the answer depends on where the data sit in the memory hierarchy.
- Relation to GAI-008: States the condition e_c < e_r as an energy budget and links it to the memory level. That part of the argument is established.
- What GAI-008 can add: The write term and reuse count, which turn a per-load condition into a hit-rate threshold, and measurement in place of estimated energies.
- Depth read: Full text, targeted (arXiv version).

### adams2009maximizing
- Title: Maximizing Efficiency by Trading Storage for Computation
- Authors: Ian F. Adams, Darrell D. E. Long, Ethan L. Miller, Shankar Pasupathy, Mark W. Storer
- Venue: Workshop on Hot Topics in Cloud Computing (HotCloud 09), 2009
- URL: https://www.usenix.org/conference/hotcloud-09/maximizing-efficiency-trading-storage-computation
- Problem studied: Whether rarely used data should be kept or regenerated from provenance.
- Method: Conceptual cost comparison and one worked example. No experiments.
- Finding: Storage cost (cost per bit times bits) is set against recomputation cost (computation plus miss penalty, times likelihood of reuse). Energy is named as a cost that could be itemised but is not modelled.
- Relation to GAI-008: The same decision with reuse likelihood as the variable, in money and at archive scale.
- What GAI-008 can add: The energy item, measured, at short time scales and without a capacity rent.
- Depth read: Full text, targeted (HTML version). The USENIX citation record misprints the first author's name; the paper's own byline is used.

### yuan2010cost
- Title: A Cost-Effective Strategy for Intermediate Data Storage in Scientific Cloud Workflow Systems
- Authors: Dong Yuan, Yun Yang, Xiao Liu, Jinjun Chen
- Venue: 2010 IEEE International Symposium on Parallel and Distributed Processing (IPDPS), 1 to 12, 2010
- DOI: 10.1109/IPDPS.2010.5470453
- Problem studied: Which intermediate datasets of a workflow to keep under pay-per-use pricing.
- Method: Intermediate data dependency graph, Amazon's cost model and an astrophysics workflow.
- Finding: Selective storage reduces the total workflow cost.
- Relation to GAI-008: Store-or-recompute for intermediate results, with dependencies between datasets, in money.
- What GAI-008 can add: An energy version for independent items. Dependency chains are outside the study.
- Depth read: Abstract.

### xin2018helix
- Title: HELIX: Holistic Optimization for Accelerating Iterative Machine Learning
- Authors: Doris Xin, Stephen Macke, Litian Ma, Jialin Liu, Shuchen Song, Aditya Parameswaran
- Venue: Proceedings of the VLDB Endowment 12(4), 446 to 460, 2018
- DOI: 10.14778/3297753.3297763
- Problem studied: Which intermediates to cache, reuse or recompute between iterations of a machine-learning workflow.
- Method: Reuse cast as a max-flow problem; caching shown to be NP-hard and handled with heuristics.
- Finding: Run time falls by up to 19 times against earlier systems on four applications.
- Relation to GAI-008: Store-or-recompute for machine-learning intermediates is an existing systems problem with run time as the objective.
- What GAI-008 can add: Energy as the objective, for a single step.
- Depth read: Abstract.

### adhinarayanan2015greenness
- Title: On the Greenness of In-Situ and Post-Processing Visualization Pipelines
- Authors: Vignesh Adhinarayanan, Wu-Chun Feng, Jonathan Woodring, David Rogers, James Ahrens
- Venue: 2015 IEEE International Parallel and Distributed Processing Symposium Workshop, 880 to 887, 2015
- DOI: 10.1109/IPDPSW.2015.132
- Problem studied: Energy of writing simulation data for later use against processing it in place.
- Method: Head-to-head power and energy comparison on a proxy heat-transfer simulation.
- Finding: The in-situ pipeline used 43% less energy under a realistic I/O load. Only 9% of total energy was saved by less off-chip data movement; the rest came from less idle time.
- Relation to GAI-008: A warning that storage energy on a real machine can be mostly time at idle power. GAI-008 must say whether e_w and e_r include idle package power while waiting for NVMe.
- What GAI-008 can add: Results with and without idle subtraction for each path.
- Depth read: Abstract.

### chen2016training
- Title: Training Deep Nets with Sublinear Memory Cost
- Authors: Tianqi Chen, Bing Xu, Chiyuan Zhang, Carlos Guestrin
- Venue: arXiv preprint 1604.06174, 2016
- URL: https://arxiv.org/abs/1604.06174
- Problem studied: Training under limited memory.
- Method: Store activations at about sqrt(n) layers and recompute the rest.
- Finding: Activation memory of order sqrt(n) for about one extra forward pass per mini-batch.
- Relation to GAI-008: The standard recompute-instead-of-store method in deep learning. Memory is the objective, and the setting is one training step and not a request stream.
- What GAI-008 can add: The case of many reuses, with energy as the objective.
- Depth read: Repository audit (abstract).

### patil2022poet
- Title: POET: Training Neural Networks on Tiny Devices with Integrated Rematerialization and Paging
- Authors: Shishir G. Patil, Paras Jain, Prabal Dutta, Ion Stoica, Joseph Gonzalez
- Venue: Proceedings of the 39th International Conference on Machine Learning, PMLR 162, 17573 to 17583, 2022
- URL: https://proceedings.mlr.press/v162/patil22b.html
- Problem studied: For each tensor, whether to keep it in RAM, recompute it or page it to flash, so as to minimise energy under memory and run-time limits.
- Method: Mixed-integer program fed with profiled per-operator compute, page-in and page-out energies, on Cortex-M, Cortex-A and Jetson devices.
- Finding: Recomputing cheap operations saves energy, while paging is cheaper than recomputing for compute-heavy layers.
- Relation to GAI-008: The closest work in logic. It profiles unit energies of computing, writing and reading, then uses them to choose between storing and recomputing for energy.
- What GAI-008 can add: A stream with a hit rate and many reuses, a closed-form threshold that is itself the tested object, a non-zero cost for the RAM path, a comparison of page cache against NVMe, and an x86 CPU.
- Depth read: Repository audit (full text).

### reddy2026recomputation
- Title: Activation Recomputation Trades Energy for Memory: A Preregistered Test of the Compute-Memory Energy Balance on a CPU
- Authors: Dhadi Sai Praneeth Reddy
- Venue: Preprint, 2026
- URL: https://github.com/dspraneeth07/Recomputation-Energy-Tradeoff
- Problem studied: Whether a linear compute-memory energy rule predicts when activation recomputation saves energy in training.
- Method: Preregistered CPU energy measurement of recomputation strategies (GAI-003).
- Finding: See that paper; results are not restated here.
- Relation to GAI-008: Prior work by the same author. It concerns activations inside a training step. GAI-008 concerns many reuses across a request stream.
- What GAI-008 can add: The write and reuse terms, and storage paths outside RAM.
- Depth read: Own work (repository).


## 4. Cache theory: replacement, hit rate, admission and online rules

### belady1966study
- Title: A Study of Replacement Algorithms for a Virtual-Storage Computer
- Authors: L. A. Belady
- Venue: IBM Systems Journal 5(2), 78 to 101, 1966
- DOI: 10.1147/sj.52.0078
- Problem studied: Which block to evict from a limited memory.
- Method: Comparison of replacement rules. Standard description.
- Finding: The usual source for the offline rule that evicts the block used furthest in the future, the reference bound on hit rate. Standard description.
- Relation to GAI-008: The offline bound for LRU and LFU. Zhu and Zhou (2005) show that the fewest misses need not mean the least energy.
- What GAI-008 can add: Nothing to the theory.
- Depth read: Abstract; the rule itself from its standard description.

### karlin1988competitive
- Title: Competitive Snoopy Caching
- Authors: Anna R. Karlin, Mark S. Manasse, Larry Rudolph, Daniel D. Sleator
- Venue: Algorithmica 3(1 to 4), 79 to 119, 1988
- DOI: 10.1007/BF01762111
- Problem studied: Online decisions between paying repeatedly and paying once, without knowing the future. Standard description.
- Method: Competitive analysis. Standard description.
- Finding: A usual source for the rent-or-buy (ski-rental) argument: wait until the repeated cost equals the one-time cost, and the total is at most twice the optimum. Standard description.
- Relation to GAI-008: An admission controller that stores an item after a set number of requests is a rent-or-buy rule. Here e_w is the purchase and e_c - e_r is the rent saved at each reuse.
- What GAI-008 can add: An empirical check of such a rule with measured energies. No competitive guarantee may be claimed without a proof for the rule actually used.
- Depth read: Metadata.

### breslau1999web
- Title: Web Caching and Zipf-like Distributions: Evidence and Implications
- Authors: Lee Breslau, Pei Cao, Li Fan, Graham Phillips, Scott Shenker
- Venue: IEEE INFOCOM '99, 126 to 134, 1999
- DOI: 10.1109/INFCOM.1999.749260
- Problem studied: Whether web requests follow Zipf's law, and what that implies for caches.
- Method: Proxy traces and an independent-reference model.
- Finding: Requests follow a Zipf-like law whose exponent varies from trace to trace, and independent references with such popularity reproduce the observed asymptotic hit-ratio behaviour.
- Relation to GAI-008: Justifies the Zipf workload and the practice of testing several exponents.
- What GAI-008 can add: Nothing on popularity laws.
- Depth read: Abstract.

### che2002hierarchical
- Title: Hierarchical Web Caching Systems: Modeling, Design and Experimental Results
- Authors: Hao Che, Ye Tung, Zhijun Wang
- Venue: IEEE Journal on Selected Areas in Communications 20(7), 1305 to 1314, 2002
- DOI: 10.1109/JSAC.2002.801752
- Problem studied: Design and performance of cache hierarchies.
- Method: An approximation for LRU hit rates, as described by Fricker et al. (2012).
- Finding: A simple estimate of the LRU hit rate from item popularities.
- Relation to GAI-008: Lets the LRU hit rate be computed from popularity and capacity before a run, so that a stream can be placed on either side of h* in advance.
- What GAI-008 can add: Nothing to the approximation.
- Depth read: Metadata, plus the description in fricker2012versatile.

### fricker2012versatile
- Title: A Versatile and Accurate Approximation for LRU Cache Performance
- Authors: Christine Fricker, Philippe Robert, James Roberts
- Venue: arXiv preprint 1202.3974, 2012
- URL: https://arxiv.org/abs/1202.3974
- Problem studied: Why the approximation of Che et al. works so well.
- Method: Mathematical analysis.
- Finding: Explains its accuracy, including in settings where the original intuition does not apply.
- Relation to GAI-008: Supports using the approximation for the uniform and Zipf streams. The clustered and phase-shifted streams are not independent references, so their hit rates should come from simulation.
- What GAI-008 can add: Nothing to the theory.
- Depth read: Abstract.

### einziger2017tinylfu
- Title: TinyLFU: A Highly Efficient Cache Admission Policy
- Authors: Gil Einziger, Roy Friedman, Ben Manes
- Venue: ACM Transactions on Storage 13(4), 1 to 31, 2017
- DOI: 10.1145/3149371
- Problem studied: Whether a new item is worth admitting at the expense of the eviction candidate.
- Method: Compact approximate frequency counts over recent accesses, tested by simulation on synthetic and real traces.
- Finding: Frequency-based admission improves the performance of several replacement policies.
- Relation to GAI-008: Admission control by estimated reuse is established. The GAI-008 controller differs only in comparing expected reuse with m* instead of with another item.
- What GAI-008 can add: An energy-valued admission threshold and its measured effect.
- Depth read: Abstract.


## 5. Energy-aware caching

### zhu2005power
- Title: Power-Aware Storage Cache Management
- Authors: Qingbo Zhu, Yuanyuan Zhou
- Venue: IEEE Transactions on Computers 54(5), 587 to 602, 2005
- DOI: 10.1109/TC.2005.82
- Problem studied: Cache replacement that lets disks stay in low-power states longer.
- Method: Offline energy-optimal replacement by dynamic programming, two online policies (PA-LRU and PB-LRU) and simulation.
- Finding: Up to 22% more disk energy saved than LRU, with better response time. An energy-aware offline greedy rule is more energy-efficient than Belady's rule.
- Relation to GAI-008: Energy-aware replacement is about twenty years old.
- What GAI-008 can add: Recomputation as the miss path. No new replacement policy is proposed.
- Depth read: Abstract.

### choi2012network
- Title: In-Network Caching Effect on Optimal Energy Consumption in Content-Centric Networking
- Authors: Nakjung Choi, Kyle Guan, Daniel C. Kilper, Gary Atkinson
- Venue: 2012 IEEE International Conference on Communications (ICC), 2889 to 2894, 2012
- DOI: 10.1109/ICC.2012.6364320
- Problem studied: Storing content at routers against transporting it again, for least energy.
- Method: Energy model with linear and nonlinear programs and reported equipment efficiencies.
- Finding: Savings are largest for very popular content and small catalogues, and energy-proportional caching is critical to the gain.
- Relation to GAI-008: An energy balance in which popularity decides whether caching pays, with transport in the place of computation.
- What GAI-008 can add: Direct measurement, and computation as the alternative.
- Depth read: Abstract.

### sziklay2025energy
- Title: Energy Efficiency of Cache Eviction Algorithms for Zipf-Distributed Objects
- Authors: Emese Sziklay, Tamás Jursonovics
- Venue: Lecture Notes in Electrical Engineering, 231 to 244, Springer, 2025
- DOI: 10.1007/978-981-96-6034-6_16 (arXiv 2503.02504)
- Problem studied: The processing cost of cache eviction algorithms on Zipf requests.
- Method: Total CPU time used as a stand-in for energy, for LFU, perfect LFU and a variant with admission.
- Finding: The admission variant has a high hit ratio and low CPU time. The authors name RAPL measurement of cache algorithms as future work.
- Relation to GAI-008: A reminder that the bookkeeping of the policy itself has a cost.
- What GAI-008 can add: Counter-based energy for LRU and LFU streams. CPU time must not be reported as energy.
- Depth read: Full text, targeted (arXiv version).


## 6. Caching in machine-learning serving

### crankshaw2017clipper
- Title: Clipper: A Low-Latency Online Prediction Serving System
- Authors: Daniel Crankshaw, Xin Wang, Giulio Zhou, Michael J. Franklin, Joseph E. Gonzalez, Ion Stoica
- Venue: 14th USENIX Symposium on Networked Systems Design and Implementation (NSDI 17), 613 to 627, 2017
- URL: https://www.usenix.org/conference/nsdi17/technical-sessions/presentation/crankshaw
- Problem studied: Low-latency model serving across frameworks.
- Method: Serving layer with a prediction cache, adaptive batching and model selection.
- Finding: The prediction cache serves popular queries without evaluating the model. In one test it raised feedback throughput 1.6 times. No energy measurement was found in the text.
- Relation to GAI-008: Caching model outputs is standard practice.
- What GAI-008 can add: When a feature or prediction cache saves energy.
- Depth read: Full text, targeted (arXiv version).

### bang2023gptcache
- Title: GPTCache: An Open-Source Semantic Cache for LLM Applications Enabling Faster Answers and Cost Savings
- Authors: Fu Bang
- Venue: Proceedings of the 3rd Workshop for Natural Language Processing Open Source Software (NLP-OSS 2023), 212 to 218, 2023
- DOI: 10.18653/v1/2023.nlposs-1.24
- Problem studied: Reusing stored language-model answers.
- Method: Open-source semantic cache placed before the model API.
- Finding: Responses are reported as 2 to 10 times faster on a hit.
- Relation to GAI-008: Background on approximate-match caches. GAI-008 uses exact keys, so false hits and similarity search are outside its scope.
- What GAI-008 can add: Nothing on semantic matching.
- Depth read: Abstract.

### shin2026matkv
- Title: MatKV: Trading Compute for Flash Storage in LLM Inference
- Authors: Kun-Woo Shin, Jay H. Park, Moonwook Oh, Yohan Jo, Jaeyoung Do, Sang-Won Lee
- Venue: 2026 IEEE 42nd International Conference on Data Engineering (ICDE), 877 to 890, 2026
- DOI: 10.1109/ICDE65706.2026.00071 (arXiv 2512.22195)
- Problem studied: Loading precomputed key-value tensors of retrieved documents from SSD instead of recomputing them on a GPU.
- Method: Ten-day break-even rule in the style of the five-minute rule, plus system tests with whole-server power (IPMI) and GPU power (NVIDIA SMI).
- Finding: Server energy for the same workload was 566 kJ with recomputation, 289 kJ with MatKV and 279 kJ with overlapped loading. The break-even interval uses GPU price and storage price, not joules. The per-item energies are estimates from active power and time. The text gives two SSD values, under 0.05 J and 0.14 J, so the estimate should not be quoted without that note.
- Relation to GAI-008: The closest work by theme: a store-or-recompute rule and a measured energy saving in one paper. The rule and the energy measurement are not joined.
- What GAI-008 can add: A break-even in joules, predicted from unit energies that include the write, then tested across hit rates on both sides.
- Depth read: Full text, targeted (arXiv version).

### tian2026cache
- Title: Cache Your Prompt When It's Green: Carbon-Aware Caching for Large Language Model Serving
- Authors: Yuyang Tian, Desen Sun, Yi Ding, Sihang Liu
- Venue: Proceedings of the ACM on Measurement and Analysis of Computing Systems 10(1), 1 to 28, 2026
- DOI: 10.1145/3788087 (arXiv 2505.23970)
- Problem studied: How large a prompt cache should be when operational and embodied carbon both count.
- Method: Profiles of power and latency over cache sizes and request rates, an integer program, and a replacement policy that scores carbon savings.
- Finding: Average carbon reduction of 15.1% for Llama-3 70B in the French grid, and up to 25.3%, within latency limits for at least 90% of requests (figures from a search excerpt of the version 3 abstract).
- Relation to GAI-008: Cache sizing and replacement guided by measured power already exist. The work includes embodied carbon, which GAI-008 omits.
- What GAI-008 can add: A simple rule tested on its own, on a CPU and in joules. Lifecycle cost stays outside the study.
- Depth read: Full text, targeted (arXiv version).

### xia2025kelle
- Title: Kelle: Co-design KV Caching and eDRAM for Efficient LLM Serving in Edge Computing
- Authors: Tianhua Xia, Sai Qian Zhang
- Venue: Proceedings of the 58th IEEE/ACM International Symposium on Microarchitecture (MICRO), 18 to 33, 2025
- DOI: 10.1145/3725843.3756071 (arXiv 2510.16040)
- Problem studied: Key-value caches held in memory that must be refreshed.
- Method: Accelerator design with eviction, recomputation and adaptive refresh.
- Finding: Recomputing part of the cache lowers cache energy with a small increase in compute energy; too much recomputation makes the design compute-bound.
- Relation to GAI-008: A partial-store, partial-recompute design for energy, with a retention cost. GAI-008 has no refresh term.
- What GAI-008 can add: A measurement on commodity hardware. The unmeasured retention cost must be reported as unmeasured, not as zero.
- Depth read: Full text, targeted (arXiv version).

### kanichai2026building
- Title: Building py-kvcache: A Performance Characterization of External KV Caching for vLLM with NVMe SSDs
- Authors: Joseph Kanichai, Tiziano De Matteis, Animesh Trivedi
- Venue: arXiv preprint 2609.11744, 2026
- URL: https://arxiv.org/abs/2609.11744
- Problem studied: When loading a cached prefix from CPU memory or NVMe beats recomputing it.
- Method: Characterisation over GPU, CPU and NVMe tiers, with break-even frontiers for time to first token.
- Finding: A cache hit is not always worth taking. The break-even depends on hardware and workload, and the authors treat external caching as an admission decision.
- Relation to GAI-008: The closest work in form: measured break-evens per storage tier and a bypass rule, in latency. Its break-even is a prefix size or fraction, not a hit rate over a stream.
- What GAI-008 can add: The energy break-even beside the latency one for each path.
- Depth read: Full text, targeted.

### kim2024saving
- Title: Saving GPU Hours in LLM Inference System Development and Online Workloads with Simulation and DBMS-Inspired Cache Replacement Policies
- Authors: Kyoungmin Kim, Jiacheng Li, Kijae Hong, Qunyou Liu, Darong Huang, Anastasia Ailamaki
- Venue: arXiv preprint 2411.07447, 2024
- URL: https://arxiv.org/abs/2411.07447
- Problem studied: Cache management in language-model inference, including how long to keep cached state before recomputing it.
- Method: Simulation, theory, and the five-minute rule applied with recomputation as the alternative.
- Finding: Break-even intervals from 0.33 s to 130 s depending on request size, all longer than the reuse intervals in their workloads.
- Relation to GAI-008: The five-minute rule has already been adapted from fetch to recompute, in GPU cost.
- What GAI-008 can add: An energy break-even tested by replay.
- Depth read: Full text, targeted.

### li2025revisiting
- Title: Revisiting Disaggregated Large Language Model Serving for Performance and Energy Implications
- Authors: Jiaxi Li, Yue Zhu, Eun Kyung Lee, Klara Nahrstedt
- Venue: arXiv preprint 2601.08833 (record dated November 2025)
- URL: https://arxiv.org/abs/2601.08833
- Problem studied: Latency and energy of moving key-value caches through GPU, CPU memory and disk paths.
- Method: GPU power from NVML, CPU and DRAM power from RAPL, with a breakdown by component.
- Finding: Transfer paths that use deeper tiers spend more energy in CPU, DRAM and disk. For one colocated setup, eviction followed by recomputation raised total energy sharply at large batch sizes.
- Relation to GAI-008: Measured energy by storage tier, including the cost of recomputation after eviction.
- What GAI-008 can add: A hit-rate threshold. None was found in this paper.
- Depth read: Full text, targeted.


## 7. Memory, storage and processor energy, and how it is measured

### horowitz2014energy
- Title: 1.1 Computing's energy problem (and what we can do about it)
- Authors: Mark Horowitz
- Venue: 2014 IEEE International Solid-State Circuits Conference Digest of Technical Papers (ISSCC), 10 to 14, 2014
- DOI: 10.1109/ISSCC.2014.6757323
- Problem studied: Why energy limits computing.
- Method: Rough per-operation energies at 45 nm.
- Finding: A 32-bit floating-point multiply costs 3.7 pJ, an 8 KB cache access 10 pJ, a 1 MB cache access 100 pJ and a DRAM access 1.3 to 2.6 nJ.
- Relation to GAI-008: Explains why cheap results may be better recomputed and why item size matters.
- What GAI-008 can add: Whole-package energy of complete operations. Circuit numbers are not used to predict h*.
- Depth read: Repository audit (full text).

### molka2010characterizing
- Title: Characterizing the Energy Consumption of Data Transfers and Arithmetic Operations on x86-64 Processors
- Authors: Daniel Molka, Daniel Hackenberg, Robert Schöne, Matthias S. Müller
- Venue: International Conference on Green Computing, 123 to 133, 2010
- DOI: 10.1109/GREENCOMP.2010.5598316
- Problem studied: Energy of single operations and data transfers.
- Method: Constant, well-defined workloads that compensate for the slow sampling of a power meter.
- Finding: Characterises the contribution of individual operations and data transfers on an Intel x86-64 system.
- Relation to GAI-008: The model for measuring e_c, e_w and e_r: repeat one operation long enough to fill the measurement window.
- What GAI-008 can add: A check that energies measured in isolation still add up in a mixed stream.
- Depth read: Abstract.

### ghose2018what
- Title: What Your DRAM Power Models Are Not Telling You: Lessons from a Detailed Experimental Study
- Authors: Saugata Ghose, Abdullah Giray Yaglikçi, Raghav Gupta, Donghyuk Lee, Kais Kudrolli, William X. Liu, Hasan Hassan, Kevin K. Chang, Niladrish Chatterjee, Aditya Agrawal, Mike O'Connor, Onur Mutlu
- Venue: Proceedings of the ACM on Measurement and Analysis of Computing Systems 2(3), 1 to 41, 2018
- DOI: 10.1145/3224419
- Problem studied: The accuracy of DRAM power models.
- Method: Measurements on 50 DDR3L modules from three vendors.
- Finding: Real modules differ from vendor data, and power depends strongly on the data values read or written.
- Relation to GAI-008: DRAM device energy is outside the package counter. It should not be filled in with a generic constant, and item contents should be held fixed across arms.
- What GAI-008 can add: Nothing on DRAM. The missing term is a stated limit.
- Depth read: Abstract.

### khan2018rapl
- Title: RAPL in Action: Experiences in Using RAPL for Power Measurements
- Authors: Kashif Nizam Khan, Mikael Hirki, Tapio Niemi, Jukka K. Nurminen, Zhonghong Ou
- Venue: ACM Transactions on Modeling and Performance Evaluation of Computing Systems 3(2), article 9, 2018
- DOI: 10.1145/3177754
- Problem studied: Accuracy, granularity and overhead of RAPL.
- Method: Comparison with plug and IPMI power on workstation, desktop and cluster nodes.
- Finding: Package power tracks wall power closely (correlation 0.99 for Stream on Haswell). Package power also rises with temperature, so warm-up matters.
- Relation to GAI-008: Basis for trusting differences between arms, and for randomised order and warm-up.
- What GAI-008 can add: No external validation is repeated.
- Depth read: Repository audit (full text).

### hahnel2012short
- Title: Measuring Energy Consumption for Short Code Paths Using RAPL
- Authors: Marcus Hähnel, Björn Döbel, Marcus Völp, Hermann Härtig
- Venue: ACM SIGMETRICS Performance Evaluation Review 40(3), 13 to 17, 2012
- DOI: 10.1145/2425248.2425252
- Problem studied: Whether RAPL can resolve short operations.
- Method: Study of counter granularity, applied to video-slice decoding.
- Finding: RAPL can characterise short paths once practical obstacles are handled.
- Relation to GAI-008: A RAM read is far shorter than a counter update, so e_r must come from many repeated reads per window.
- What GAI-008 can add: A reported ratio of window length to update period on the test machine.
- Depth read: Repository audit (abstract).

### desrochers2016dram
- Title: A Validation of DRAM RAPL Power Measurements
- Authors: Spencer Desrochers, Chad Paradis, Vincent M. Weaver
- Venue: MEMSYS '16, 2016
- DOI: 10.1145/2989081.2989088
- Problem studied: Accuracy of the RAPL DRAM domain.
- Method: Instrumented DIMMs on Haswell desktops and a server.
- Finding: Agreement is in general within 20%, with the largest differences at idle and when the GPU uses memory.
- Relation to GAI-008: Even where a DRAM channel exists it is coarse. The study uses the package channel only.
- What GAI-008 can add: Nothing on DRAM accuracy.
- Depth read: Repository audit (full text, tables sampled).

### schone2024alderlake
- Title: Energy Efficiency Features of the Intel Alder Lake Architecture
- Authors: Robert Schöne, Markus Velten, Daniel Hackenberg, Thomas Ilsche
- Venue: Proceedings of the 15th ACM/SPEC International Conference on Performance Engineering, 95 to 106, 2024
- DOI: 10.1145/3629526.3645040
- Problem studied: Energy behaviour and RAPL quality on a hybrid Intel client processor.
- Method: RAPL against a reference AC meter over compute and memory kernels.
- Finding: RAPL values are plausible except at very low power. Memory-heavy kernels report lower package power at similar supply power, and the DRAM domain reads zero on the tested system.
- Relation to GAI-008: The nearest validation to the test machine. If the memory effect holds there, it would bias e_r and e_w downward against e_c, and so h* downward.
- What GAI-008 can add: None; the same scope limit applies. The GAI-001 and GAI-003 audits found no validation of the test machine's processor generation.
- Depth read: Repository audit (full text).

### microsoft2017emi
- Title: Energy Meter Interface
- Authors: Microsoft
- Venue: Microsoft Learn, Windows drivers documentation, 2017
- URL: https://learn.microsoft.com/en-us/windows-hardware/drivers/powermeter/energy-meter-interface
- Problem studied: How Windows programs read energy meters.
- Method: Documentation.
- Finding: Accumulated energy is returned in picowatt-hours. No accuracy or update rate is given.
- Relation to GAI-008: The read path for the package counter.
- What GAI-008 can add: The update period observed on the test machine.
- Depth read: Repository audit (documentation).

### harris2020ultra
- Title: Ultra-Low Latency SSDs' Impact on Overall Energy Efficiency
- Authors: Bryan Harris, Nihat Altiparmak
- Venue: 12th USENIX Workshop on Hot Topics in Storage and File Systems (HotStorage 20), 2020
- URL: https://www.usenix.org/conference/hotstorage20/presentation/harris
- Problem studied: Whole-system power with an Optane SSD compared with flash SSDs and a hard disk.
- Method: In-line power meter and the fio workload generator over many I/O patterns.
- Finding: Device idle power, read against write power and system software all affect energy. Writes cost more than reads on the Optane device, while the flash SSDs were roughly symmetric. The authors warn that CPU utilisation by itself can mislead.
- Relation to GAI-008: The package counter sees the CPU side of an NVMe access but not the drive, so GAI-008 reports only part of the system cost of the NVMe path.
- What GAI-008 can add: The CPU-side energy of page-cache and bypass paths, labelled as such.
- Depth read: Full text, targeted.


## 8. Energy against latency

### barroso2007case
- Title: The Case for Energy-Proportional Computing
- Authors: Luiz André Barroso, Urs Hölzle
- Venue: Computer 40(12), 33 to 37, 2007
- DOI: 10.1109/MC.2007.443
- Problem studied: Servers that draw much of their peak power when lightly used. Standard description.
- Method: Argument from server utilisation and power data. Standard description.
- Finding: Energy-proportional designs could save much energy, and the memory and disk subsystems in particular need improvement.
- Relation to GAI-008: With high fixed power, energy follows time, and the energy and latency break-evens move together.
- What GAI-008 can add: Both break-evens, with and without idle subtraction.
- Depth read: Abstract.

### kim2015racing
- Title: Racing and Pacing to Idle: Theoretical and Empirical Analysis of Energy Optimization Heuristics
- Authors: David H. K. Kim, Connor Imes, Henry Hoffmann
- Venue: 2015 IEEE 3rd International Conference on Cyber-Physical Systems, Networks, and Applications, 78 to 85, 2015
- DOI: 10.1109/CPSNA.2015.23
- Problem studied: When finishing fast and idling is the least-energy choice.
- Method: Geometric analysis plus tests of seven benchmarks on four multicore systems.
- Finding: Race-to-idle is near optimal on older systems but can use up to three times the optimal energy; pace-to-idle was never more than 12% worse than optimal.
- Relation to GAI-008: Evidence that the fastest and least-energy choices can differ, depending on the platform.
- What GAI-008 can add: The same question for store against recompute.
- Depth read: Abstract.

### tsirogiannis2010analyzing
- Title: Analyzing the Energy Efficiency of a Database Server
- Authors: Dimitris Tsirogiannis, Stavros Harizopoulos, Mehul A. Shah
- Venue: Proceedings of the 2010 ACM SIGMOD International Conference on Management of Data, 231 to 242, 2010
- DOI: 10.1145/1807167.1807194
- Problem studied: How database software affects server energy.
- Method: Power profiles of operators, then experiments over several systems and configurations.
- Finding: Within one node the most energy-efficient configuration is typically the highest performing one. CPU power for different operators at equal utilisation can differ by as much as 60%.
- Relation to GAI-008: Supports an expectation that the two break-evens lie close together, and names the mechanism that could separate them: unequal power between operations.
- What GAI-008 can add: A measured gap, including a null result.
- Depth read: Abstract.

### vankempen2025not
- Title: It's Not Easy Being Green: On the Energy Efficiency of Programming Languages
- Authors: Nicolas van Kempen, Hyuk-Je Kwon, Dung Tuan Nguyen, Emery D. Berger
- Venue: 2025 40th IEEE/ACM International Conference on Automated Software Engineering (ASE), 1553 to 1565, 2025
- DOI: 10.1109/ASE63991.2025.00131 (arXiv 2410.05460)
- Problem studied: Whether the programming language affects energy beyond its effect on time.
- Method: Causal model and controlled experiments.
- Finding: With factors such as the number of active cores and memory activity controlled, language implementation has no significant effect on energy beyond execution time.
- Relation to GAI-008: A strong reason to expect energy and latency break-evens to agree when core count is fixed.
- What GAI-008 can add: A test in a setting where memory activity differs by design between arms.
- Depth read: Abstract and introduction.

### reddy2026energyflop
- Title: Energy per FLOP Is Not Constant: Measured Dispersion Across FLOP-Matched Training Workloads
- Authors: Dhadi Sai Praneeth Reddy
- Venue: Preprint, 2026
- URL: https://github.com/dspraneeth07/energy-per-flop-dispersion
- Problem studied: Whether equal FLOPs mean equal energy.
- Method: Energy measurement of FLOP-matched training workloads (GAI-001).
- Finding: As its title states, energy per FLOP is not constant across workloads.
- Relation to GAI-008: Prior work by the same author. e_c must be measured for each function and not inferred from FLOPs.
- What GAI-008 can add: Use of the same kind of instrument on storage operations.
- Depth read: Own work (repository).


## Comparison matrix

The works closest to GAI-008. "Not checked" means the full text was not available.

| Work | Store against recompute | Cost unit | Unit costs profiled first | Break-even or rule stated | Energy measured | Break-even tested in energy across reuse or hit rate |
|---|---|---|---|---|---|---|
| patil2022poet | Yes, with paging to flash | Energy | Yes, per operator | Solver output, no closed form | Profiled operators and training runs | No hit rate or reuse count |
| shin2026matkv | Yes, GPU against SSD | Money for the rule, joules for the test | Estimates | Ten-day interval, from prices | Yes, server and GPU | No |
| agosta2011dynamic, agosta2012automatic | Yes, function level | Energy and time | Not checked | Not checked | Savings reported, per abstract | Not checked |
| besnard2019framework | Yes, function level | Energy and time | Not checked | Not checked | Yes, per abstract | Not checked |
| pinto2018memoization | Yes, method level | Energy | No | Classes assigned after measurement | Yes, phone profiler | Invocation count varied from 10 to 50; no threshold predicted |
| citron2005look | Yes, instruction level | Energy, area, time | Not checked | Conditions stated, per abstract | Analysis; detail not checked | Not checked |
| akturk2021trading | Yes, load level | Energy | Estimates | Load energy is the budget | No, estimated | No write or reuse term found |
| kanichai2026building | Yes, per storage tier | Latency | Yes | Break-even frontiers and bypass | No | No, latency only |
| kim2024saving | Yes, GPU memory | GPU cost | Recompute times | Break-even interval | No | No |
| GAI-008 (planned) | Yes, three storage paths | Energy and latency | Yes | Closed form h* | Planned, CPU package | Planned |


## Novelty assessment

Conservative classification: a measurement and validation study of an established rule. It is not a new rule, cache policy or mechanism.

### Established: cite, do not claim

1. The break-even arithmetic. h*, m* and N* follow from a one-line cost balance. Gray and Putzolu (1987) gave the memory-for-access rule and a memory-for-CPU-time rule in one paper. Adams et al. (2009) wrote the store-or-recompute balance with reuse likelihood. Kim et al. (2024) and Shin et al. (2026) adapted the five-minute rule to recomputation.
2. The idea that recomputing can use less energy than fetching, and that the answer depends on the memory level (Akturk and Karpuzcu 2017, 2021; Horowitz 2014).
3. Choosing between storing and recomputing for energy from profiled unit energies (Patil et al. 2022).
4. Energy savings from memoization, in hardware (Li et al. 2005; Citron and Feitelson 2005) and software (Agosta et al. 2011, 2012; Pinto et al.; Besnard et al. 2019).
5. Replacement, hit-rate and admission theory (Belady 1966; Karlin et al. 1988; Che et al. 2002; Fricker et al. 2012; Einziger et al. 2017) and energy-aware replacement (Zhu and Zhou 2005).
6. Break-evens that differ by storage tier, with bypass of unprofitable hits, in latency (Kanichai et al. 2026).
7. The closeness of least-energy and fastest choices on one machine (Tsirogiannis et al. 2010; van Kempen et al. 2025), and platforms where they differ (Kim et al. 2015).

### Appears untested, within the limits of this search

1. A break-even hit rate in joules, predicted from separately measured compute, write and read energies and then checked against the break-even seen in replayed streams.
2. The same check across RAM, page-cache and cache-bypassing NVMe paths on one CPU, with the energy and latency break-evens reported side by side.
3. The failure conditions of the additive model: whether access pattern, item size or eviction work moves the observed break-even away from h*.

No source whose full text was examined reports item 1. Four cited works that could were not opened in full (Agosta et al. 2011 and 2012, Besnard et al. 2019, Citron and Feitelson 2005), and neither was the related Bessi thesis. The gap is therefore provisional.

### Closest works and how GAI-008 differs

1. patil2022poet: profiles compute, page-in and page-out energies and lets a solver choose. It has no request stream, hit rate or reuse count, gives RAM residency no cost, and targets training on small ARM-based devices. GAI-008 tests a closed-form hit-rate threshold on an x86 CPU.
2. shin2026matkv: measures an energy saving from loading instead of recomputing, but its break-even is in money. GAI-008 places the break-even itself in energy and tests both sides of it.
3. agosta2011dynamic and agosta2012automatic, with besnard2019framework: report the energy effect of software memoization. From the abstracts they report savings for chosen functions. GAI-008 predicts where the saving changes sign. This difference must be confirmed in the full texts.
4. kanichai2026building: measures store-or-recompute break-evens per tier, in latency and on GPUs. GAI-008 adds energy and works on a CPU.
5. citron2005look: analyses the energy conditions for instruction memoization in hardware tables. GAI-008 works at the level of large software results with a hardware energy counter.

### Recommended statement

"The break-even rule is not new. We test whether a threshold computed from separately measured compute, write and read energies predicts the hit rate at which caching starts to save CPU-package energy in replayed request streams, for three storage paths on one machine, and whether that point differs from the latency break-even. We did not find an earlier study that reports this comparison, but our search was limited and some related papers were available to us only as abstracts."

### Claims the paper must not make

1. That h*, m* or N* is a new formula, law or theorem.
2. That it is the first study of memoization energy, of store against recompute for energy, or of energy-aware caching or admission.
3. That it is the first energy version of the five-minute rule. None was found, but five-minute rules include a rent for occupied memory over time, and GAI-008 has no such term. h* is a per-operation threshold and not an interval.
4. That the results give the energy of DRAM, the SSD or the whole system. The package counter excludes the drive and the DRAM devices.
5. That retention energy is zero. It is not measured.
6. That agreement between h* and the replayed break-even confirms a physical law. Both sides use the same instrument and operations, so agreement shows only that unit costs add up in a mixed stream.
7. That energy and latency give different answers, unless the operations draw different power. When the mean power of computing, writing and reading is equal, the two break-evens are identical by arithmetic.
8. That the threshold holds on other machines, for GPUs or for language-model serving.
9. That the admission controller is a new policy class or has a competitive guarantee.
10. That the CNN feature cache shows anything about learning or general intelligence.

### Points for the protocol

1. The cost model has no separate term for a failed lookup. If a miss costs a probe e_l, a hit's probe is part of e_r, and the recompute arm does not probe, then h* = (e_l + e_w) / (e_l + e_w + e_c - e_r). The preregistration should say where e_l is counted.
2. If e_c <= e_r, no hit rate makes storing pay. The analysis should report "no break-even" and not a value of h* at or above 1.
3. The model charges one write to every miss. With admission control, rejected misses are not written, and the cost per request becomes h e_r + (1 - h) e_c + (writes per request) e_w. The plain h* does not describe that arm.


## Limits of this audit

- Searches were in English, on one day, through general web search, Crossref, OpenAlex, arXiv and publisher pages. IEEE Xplore, the ACM Digital Library, Scopus, Web of Science, Google Scholar and dblp were not searched with their own tools.
- Citation chasing was not done: the papers that cite the closest works were not listed and checked. This is the most useful next step before a novelty claim is submitted.
- Not searched in depth: patents, non-English work, materialised views in databases, content-delivery energy, mobile-edge computation reuse, approximate computing, and vendor white papers.
- Several paywalled or access-controlled papers were read only as abstracts or records. Depth is marked at each entry.
- Numbers quoted from abstracts were not checked against the tables of those papers.

## Not verified or not cited

- Bessi, doctoral thesis, Politecnico di Milano, on memoization for software energy efficiency. The repository refused access. A search excerpt mentions a trade-off module. It must be read by hand before submission, because it may state an energy condition for memoizing.
- "Analyzing the energy impact of caching strategies in containerized cloud applications", master's thesis, Aalto University (aaltodoc.aalto.fi/items/c2a28593-aac0-4583-803d-6d6c06efd82a). A search excerpt says energy per request, estimated with Kepler, fell almost linearly as the hit ratio rose, and that every caching strategy beat the uncached baseline. The record could not be opened and the author is unknown to this audit. This is close to GAI-008 and should be read and cited if confirmed. A linear fall with h is what the cost model predicts.
- A National Taiwan University master's thesis on the energy of semantic caching for language models (tdr.lib.ntu.edu.tw). Seen only in search excerpts.
- "Energy Characterization of KV Cache Offloading Under Agentic Workloads", listed on the Energy Informatics Review site (energy.acm.org). The page refused access and no Crossref record was found. A search excerpt describes a measured energy benefit only above a cache-utilisation threshold. It should be read by hand.
- Patel and Ceze, "Extreme Memoization: Everything in a LUT!", WACI 2020. Seen in search results only; the PDF returned an error. The excerpt states that memoizing is worthwhile when storage and lookup energy is below the energy of computing. This is another statement of the principle that predates GAI-008.
- Rua, Couto, Pinto, Cunha and Saraiva, "Towards using Memoization for Saving Energy in Android", CIbSE 2019. The copies refused access. A related manuscript by some of the same authors is cited instead.
- Record verified but left out for length: Gray and Graefe (1997), DOI 10.1145/271074.271094; Lomet (2018), DOI 10.1145/3211922.3211927; Yuan et al. (2011), DOI 10.1016/j.jpdc.2010.09.003; Zhu et al. (2004), DOI 10.1109/HPCA.2004.10022; Harris and Altiparmak (2022), DOI 10.1145/3538643.3539747; Xie et al. (2024), DOI 10.1145/3655038.3665945; Kyung et al. (2025), DOI 10.1109/LCA.2025.3592563; Liu et al. (2019), AxMemo, DOI 10.1145/3307650.3322215; Guo and Hu (2018), Potluck, DOI 10.1145/3173162.3173185; Gao et al. (2024), CachedAttention, USENIX ATC 24; Qin et al. (2025), Mooncake, FAST 25; Kwon et al. (2023), PagedAttention, DOI 10.1145/3600006.3613165; He et al. (2024), DOI 10.1109/INFOCOM52122.2024.10621100; Llorca et al. (2013), DOI 10.1109/INFCOM.2013.6566772; Mostow and Cohen (1985), IJCAI, 165 to 171.

## Search log

All searches run on 2026-12-20.

Web search topics: energy break-even of caching against recomputation; energy versions of the five-minute rule; energy of key-value cache reuse against recomputation; application-level caching and memoization measured with RAPL; store-or-recompute energy in workflows and HPC; energy-aware web caching; memoization in green software; NVMe energy per I/O; computation reuse at the network edge; ski-rental caching with energy; energy crossover of SSD loading against recomputation for features; lookup table against computation on x86; plus title searches for individual works.

Crossref: bibliographic queries for about 95 titles or topics and direct DOI lookups for 30 records. OpenAlex: abstracts by DOI. arXiv: record lookups, and text of 2512.22195, 1709.06555, 2505.23970, 2411.07447, 2511.03944, 2510.16040, 1612.03079, 2503.02504, 2609.11744, 2601.08833 and 2410.05460. USENIX: citation records for the NSDI 17, HotCloud 09 and HotStorage 20 papers.
