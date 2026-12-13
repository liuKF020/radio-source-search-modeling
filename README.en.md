# Radio-source localization and search

A team project for Problem B of the 2026 China Undergraduate Mathematical Contest in Modeling. [中文介绍](README.md)

The project studies how a mobile robot can locate and clear radio interference sources when bearings have bounded error and signal visibility is uncertain. Its central representation is a feasible region for each source, updated after every observation. Geometry, observation planning, and route planning build on that representation.

## Modeling and algorithms

| Problem | Modeling question | Approach | Core implementation |
|---|---|---|---|
| Q1 | Which source locations remain compatible with noisy bearings? | Intersect angular sectors, reconstruct the convex hull, detect unbounded regions, and compute the diameter and diameter-circle coverage. | [geometry.py](support/solvers/radio_locator/geometry.py) |
| Q2 | Where should the next observation be taken? | Restrict candidate positions to a safe reception region and minimize a conservative bound on the worst posterior diameter over possible feedback angles. Grid search is not a proof of a global optimum. | [q2_feedback_bounds.py](support/solvers/q2_feedback_bounds.py) |
| Q3 | How can multiple omnidirectional sources be found and cleared efficiently? | Start from a seven-site coverage layout; update source regions using positive and negative feedback; insert clearance tasks and replan routes online. | [strategy.py](support/solvers/radio_search/strategy.py), [routing.py](support/solvers/radio_search/routing.py), [q3.py](support/solvers/radio_search/q3.py) |
| Q4 | How does unknown emission direction change search? | Maintain directional constraints, use a certified 21-site layout, and reorder outer-ring visits as information arrives. | [directional_state.py](support/solvers/radio_search/directional_state.py), [outer_route.py](support/solvers/radio_search/outer_route.py), [q4.py](support/solvers/radio_search/q4.py) |

Q1 uses bearing-sector constraints only. The search tasks use a disk of radius 1,800 m, a guaranteed reception radius of 1,000 m, and roughly ±1° bearing error. The local simulator samples reception radii between 1,000 and 1,500 m. Directional sources transmit into a half-plane.

The simulated objective combines travel and actions:

$$T=L/5+5M+S+5K+3F,$$

where $L$ is travel distance, $M$ the number of observations, $S$ channel switches, $K$ successful clearances, and $F$ failed clearance attempts. Each scenario is scored by $T/K$; scenario scores are then averaged equally.

![Q3 search and replanning overview; original figure labels are in Chinese](figures/q3_method_overview.png)

![Q3 and Q4 scan layouts](figures/q34_scan_layouts.png)

## Paired evaluation results

Each comparison uses 200 matched scenarios, with identical source configurations within each pair. All runs completed. Times and savings are in seconds per source. Wins/ties/losses count scenarios where the candidate is faster/equal/slower than its baseline.

| Problem | Archived evaluation set | Candidate | Baseline | Candidate mean | Paired saving | 95% paired bootstrap CI | Wins/ties/losses |
|---|---|---|---:|---:|---:|---|---|
| Q3 | holdout200 | `release` | 241.54 | **233.63** | **7.92** | [6.24, 9.56] | 144/0/56 |
| Q4 | holdout_200 | `release` | 462.01 | 459.40 | 2.60 | [1.46, 3.84] | 149/1/50 |
| Q4 | holdout_200 | `phase_route` | 462.01 | **457.79** | **4.22** | [2.48, 6.02] | 152/1/47 |

For Q4, `phase_route` adds outer-ring route reordering to `release`. Its incremental saving is 1.62 s/source, with an unadjusted 95% CI of [0.32, 2.98]. Strategy labels follow the archived records and are not interchangeable across experiment versions.

**Development and evaluation records are stored separately, but the archive does not establish that all parameters were frozen before the evaluation results were inspected.** Q3 has a separate 200-case historical/regression set; Q4 includes candidate comparisons on 24 development scenarios. The 200-case sets named `holdout` were also used for later ablation or sensitivity analyses. They should not be interpreted as untouched final test sets.

Intervals use 10,000 paired bootstrap resamples of per-scenario differences. They are not adjusted for multiple comparisons or strategy selection. They support lower mean cost on these archived scenarios, rather than a general performance guarantee.

The Q4 saving of 2.956 s/source in the older `B_Q3_Q4_v3` summary belongs to a different comparison (454.76 → 451.80); it is not mixed with the rebuilt Q4 results above. See the [data guide](support/data/README.md) and [paired result table](support/results/paired_comparison.csv).

Other recorded results: Q1's two constructed examples yield diameters of 34.9208 m and 48.9413 m. Competition-time summaries report 237.71 s/source for Q3 and 475.57 s/source for Q4, each over three official runs. The original official logs are unavailable, so those aggregates cannot be recomputed from this archive.

## Code and evidence

- [Q1 example inputs](examples/q1_case_a.json) and [second example](examples/q1_case_b.json).
- [Geometric search state](support/solvers/radio_search/core.py) and [local simulator](support/experiments/simulator.py).
- [Q4 coverage ledger](support/solvers/radio_search/coverage.py) and [exact certificate verifier](support/solvers/radio_search/certificate.py). The certificate covers the 1,800 m target disk using a 1,000 m reception radius, with 5,916 certified boxes and 15,093 subdivision-tree nodes.
- [Archived data guide](support/data/README.md), [Q3 ablation figure](figures/q3_ablation_effect.pdf), and [results by source count](figures/q34_by_source_count.pdf).
- [AI-use disclosure](support/AI工具使用详情.md), retained from the project's disclosure in a condensed form. Generative AI assisted programming, candidate exploration, and experiment organization; the team made modeling decisions and checked results.
