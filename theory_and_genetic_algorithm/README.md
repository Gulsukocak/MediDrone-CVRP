# Theory & Genetic Algorithm with Split DP (`theory_and_genetic_algorithm`)

This module covers the theoretical complexity foundations for CVRP (Task 1) and the **Order-First, Split-Second Genetic Algorithm** using **Split Dynamic Programming** (Task 4).

## Theoretical Foundations (`task1_theory.md`)

* **$\text{CVRP-DEC} \in \text{NP}$:** A route set of at most $K$ routes serves as a polynomial-size certificate verifiable in $O(n)$ time (checking fleet limit, single-visit customer coverage, route capacities $\le Q$, and total cost $\le B$).
* **NP-Hardness Reductions:** Establishes $\text{Hamiltonian Cycle (HC)} \le_p \text{TSP-DEC} \le_p \text{CVRP-DEC}$ by transitivity, and reduces **Bin Packing** ($d(i, j) = 0$, $B = 0$) to CVRP capacity feasibility to show that even finding a $K$-feasible packing is NP-hard.
* **Bosphorus Triangle Inequality:** Proves $d(i, k) \le d(i, j) + d(j, k)$ for $P \ge 0$ ($P = 150$) because `{Europe, Asia}` partitions the plane and any cross-strait connection incurs at least one crossing penalty.

## Genetic Algorithm & Split DP

* **Chromosome & Fitness:** Represents each candidate as a giant-tour permutation $\pi = (\pi_1, \dots, \pi_n)$ of clinics without depot markers. Routes are decoded via **Split DP** on a directed acyclic graph (DAG), with a fleet-excess penalty $\lambda_{\text{fleet}} \cdot \max(0, m - K)$ ($\lambda_{\text{fleet}} = 10{,}000.0$) when $m > K$ routes are produced.
* **Split Complexity:** Runs in $O(n^2)$ time in the general case and $O(nL)$ time when capacity and demands bound route length to at most $L$ customers.
* **Operators & Default Parameters:** Uses `k = 3` tournament selection, **Order Crossover (OX)** (`crossover_rate = 0.85`), hybrid swap/inversion mutation (`mutation_rate = 0.25`), elitism (`elite_size = 2`), duplicate-tour mutation for diversity, `pop_size = 60`, and wall-clock time budgets (`time_budget_s`).

## Running Unit Tests

Run from the repository root (`MediDrone-CVRP-main/MediDrone-CVRP-main`):

```bash
"C:\Users\PC\AppData\Local\Programs\Python\Python312\python.exe" -m unittest theory_and_genetic_algorithm.test_ga_split_dp
```
