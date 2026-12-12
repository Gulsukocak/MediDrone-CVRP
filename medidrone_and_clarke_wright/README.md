# MediDrone Istanbul Instance & Clarke–Wright Savings (`medidrone_and_clarke_wright`)

This module generates the **MediDrone Istanbul** delivery network instance (`seed = 9762`) and implements the **Clarke–Wright Savings** baseline along with fleet repair, local search, and Bosphorus-crossing penalty analysis.

## MediDrone Instance Configuration (`seed = 9762`)

* **Seed Calculation:** `2695 + 2203 + 4864 = 9762` (sum of the last four digits of team student IDs).
* **Grid & Depot:** `1000 × 1000` coordinate plane (`0–999`), with the central depot at `(500, 500)` (treated on the Asian side).
* **Bosphorus Boundary:** Vertical split at `x = 500` separating the European side (`x < 500`) and Asian side (`x >= 500`).
* **Clinics & Demands:** `100` clinics total (`60` European, `40` Asian) arranged in `5` Gaussian clusters (`16` clinics each, `σ = 45`, clipped to grid and side) plus `20` uniform random clinics; integer demands drawn from `[1, 30]` with total demand `1,553`.
* **Capacity, Fleet & Penalty:** Vehicle capacity `Q = 100`, fleet limit `K = ceil(1553 / 100) + 1 = 17`, and Bosphorus crossing penalty `P = 150`:

$$d(i, j) = \sqrt{(x_i - x_j)^2 + (y_i - y_j)^2} + 150 \cdot \mathbb{I}[s(i) \neq s(j)]$$

## Clarke–Wright Pipeline

1. **Parallel Savings Construction:** Computes $s(i, j) = d(0, i) + d(0, j) - d(i, j)$ for all pairs $i < j$, sorts descending with deterministic `(i, j)` tie-breaking, and merges routes at endpoints when `load(r_i) + load(r_j) <= Q` ($O(n^2 \log n)$ construction).
2. **Fleet-Size Repair (`K = 17`):** Dissolves lightest surplus routes and reinserts customers when route count exceeds $K$, falling back to a deterministic tabu-guided overload search (`5,000` max iterations per attempt; tenures `12, 7, 20, 30, 5`) if needed.
3. **Best-Improvement Local Search:** Applies **Inter-route Relocate**, **Inter-route Swap**, and **Intra-route 2-opt** (up to `100` iterations by default; $O(n^3)$ per full scan with route copying and cost recalculation).

## Usage

Run from the repository root (`MediDrone-CVRP-main/MediDrone-CVRP-main`):

```bash
python -m medidrone_and_clarke_wright.<module_name>
```
