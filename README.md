# MediDrone Istanbul – CVRP with Clarke–Wright, Genetic Algorithm and Tabu Search

CMP 3005 – Analysis of Algorithms, Fall 2026–2027, Bahçeşehir University
Team: Gülsu Naz Koçak (2202695), Ayşenur Vardar (2202203), Burcu Demir (2364864)
Instructor: Dr. Günet Eroğlu

Capacitated Vehicle Routing Problem for a drone-based medical delivery network with a
Bosphorus-crossing penalty. The project contains a Clarke–Wright savings baseline, a Genetic
Algorithm (giant tour + Split) and a Tabu Search, evaluated on four public benchmarks (Augerat Set A),
three tiny instances with exact optima, and our own MediDrone instance (n = 100, seed 9762).

## Repository structure

```
MediDrone-CVRP/
├── data/                          .vrp benchmark files, medidrone_instance.csv, distance matrices
├── medidrone_and_clarke_wright/   [instance generation, Clarke–Wright, route visualisation]  (Member 3, Gülsu)
├── [ga_folder_name]/              [Genetic Algorithm with Split]                              (Member 1, Burcu)
├── benchmark_and_tabu_search/     parser, exact solver, Tabu Search, experiments, analysis    (Member 2, Ayşenur)
│   └── README.md                  detailed commands for the Tabu Search part
├── results/                       raw CSV results of all runs, convergence histories
├── plots/                         figures used in the report
├── requirements.txt
└── README.md
```

## Requirements

* Python 3.9 or newer (tested with 3.9.6 on Apple M1, 8 GB RAM)
* `pip install -r requirements.txt` (matplotlib; scipy only for the Wilcoxon test)
* No VRP or metaheuristic solver library is used.

## Quick start (check that everything works)

```bash
python benchmark_and_tabu_search/test_tabu.py               # Tabu Search tests
cd benchmark_and_tabu_search && python run_experiments.py test   # 5 s smoke test per instance
[command for a short Clarke–Wright run]
[command for a short GA run]
```

## Reproducing the report

Every table and figure of the report can be reproduced with the commands below
(run times were estimated from the time budgets).

| Report item | Command | Output |
|---|---|---|
| MediDrone instance (Fig. clinic distribution) | `[command]` | `data/medidrone_instance.csv`, `data/distance_matrix.csv` |
| Clarke–Wright results (Table X, Fig. Y) | `[command]` | `[file]` |
| Clarke–Wright on all instances (baseline column) | `cd benchmark_and_tabu_search && python run_experiments.py cw` | `results/cw_runs.csv` |
| GA benchmark results, 10 seeds | `[command]` | `results/ga_runs.csv`, `results/histories/*_ga_s*.csv` |
| Tabu Search benchmark results, 10 seeds (~40 min) | `cd benchmark_and_tabu_search && python run_experiments.py bench` | `results/runs.csv`, `results/histories/`, `results/best_routes_*.csv` |
| Tiny instances, exact optimum | `cd benchmark_and_tabu_search && python benchmark_instances.py` | `results/tiny_results.csv` |
| Parameter studies (tenure, candidate list) | see `benchmark_and_tabu_search/README.md` | `results/tenure_study.csv`, `results/cand_study.csv` |
| Bosphorus penalty P = 150 vs P = 0 | `[command]` and `python run_experiments.py penalty` | `results/penalty_runs.csv` |
| Convergence curve GA vs TS | `cd benchmark_and_tabu_search && python analyze.py A-n45-k6` | `plots/convergence_A-n45-k6.png` |
| Complexity validation (delta, time per iteration) | `python complexity_bench.py delta` / `iter` | `plots/complexity_*.png` |
| GA vs TS Wilcoxon test | `python analyze.py wilcoxon` | console |
| Route visualisation of the best solutions | `[command]` | `[file]` |

## Experimental protocol

* 10 recorded seeds (1–10) for GA and Tabu Search; Clarke–Wright is deterministic (one run).
* Equal wall-clock budget for GA and Tabu Search: 30 s for n ≤ 50, 60 s for larger instances.
* Distances of the benchmarks are rounded to the nearest integer (CVRPLIB convention).
* BKS: A-n32-k5 = 784, A-n45-k6 = 944, A-n60-k9 = 1354, A-n80-k10 = 1763 (CVRPLIB).
* Every reported solution is checked by an independent feasibility checker, `check_solution()` in
  `benchmark_and_tabu_search/cvrplib_parser.py` (each customer once, capacity, number of routes ≤ K,
  cost recomputed from scratch).

## Authorship

| Part | Author | Own code or adapted |
|---|---|---|
| [Instance generation, Clarke–Wright, penalty analysis] | Member 3 (Gülsu) | [own / adapted from …] |
| [Genetic Algorithm, Split] | Member 1 (Burcu) | [own / adapted from Prins (2004) pseudocode] |
| Parser, exact solver, Tabu Search, experiments, analysis | Member 2 (Ayşenur) | own; structure from Glover & Laguna (1997), 2-opt\* from Potvin & Rousseau (1995) |

AI-tool usage is described in Appendix B of the report.
