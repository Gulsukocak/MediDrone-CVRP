# Benchmark Suite & Tabu Search (`benchmark_and_tabu_search`)

This module covers public CVRP benchmark evaluation, exact dynamic programming solvers on small instances, and the **Tabu Search (TS)** metaheuristic for the **MediDrone Istanbul** project.

## Contents & Responsibilities

* **Public Benchmark Parser & BKS Comparison:** Parses TSPLIB/CVRPLIB instances (`A-n32-k5`, `A-n45-k6`, `A-n60-k9`, `A-n80-k10`) using nearest-integer rounded Euclidean distances and evaluates optimality gaps against published Best-Known Solutions (BKS).
* **Exact Solver ($n = 7, 8, 9$):** Uses a two-stage bitmask dynamic programming approach (Held–Karp subset route costs followed by set-partitioning DP over at most $K$ vehicles) to establish proven global optima on small test instances.
* **Tabu Search Metaheuristic:** Starts from a Clarke–Wright solution and explores neighborhood moves (**Relocate**, **Swap**, **Intra-route 2-opt**, and **Inter-route 2-opt\***) with short-term tabu memory, an aspiration criterion, and a capacity-overload penalty $\lambda$.

## Key Algorithmic Details

* **Incremental $O(1)$ Delta Evaluation:** Computes move distance changes by inspecting only the modified edges rather than recomputing full route costs from scratch in $O(n)$ per candidate move.
* **Per-Iteration Complexity:** Evaluating $O(n^2)$ candidate moves with $O(1)$ delta updates yields $O(n^2)$ time per iteration (compared to $O(n^3)$ when full route costs are recomputed for every candidate).
* **Experimental Protocol:** Run across **10 distinct seeds** under equal wall-clock time budgets (`time.perf_counter()`) alongside the Genetic Algorithm to compare best, mean, standard deviation, runtime, and BKS gap.

## Usage

Run from the repository root (`MediDrone-CVRP-main/MediDrone-CVRP-main`):

```bash
python -m benchmark_and_tabu_search.<module_name>
