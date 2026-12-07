"""
Tiny instances: Clarke-Wright vs. exact optimum
===============================================

For every tiny instance (data/tiny/tiny-n*.json) this script runs

1. Classical Clarke-Wright (pure baseline, Task 3),
2. Clarke-Wright + Fleet Repair (K-feasible variant),

and compares both with the exact optimum from tiny_exact_test.py
(Held-Karp + set-partition DP). The exact solver is imported, not
duplicated.

The classical result may exceed the fleet limit K. That is reported
as feasible = False; it does not stop the script.

Run from the project root:
    python src/tiny_cw_test.py
"""

import csv
import json
import math
import time
from pathlib import Path

from clarke_wright import (
    clarke_wright,
    clarke_wright_fleet_repair,
    route_cost,
    validate_solution
)

from tiny_exact_test import solve_exact


PROJECT_ROOT = Path(__file__).resolve().parent.parent

TINY_FOLDER = PROJECT_ROOT / "data" / "tiny"
RESULTS_FOLDER = PROJECT_ROOT / "results"

RESULTS_FOLDER.mkdir(parents=True, exist_ok=True)

ALGORITHMS = [
    (
        "Classical Clarke-Wright",
        lambda D, q, Q, K: clarke_wright(D, q, Q)
    ),
    (
        "Clarke-Wright + Fleet Repair",
        lambda D, q, Q, K: clarke_wright_fleet_repair(D, q, Q, K)
    ),
]


def main():

    files = sorted(TINY_FOLDER.glob("tiny-n*.json"))

    if len(files) < 3:
        raise FileNotFoundError(
            f"At least three tiny instances are required in {TINY_FOLDER}"
        )

    rows = []

    for file_path in files:

        with file_path.open("r", encoding="utf-8") as file:
            instance = json.load(file)

        demands = instance["demand"]
        distance_matrix = instance["dist"]
        capacity = instance["capacity"]
        vehicle_limit = instance["K"]

        exact_start = time.perf_counter()

        exact_cost, exact_vehicles, exact_depot_routes = solve_exact(
            instance
        )

        exact_runtime = time.perf_counter() - exact_start

        # solve_exact returns routes that include the depot.
        exact_routes = [route[1:-1] for route in exact_depot_routes]

        exact_check = validate_solution(
            exact_routes, demands, capacity, vehicle_limit
        )

        if not exact_check["feasible"]:
            raise AssertionError("Exact solution failed validation.")

        print("\n" + "=" * 60)
        print(f"Instance: {instance['name']}  "
              f"(n = {instance['n']}, K = {vehicle_limit})")
        print(f"Exact optimum : {exact_cost:.6f} "
              f"({exact_vehicles} vehicles, {exact_runtime:.4f} s)")

        for name, solver in ALGORITHMS:

            start = time.perf_counter()
            routes = solver(
                distance_matrix, demands, capacity, vehicle_limit
            )
            runtime = time.perf_counter() - start

            check = validate_solution(
                routes, demands, capacity, vehicle_limit
            )

            cost = sum(route_cost(r, distance_matrix) for r in routes)

            gap = (
                100.0 * (cost - exact_cost) / exact_cost
                if exact_cost > 0 else 0.0
            )

            reached = math.isclose(
                cost, exact_cost, rel_tol=1e-9, abs_tol=1e-7
            )

            print(f"{name:<30} cost {cost:.6f} | "
                  f"{len(routes)}/{vehicle_limit} vehicles | "
                  f"gap {gap:.4f}% | optimum: {reached} | "
                  f"feasible: {check['feasible']}")

            rows.append({
                "instance": instance["name"],
                "customers": instance["n"],
                "max_vehicles": vehicle_limit,
                "algorithm": name,
                "vehicles_used": len(routes),
                "total_distance": round(cost, 6),
                "exact_optimal_distance": round(exact_cost, 6),
                "exact_vehicles": exact_vehicles,
                "optimality_gap_percent": round(gap, 6),
                "reached_exact_optimum": reached,
                "customer_coverage": check["customer_coverage"],
                "capacity_valid": check["capacity_valid"],
                "vehicle_limit_valid": check["vehicle_limit_valid"],
                "feasible": check["feasible"],
                "runtime_seconds": f"{runtime:.8f}",
                "exact_runtime_seconds": f"{exact_runtime:.8f}",
            })

    output_path = RESULTS_FOLDER / "tiny_cw_results.csv"

    with output_path.open("w", newline="", encoding="utf-8") as file:
        writer = csv.DictWriter(file, fieldnames=list(rows[0].keys()))
        writer.writeheader()
        writer.writerows(rows)

    print("\nResults saved to:", output_path)


if __name__ == "__main__":
    main()
