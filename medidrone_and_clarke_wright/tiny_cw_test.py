
import json
import time
import csv
from pathlib import Path

from clarke_wright import clarke_wright, route_cost, route_load


# ==================================================
# PROJECT PATHS
# ==================================================

project_root = Path(__file__).resolve().parent.parent

data_folder = project_root / "data"
tiny_folder = data_folder / "tiny"
results_folder = project_root / "results"

results_folder.mkdir(parents=True, exist_ok=True)

instance_files = [
    "tiny-n7-s107.json",
    "tiny-n8-s108.json",
    "tiny-n9-s109.json"
]

results = []


# ==================================================
# RUN TINY INSTANCES
# ==================================================

for filename in instance_files:

    file_path = tiny_folder / filename

    if not file_path.exists():
        raise FileNotFoundError(
            f"Tiny instance file not found: {file_path}"
        )

    with open(file_path, "r", encoding="utf-8") as file:
        instance = json.load(file)

    demands = instance["demand"]
    distance_matrix = instance["dist"]
    capacity = instance["capacity"]
    vehicle_limit = instance["K"]

    # Run Clarke-Wright
    start_time = time.perf_counter()

    routes = clarke_wright(
        distance_matrix,
        demands,
        capacity,
        max_vehicles=vehicle_limit,
        restarts=30,
        seed=42
    )

    runtime = time.perf_counter() - start_time

    # Calculate total cost.
    # The solver returns customer-only routes,
    # so route_cost includes the depot start and return.
    total_distance = sum(
        route_cost(route, distance_matrix)
        for route in routes
    )

    # Validate customer coverage.
    visited = [
        customer
        for route in routes
        for customer in route
    ]

    expected_customers = set(
        range(1, instance["n"] + 1)
    )

    assert len(visited) == instance["n"], (
        "Incorrect number of visited customers."
    )

    assert set(visited) == expected_customers, (
        "Customers are missing or duplicated."
    )

    # Validate capacity.
    assert all(
        route_load(route, demands) <= capacity
        for route in routes
    ), "Vehicle capacity exceeded."

    # Validate vehicle limit.
    assert len(routes) <= vehicle_limit, (
        "Vehicle limit exceeded."
    )

    # Store results.
    results.append({
        "instance": instance["name"],
        "clinics": instance["n"],
        "routes": len(routes),
        "total_cost": round(total_distance, 2),
        "runtime_seconds": f"{runtime:.8f}",
        "feasibility": "PASSED"
    })

    # Display results.
    print("\n========== TINY INSTANCE RESULTS ==========")
    print("Instance:", instance["name"])
    print("Clinics:", instance["n"])
    print("Routes:", len(routes))
    print("Total distance:", round(total_distance, 2))
    print(f"Runtime: {runtime:.6f} seconds")
    print("Customer coverage: PASSED")
    print("Capacity validation: PASSED")
    print("Vehicle validation: PASSED")
    print("Feasibility: PASSED")
    print("Route details:", routes)


# ==================================================
# SAVE RESULTS TO CSV
# ==================================================

output_path = results_folder / "tiny_cw_results.csv"

with open(output_path, "w", newline="", encoding="utf-8") as file:

    writer = csv.DictWriter(
        file,
        fieldnames=[
            "instance",
            "clinics",
            "routes",
            "total_cost",
            "runtime_seconds",
            "feasibility"
        ]
    )

    writer.writeheader()
    writer.writerows(results)


print("\n===========================================")
print("All tiny-instance tests completed.")
print("Results saved to:", output_path)
print("===========================================")
