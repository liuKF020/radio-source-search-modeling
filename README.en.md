# Radio-source localization and search

A team project for Problem B of the 2026 China Undergraduate Mathematical Contest in Modeling (CUMCM) — **National Second Prize**, team of three. [中文介绍](README.md)

The project studies how a mobile robot can locate and clear radio interference sources when bearings have bounded error and signal visibility is uncertain. Its central representation is a feasible region for each source, updated after every observation. Geometry, observation planning, and route planning build on that representation.

## Modeling and algorithms

| Problem | Modeling question | Approach | Core implementation |
|---|---|---|---|
| Q1 | Which source locations remain compatible with noisy bearings? | Intersect angular sectors, reconstruct the convex hull, detect unbounded regions, and compute the diameter and diameter-circle coverage. | [Geometry](support/solvers/radio_locator/geometry.py) · [Solver entry](support/solvers/q1_intersection.py) |
| Q2 | Where should the next observation be taken? | Restrict candidate positions to a safe reception region and evaluate the worst posterior diameter over possible feedback. | [Feedback bounds](support/solvers/q2_feedback_bounds.py) · [Geometry utilities](support/solvers/robot/geometry/) |
| Q3 | How can multiple omnidirectional sources be found and cleared efficiently? | Start from a seven-site coverage layout; update source regions using positive and negative feedback; insert clearance tasks and replan routes online. | [strategy.py](support/solvers/radio_search/strategy.py), [routing.py](support/solvers/radio_search/routing.py), [q3.py](support/solvers/radio_search/q3.py) |
| Q4 | How does unknown emission direction change search? | Maintain directional constraints, use a certified 21-site layout, and reorder outer-ring visits as information arrives. | [directional_state.py](support/solvers/radio_search/directional_state.py), [outer_route.py](support/solvers/radio_search/outer_route.py), [q4.py](support/solvers/radio_search/q4.py) |

Q1 uses bearing-sector constraints only. The search tasks use a disk of radius 1,800 m, a guaranteed reception radius of 1,000 m, and roughly ±1° bearing error. The local simulator samples reception radii between 1,000 and 1,500 m. Directional sources transmit into a half-plane.

The simulated objective combines travel and actions:

$$
T=L/5+5M+S+5K+3F,
$$

where $L$ is travel distance, $M$ the number of observations, $S$ channel switches, $K$ successful clearances, and $F$ failed clearance attempts. Each scenario is scored by $T/K$; scenario scores are then averaged equally.

## Q1 — Feasible-region geometry

The intersection of bearing sectors defines the set of possible source locations. We construct the convex hull of admissible boundary intersections, check for unbounded directions, and compute the maximum distance between vertices. A separate coverage test determines whether any circle defined by a farthest vertex pair contains the entire feasible region.

| Constructed example | Region diameter | Diameter circle covers the entire region |
|---|---:|---|
| [Case A](examples/q1_case_a.json) | 34.9208 m | Yes |
| [Case B](examples/q1_case_b.json) | 48.9413 m | No |

The second case illustrates why **half of the region diameter is not always a sufficient covering radius**.

## Q2 — Worst-case observation planning

The second observation site must preserve reception while improving triangulation geometry. We construct a safe reception region, derive analytical candidate sites from a linearized bearing model, and evaluate the worst posterior diameter over all possible feedback. Expanded angular bins provide a conservative upper bound, while feasible pairs of points give lower-bound witnesses. Near-field feedback is also considered.

Archived equal-travel-distance comparisons are shown below. The first observation is the origin, with its measured bearing along the horizontal axis. The intervals are deterministic lower and upper bounds on the worst posterior diameter, rounded outward, not confidence intervals.

| Travel distance (m) | Preset site (m) | Preset diameter bounds (m) | Analytical site (m) | Analytical diameter bounds (m) |
|---:|---|---:|---|---:|
| 360.56 | (300, 200) | [395.09, 400.98] | (126.35, 337.69) | [325.86, 330.81] |
| 583.10 | (500, 300) | [241.59, 245.39] | (316.12, 489.97) | [210.37, 213.66] |
| 824.62 | (800, 200) | [213.65, 216.55] | (590.73, 575.36) | [143.40, 145.61] |
| 905.54 | (900, 100) | [282.94, 286.45] | (693.61, 582.16) | [127.31, 129.24] |

For all four comparisons, the analytical site's upper bound is smaller than the preset site's lower bound. This shows an improvement in worst-case localization at the same travel distance for the evaluated candidates, not a proof of global optimality over continuous positions. These are archived competition-time calculations, not new experiments.

## Q3 and Q4 — Online search geometry and routing

![Q3 search and replanning overview; original figure labels are in Chinese](figures/q3_method_overview.png)

![Q3 and Q4 scan layouts](figures/q34_scan_layouts.png)

## Paired evaluation results

Each comparison uses 200 matched scenarios, with identical source configurations within each pair. All runs completed. Times and savings are in seconds per source. Wins/ties/losses count scenarios where the candidate is faster/equal/slower than its baseline.

| Problem | Archived evaluation set | Candidate | Baseline | Candidate mean | Paired saving | 95% paired bootstrap CI | Wins/ties/losses |
|---|---|---|---:|---:|---:|---|---|
| Q3 | holdout200 | `release` | 241.54 | **233.63** | **7.92** | [6.24, 9.56] | 144/0/56 |
| Q4 | holdout_200 | `release` | 462.01 | 459.40 | 2.60 | [1.46, 3.84] | 149/1/50 |
| Q4 | holdout_200 | `phase_route` | 462.01 | **457.79** | **4.22** | [2.48, 6.02] | 152/1/47 |

For Q4, `phase_route` adds outer-ring route reordering to `release`. Its incremental saving is 1.62 s/source, with an unadjusted 95% CI of [0.32, 2.98]. Strategy labels follow the archived records; the current solver uses configuration names such as `final`, which do not by themselves establish an exact match to historical comparison configurations.

Intervals use 10,000 paired bootstrap resamples of per-scenario differences, without adjustment for multiple comparisons or strategy selection.

Development and evaluation scenarios are archived separately; the evaluation sets were subsequently used for ablation or sensitivity analyses, so they are not treated as strictly blind test sets and conclusions are limited to these archived scenarios.

The Q4 saving of 2.956 s/source in the older `B_Q3_Q4_v3` summary belongs to a different comparison (454.76 → 451.80); it is not mixed with the rebuilt Q4 results above. See the [data guide](support/data/README.md) and [paired result table](support/results/paired_comparison.csv).

Competition-time summaries report 237.71 s/source for Q3 and 475.57 s/source for Q4, each over three official runs. The original official logs are unavailable, so those aggregates cannot be recomputed from this archive.

A separate [historical summary](support/results/archived_rehearsal_summary.csv) records one complete 16-source simulator rehearsal before the official test for each problem: 178.68 s/source for Q3 and 347.54 s/source for Q4, with all 16 sources cleared in both runs. These single-scenario records provide context only; they are neither official results nor part of the 200-case paired evaluation.

## Code and evidence

- [Geometric search state](support/solvers/radio_search/core.py) and [local simulator](support/experiments/simulator.py).
- [Q4 coverage ledger](support/solvers/radio_search/coverage.py) and [exact certificate verifier](support/solvers/radio_search/certificate.py). The certificate covers the 1,800 m target disk using a 1,000 m reception radius, with 5,916 certified boxes and 15,093 subdivision-tree nodes.
- [Archived data guide](support/data/README.md), [Q3 ablation figure](figures/q3_ablation_effect.pdf), and [results by source count](figures/q34_by_source_count.pdf).
- [Q3 coverage geometry](figures/q3_coverage_geometry.pdf), [local route optimization](figures/q3_local_route_moves.pdf), and [Q4 negative-feedback geometry](figures/q4_negative_geometry.pdf).
- [AI-use disclosure](support/AI工具使用详情.md), condensed from the project's original disclosure. Generative AI assisted programming, candidate exploration, experiment organization, result analysis, and drafting the initial competition paper; the team made modeling decisions, checked results, and revised the draft.
