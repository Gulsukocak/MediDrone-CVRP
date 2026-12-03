
import json
import time
import csv
from pathlib import Path

from clarke_wright import clarke_wright, check_capacity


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

    with open(file_path, "r", encoding="utf-8") as file:
        instance = json.load(file)

    demands = instance["demand"]
    distance_matrix = instance["dist"]
    capacity = instance["capacity"]

    # Run Clarke-Wright
    start_time = time.perf_counter()

    routes = clarke_wright(
        distance_matrix,
        demands,
        capacity
    )

    runtime = time.perf_counter() - start_time

    # Calculate total cost
    total_cost = sum(
        distance_matrix[route[i]][route[i + 1]]
        for route in routes
        for i in range(len(route) - 1)
    )

    # Validate solution
    visited = [
        clinic
        for route in routes
        for clinic in route[1:-1]
    ]

    assert len(visited) == instance["n"]
    assert set(visited) == set(range(1, instance["n"] + 1))
    assert all(route[0] == 0 and route[-1] == 0 for route in routes)
    assert all(
        check_capacity(route, demands, capacity)
        for route in routes
    )
    assert len(routes) <= instance["K"]

    # Store results
    results.append({
        "instance": instance["name"],
        "clinics": instance["n"],
        "routes": len(routes),
        "total_cost": total_cost,
        "runtime_seconds": f"{runtime:.8f}",
        "feasibility": "PASSED"
    })

    # Display results
    print("\n========== TINY INSTANCE RESULTS ==========")
    print("Instance:", instance["name"])
    print("Clinics:", instance["n"])
    print("Routes:", len(routes))
    print("Total cost:", total_cost)
    print(f"Runtime: {runtime:.6f} seconds")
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
print("All tiny-instance results saved successfully.")
print("Results file:", output_path)
print("===========================================")
