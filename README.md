# MediDrone Istanbul – CVRP with Clarke–Wright, Genetic Algorithm and Tabu Search

CMP 3005 – Analysis of Algorithms, Fall 2026–2027, Bahçeşehir University
Team: Gülsu Naz Koçak (2202695), Ayşenur Vardar (2202203), Burcu Demir (2364864)
Instructor: Dr. Günet Eroğlu

Capacitated Vehicle Routing Problem (CVRP) for a drone-based medical delivery network in Istanbul with a
Bosphorus-crossing penalty. The project contains a Clarke–Wright savings baseline (with fleet repair and
local search), a Genetic Algorithm (giant tour + Split) and a Tabu Search, evaluated on four public
benchmarks (Augerat Set A), three tiny instances with exact optima, and our own MediDrone instance.

**MediDrone instance (seed 9762 = 2695 + 2203 + 4864):** 1000 × 1000 square, depot at (500, 500),
Bosphorus boundary at x = 500 (Europe x < 500, Asia x ≥ 500), 100 clinics (60 European, 40 Asian) in
5 Gaussian clusters plus 20 uniform clinics, demands in [1, 30] (total 1,553), capacity Q = 100,
fleet limit K = ⌈1553 / 100⌉ + 1 = 17, crossing penalty P = 150.

## What is in this repository

| Part | Folder | Member | Status |
|---|---|---|---|
| MediDrone instance, Clarke–Wright (savings, fleet repair, local search), penalty analysis | `medidrone_and_clarke_wright/` | Gülsu | Code and results included |
| Task 1 theory (NP-membership, reductions, triangle inequality), Genetic Algorithm with Split DP | `theory_and_genetic_algorithm/` | Burcu | Code, theory text and unit tests included. 10-seed GA benchmark results are in `results/` (script `run_ga_experiments.py` in the repository root; see "Known limitations") |
| Public benchmark parser, exact solver (n = 7, 8, 9), Tabu Search, experiments, analysis, complexity benchmarks | `benchmark_and_tabu_search/` | Ayşenur | Code, raw results and plots included |
| Raw results (CSV) and figures | `results/`, `plots/` | all | Included |
| Instances | `data/` | all | `.vrp` files, `medidrone_instance.csv`, `distance_matrix.csv` (+ `_P0`, `_P150`), `tiny/` |

```
MediDrone-CVRP/
├── data/
├── medidrone_and_clarke_wright/        (its own README.md)
├── theory_and_genetic_algorithm/       (its own README.md; the GA files, task1_theory.md and
│   └── theory_and_genetic_algorithm/    test_ga_split_dp.py are in the inner folder)
├── benchmark_and_tabu_search/          (its own README.md)
├── results/
├── plots/
└── README.md
```

Each part has its own README with details:
[`medidrone_and_clarke_wright/README.md`](medidrone_and_clarke_wright/README.md),
[`theory_and_genetic_algorithm/README.md`](theory_and_genetic_algorithm/README.md),
[`benchmark_and_tabu_search/README.md`](benchmark_and_tabu_search/README.md).

## Requirements

* Python 3.9 or newer. The Tabu Search results were produced with Python 3.9.6 on an Apple M1, 8 GB RAM, macOS.
* Python packages: `matplotlib` (plots) and `scipy` (only for the Wilcoxon test); install with `pip install matplotlib scipy`.
* No VRP or metaheuristic solver library (OR-Tools, PyVRP, jMetal, …) is used.

## How to run

The Tabu Search scripts are run from inside `benchmark_and_tabu_search/`:

```bash
cd benchmark_and_tabu_search
python test_tabu.py                  # delta evaluation, penalty mode, K limit, tiny optimum
python run_experiments.py test       # 5 s smoke test on every instance
```

Commands for the Clarke–Wright and Genetic Algorithm parts are in their own READMEs.
Results are written to `results/` and `plots/` in the repository root.

## Reproducing the Tabu Search results of the report

Run these from `benchmark_and_tabu_search/`. The run times are estimated from the time budgets.

| Report item | Command | Output |
|---|---|---|
| Tiny instances, exact optimum vs Tabu Search | `python benchmark_instances.py` | `results/tiny_results.csv`, `data/tiny/` |
| Benchmarks and MediDrone, 10 seeds (~40 min) | `python run_experiments.py bench` | `results/runs.csv`, `results/histories/*_ts_s*.csv`, `results/best_routes_*.csv` |
| Single instance | `python run_experiments.py bench --only A-n32-k5` | same |
| Clarke–Wright baseline on all instances | `python run_experiments.py cw` | `results/cw_runs.csv` |
| Tabu tenure study (~8 min) | `python run_experiments.py tenure --only A-n45-k6`, then `python analyze.py tenure` | `results/tenure_study.csv`, `plots/tenure_study.png` |
| Candidate-list study | `python run_experiments.py cand --only A-n45-k6` and `--only A-n80-k10`, then `python analyze.py cand` | `results/cand_study.csv`, `plots/cand_study.png` |
| Bosphorus penalty, P = 150 vs P = 0 (~20 min) | `python run_experiments.py penalty` | `results/penalty_runs.csv`, `results/best_routes_MediDrone_P0.csv`, `..._P150.csv` |
| Summary table | `python analyze.py summary` | console |
| Convergence curve (the report shows the Tabu Search curves only; the command also draws the GA histories, whose penalised start values make the plot hard to read) | `python analyze.py convergence A-n45-k6` | `plots/convergence_A-n45-k6.png` |
| Delta evaluation vs full re-evaluation | `python complexity_bench.py delta` | `results/complexity_delta.csv`, `plots/complexity_delta.png` |
| Time per iteration vs n (log–log) | `python complexity_bench.py iter`, `python analyze.py loglog` | `results/complexity_iter.csv`, `plots/complexity_iter.png`, `plots/loglog.png` |

The files `results/runs_k20.csv` and `results/penalty_runs_k20.csv` are supplementary Tabu Search runs with
candidate-list size k = 20 (the final setting is k = 10); they were produced with the same commands after
changing `neighbor_k` in `TS_PARAMS` at the top of `run_experiments.py`.

## Experimental protocol

* Tabu Search: 10 recorded seeds (1–10); Clarke–Wright is deterministic (one run).
* Time budget per run: 30 s for n ≤ 50, 60 s for larger instances (wall-clock, `time.perf_counter()`).
* Benchmark distances are rounded to the nearest integer (CVRPLIB convention).
* BKS: A-n32-k5 = 784, A-n45-k6 = 944, A-n60-k9 = 1354, A-n80-k10 = 1763 (CVRPLIB).
* Every reported Tabu Search solution is validated by an independent feasibility checker,
  `check_solution()` in `benchmark_and_tabu_search/cvrplib_parser.py` (each customer once, capacity,
  number of routes ≤ K, cost recomputed from scratch).

## Known limitations

* **Genetic Algorithm:** the 10-seed GA results are in `results/` (`ga_runs.csv`, `ga_benchmark_summary.csv`,
  `ga_medidrone_runs.csv`, `ga_tiny_runs.csv`, `ga_tiny_summary.csv`, `best_routes_ga_*.csv`) and are produced by
  `run_ga_experiments.py` in the repository root. In these runs the GA stopped before its nominal time budget
  (mean 5.9–15.5 s of 30/60 s), so GA and Tabu Search did not use equal effective time. GA convergence
  histories (`results/histories/*_ga_s*.csv`) exist but contain the penalty value of infeasible tours (about 10^6) until the first
  feasible solution, so the convergence figure of the report shows Tabu Search only.
* The GA files are located in the inner folder `theory_and_genetic_algorithm/theory_and_genetic_algorithm/`.
* The Tabu Search scripts import their modules directly, so they are run from inside their folder (see above).
* The Wilcoxon test (`python analyze.py wilcoxon`, run from `benchmark_and_tabu_search/`) reads `results/runs.csv`
  and `results/ga_runs.csv`.
* The concrete commands of the Clarke–Wright part are described in `medidrone_and_clarke_wright/README.md`.

## Authorship and AI-tool usage

Each member wrote the code of their own part (table above); the sources of published pseudocode and the
contribution percentages are given in the report (references and Appendix A). The use of AI tools is
described in Appendix B of the report. The Tabu Search part follows published pseudocode (Glover & Laguna, 1997;
2-opt\* after Potvin & Rousseau, 1995); the implementation is our own.
