# Benchmark Suite & Tabu Search (`benchmark_and_tabu_search`)

Public CVRP benchmark evaluation, exact dynamic programming on tiny instances, and the
**Tabu Search (TS)** metaheuristic for the **MediDrone Istanbul** project (CMP 3005).

## Contents

| File | Purpose |
|---|---|
| `cvrplib_parser.py` | Own TSPLIB/CVRPLIB parser (nearest-integer distances) and `check_solution()`, the independent feasibility checker |
| `benchmark_instances.py` | Benchmark paths and BKS, MediDrone loader, tiny-instance generator, exact solver (`exact_optimum`) |
| `tabu_search.py` | Tabu Search (`tabu_search`, `tabu_search_k_safe`) |
| `run_experiments.py` | All experiments (benchmarks, parameter studies, Clarke–Wright baseline, Bosphorus penalty) |
| `analyze.py` | Summary tables, convergence, parameter-study and log–log plots, Wilcoxon test |
| `complexity_bench.py` | Delta evaluation vs. full re-evaluation, time per iteration vs. n |
| `test_tabu.py` | Tests (delta evaluation, penalty mode, K limit, tiny optimum) |

## Methods

* **Parser and BKS gaps:** instances `A-n32-k5`, `A-n45-k6`, `A-n60-k9`, `A-n80-k10` with
  BKS 784, 944, 1354, 1763 (CVRPLIB). Gap (%) = 100 × (Cost − BKS) / BKS.
* **Exact solver (n = 7, 8, 9):** Held–Karp over capacity-feasible subsets, then a bitmask
  set-partitioning DP with at most K routes.
* **Tabu Search:** starts from the Clarke–Wright solution; moves Relocate, Swap, intra-route
  2-opt, inter-route 2-opt\*; tabu attribute = removed edge, tenure random in [10, 25];
  aspiration = new best feasible solution; candidate list k = 10.
* **Capacity handling:** infeasible moves are forbidden (strict mode). A penalty
  (λ adapted every 10 iterations, plus a route-excess weight μ) is used only in a short repair
  phase when the Clarke–Wright start has more than K routes (A-n45-k6: 7 vs 6).
* **O(1) delta evaluation:** the cost change of a move uses only the 2–4 changed edges.
* **Complexity per iteration:** O(n²) for the full neighbourhood, about O(n(k + L)) with a
  candidate list (L = longest route). Full re-evaluation of every candidate would add a factor n.
* **Protocol:** 10 seeds (1–10), same wall-clock budget as the GA (30 s for n ≤ 50,
  60 s otherwise), measured with `time.perf_counter()`. Every run is checked with `check_solution()`.

## Requirements

* Python 3.9+ (tested with 3.9.6 on Apple M1, 8 GB RAM)
* `matplotlib` (plots); `scipy` only for the Wilcoxon test
* Data in `data/`: the four `.vrp` files, `medidrone_instance.csv`, `distance_matrix.csv`
  (and `distance_matrix_P0.csv` for the penalty experiment)
* `medidrone_and_clarke_wright/clarke_wright.py` (the Clarke–Wright start)

## Reproducing every table and figure

Run the commands from inside `benchmark_and_tabu_search/`. Results go to `results/`, plots to `plots/`.

| Step | Command | Output | Time |
|---|---|---|---|
| Tests | `python test_tabu.py` | console | < 1 min |
| Smoke test | `python run_experiments.py test` | console | ~25 s |
| Tiny instances (exact optimum vs TS) | `python benchmark_instances.py` | `results/tiny_results.csv`, `data/tiny/*.json` | ~1 min |
| Main benchmark + MediDrone (10 seeds) | `python run_experiments.py bench` | `results/runs.csv`, `results/histories/`, `results/best_routes_*.csv` | ~40 min |
| One instance only | `python run_experiments.py bench --only A-n32-k5` | same | 5–10 min |
| Tenure study | `python run_experiments.py tenure --only A-n45-k6` | `results/tenure_study.csv` | ~8 min |
| Candidate-list study | `python run_experiments.py cand --only A-n45-k6` (and `--only A-n80-k10`) | `results/cand_study.csv` | ~7 min each |
| Clarke–Wright baseline | `python run_experiments.py cw` | `results/cw_runs.csv` | seconds |
| Bosphorus penalty (P = 150 vs P = 0) | `python run_experiments.py penalty` | `results/penalty_runs.csv`, `results/best_routes_MediDrone_P*.csv` | ~20 min |
| Summary table | `python analyze.py summary` | console | seconds |
| Convergence plot | `python analyze.py A-n45-k6` | `plots/convergence_A-n45-k6.png` | seconds |
| Tenure / candidate plots | `python analyze.py tenure` / `python analyze.py cand` | `plots/tenure_study.png`, `plots/cand_study.png` | seconds |
| Log–log time per iteration (real runs) | `python analyze.py loglog` | `plots/loglog.png` | seconds |
| Delta vs full evaluation | `python complexity_bench.py delta` | `results/complexity_delta.csv`, `plots/complexity_delta.png` | ~1 min |
| Time per iteration vs n | `python complexity_bench.py iter` | `results/complexity_iter.csv`, `plots/complexity_iter.png` | ~1 min |
| GA vs TS Wilcoxon test | `python analyze.py wilcoxon` | console (needs `results/ga_runs.csv` from the GA part) | seconds |

The supplementary files `runs_k20.csv` and `penalty_runs_k20.csv` were produced the same way with
`neighbor_k` in `TS_PARAMS` (top of `run_experiments.py`) set to 20; rename the outputs to keep both versions.

## Authorship

Own code: parser, exact solver, Tabu Search, experiment and analysis scripts.
Adapted from published pseudocode (Glover & Laguna, 1997; Potvin & Rousseau, 1995 for 2-opt\*):
the structure of the Tabu Search. No VRP/metaheuristic solver library is used.
