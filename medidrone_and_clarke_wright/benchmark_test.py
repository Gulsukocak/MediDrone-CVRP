
import csv
import math
import re
import time
from collections import Counter
from pathlib import Path

from clarke_wright import clarke_wright


# ==================================================
# SETTINGS
# ==================================================

PROJECT_DIR = Path(__file__).resolve().parent.parent
DATA_DIR = PROJECT_DIR / "data"
RESULTS_DIR = PROJECT_DIR / "results"

INSTANCE_FILES = [
    "A-n32-k5.vrp",
    "A-n45-k6.vrp",
    "A-n60-k9.vrp",
    "A-n80-k10.vrp",
]

RESTARTS = 30
RANDOM_SEED = 42


# ==================================================
# READ VRP INSTANCE
# ==================================================

def parse_vrp_file(file_path):

    with open(file_path, "r", encoding="utf-8") as file:
        lines = file.readlines()

    dimension = None
    capacity = None
    max_vehicles = None
    best_known_solution = None
    depot_id = None

    coordinates = {}
    customer_demands = {}

    section = None

    for raw_line in lines:

        line = raw_line.strip()

        if not line:
            continue

        upper_line = line.upper()

        # Read instance information from COMMENT.
        if upper_line.startswith("COMMENT"):

            truck_match = re.search(
                r"no\s+of\s+trucks\s*:\s*(\d+)",
                line,
                re.IGNORECASE
            )

            optimal_match = re.search(
                r"optimal\s+value\s*:\s*(\d+)",
                line,
                re.IGNORECASE
            )

            if truck_match:
                max_vehicles = int(truck_match.group(1))

            if optimal_match:
                best_known_solution = int(optimal_match.group(1))

            continue

        if upper_line.startswith("DIMENSION"):
            dimension = int(line.split(":")[-1].strip())
            continue

        if upper_line.startswith("CAPACITY"):
            capacity = int(line.split(":")[-1].strip())
            continue

        if upper_line == "NODE_COORD_SECTION":
            section = "coordinates"
            continue

        if upper_line == "DEMAND_SECTION":
            section = "demands"
            continue

        if upper_line == "DEPOT_SECTION":
            section = "depot"
            continue

        if upper_line == "EOF":
            break

        parts = line.split()

        if section == "coordinates":

            if len(parts) >= 3:
                node_id = int(parts[0])
                x = float(parts[1])
                y = float(parts[2])

                coordinates[node_id] = (x, y)

        elif section == "demands":

            if len(parts) >= 2:
                node_id = int(parts[0])
                demand = int(parts[1])

                customer_demands[node_id] = demand

        elif section == "depot":

            node_id = int(parts[0])

            if node_id == -1:
                section = None
            else:
                depot_id = node_id

    # Check required information.
    if dimension is None:
        raise ValueError("DIMENSION is missing.")

    if capacity is None:
        raise ValueError("CAPACITY is missing.")

    if max_vehicles is None:
        raise ValueError("No of trucks could not be read from COMMENT.")

    if best_known_solution is None:
        raise ValueError("Optimal value could not be read from COMMENT.")

    if depot_id is None:
        raise ValueError("Depot information is missing.")

    if len(coordinates) != dimension:
        raise ValueError(
            f"Expected {dimension} coordinates, found {len(coordinates)}."
        )

    if len(customer_demands) != dimension:
        raise ValueError(
            f"Expected {dimension} demands, found {len(customer_demands)}."
        )

    if depot_id not in coordinates:
        raise ValueError("Depot is not present in coordinates.")

    # Place depot at index 0.
    customer_ids = sorted(
        node_id for node_id in coordinates
        if node_id != depot_id
    )

    original_node_ids = [depot_id] + customer_ids

    # Create demand list.
    demands = [
        customer_demands[node_id]
        for node_id in original_node_ids
    ]

    if demands[0] != 0:
        raise ValueError("Depot demand must be zero.")

    # Create TSPLIB EUC_2D distance matrix.
    distance_matrix = []

    for node_i in original_node_ids:

        row = []
        x1, y1 = coordinates[node_i]

        for node_j in original_node_ids:

            x2, y2 = coordinates[node_j]

            distance = math.sqrt(
                (x1 - x2) ** 2 +
                (y1 - y2) ** 2
            )

            row.append(int(distance + 0.5))

        distance_matrix.append(row)

    return (
        distance_matrix,
        demands,
        capacity,
        max_vehicles,
        best_known_solution,
        original_node_ids
    )


# ==================================================
# ROUTE DISTANCE
# ==================================================

def calculate_route_cost(route, distance_matrix):

    if not route:
        return 0

    cost = distance_matrix[0][route[0]]

    for i in range(len(route) - 1):
        cost += distance_matrix[route[i]][route[i + 1]]

    cost += distance_matrix[route[-1]][0]

    return cost


def calculate_total_cost(routes, distance_matrix):

    return sum(
        calculate_route_cost(route, distance_matrix)
        for route in routes
    )


# ==================================================
# SOLUTION VALIDATION
# ==================================================

def validate_solution(
    routes,
    demands,
    capacity,
    max_vehicles
):

    expected_customers = set(range(1, len(demands)))

    visited_customers = []

    capacity_valid = True
    route_details = []

    for route in routes:

        if not route:
            capacity_valid = False
            continue

        route_load = sum(
            demands[customer]
            for customer in route
        )

        if route_load > capacity:
            capacity_valid = False

        visited_customers.extend(route)

        route_details.append({
            "route": route,
            "load": route_load
        })

    customer_counts = Counter(visited_customers)

    customer_coverage_valid = (
        set(customer_counts.keys()) == expected_customers
        and all(count == 1 for count in customer_counts.values())
    )

    vehicle_count = len(routes)

    vehicle_count_valid = vehicle_count <= max_vehicles

    feasible = (
        customer_coverage_valid
        and capacity_valid
        and vehicle_count_valid
    )

    return {
        "feasible": feasible,
        "customer_coverage_valid": customer_coverage_valid,
        "capacity_valid": capacity_valid,
        "vehicle_count_valid": vehicle_count_valid,
        "used_vehicles": vehicle_count,
        "route_details": route_details
    }


# ==================================================
# RUN ONE BENCHMARK
# ==================================================

def run_benchmark(instance_file):

    file_path = DATA_DIR / instance_file

    print("\n" + "=" * 65)
    print(f"Testing: {instance_file}")
    print("=" * 65)

    if not file_path.exists():
        raise FileNotFoundError(
            f"Instance file not found: {file_path}"
        )

    (
        distance_matrix,
        demands,
        capacity,
        max_vehicles,
        bks,
        original_node_ids
    ) = parse_vrp_file(file_path)

    total_demand = sum(demands[1:])

    print(f"Customers           : {len(demands) - 1}")
    print(f"Total demand        : {total_demand}")
    print(f"Vehicle capacity    : {capacity}")
    print(f"Maximum vehicles    : {max_vehicles}")
    print(f"Best known solution : {bks}")

    # Run Clarke-Wright + Local Search.
    start_time = time.perf_counter()

    routes = clarke_wright(
        distance_matrix,
        demands,
        capacity,
        max_vehicles=max_vehicles,
        restarts=RESTARTS,
        seed=RANDOM_SEED
    )

    runtime = time.perf_counter() - start_time

    # Calculate solution cost.
    total_distance = calculate_total_cost(
        routes,
        distance_matrix
    )

    # Validate solution.
    validation = validate_solution(
        routes,
        demands,
        capacity,
        max_vehicles
    )

    # Calculate BKS gap.
    gap = ((total_distance - bks) / bks) * 100

    print("\nRESULTS")
    print("-" * 45)

    print(f"Total distance      : {total_distance}")
    print(f"Best known solution : {bks}")
    print(f"Gap                 : {gap:.2f}%")

    print(
        f"Vehicles used       : "
        f"{validation['used_vehicles']} / {max_vehicles}"
    )

    print(f"Runtime             : {runtime:.4f} seconds")

    print("\nVALIDATION")
    print("-" * 45)

    print(
        "Customer coverage   : "
        f"{'PASSED' if validation['customer_coverage_valid'] else 'FAILED'}"
    )

    print(
        "Capacity constraint : "
        f"{'PASSED' if validation['capacity_valid'] else 'FAILED'}"
    )

    print(
        "Vehicle constraint  : "
        f"{'PASSED' if validation['vehicle_count_valid'] else 'FAILED'}"
    )

    print(
        "Overall feasibility : "
        f"{'FEASIBLE' if validation['feasible'] else 'INFEASIBLE'}"
    )

    # Print detailed routes for A-n45-k6.
    if instance_file == "A-n45-k6.vrp":

        print("\nROUTE DETAILS")
        print("-" * 45)

        for index, detail in enumerate(
            validation["route_details"],
            start=1
        ):

            original_ids = [
                original_node_ids[customer]
                for customer in detail["route"]
            ]

            print(
                f"Vehicle {index}: "
                f"Depot -> {original_ids} -> Depot | "
                f"Load: {detail['load']}/{capacity}"
            )

    return {
        "instance": instance_file,
        "customers": len(demands) - 1,
        "total_demand": total_demand,
        "capacity": capacity,
        "max_vehicles": max_vehicles,
        "vehicles_used": validation["used_vehicles"],
        "total_distance": total_distance,
        "bks": bks,
        "gap_percent": round(gap, 2),
        "runtime_seconds": round(runtime, 4),
        "customer_coverage": validation["customer_coverage_valid"],
        "capacity_valid": validation["capacity_valid"],
        "vehicle_limit_valid": validation["vehicle_count_valid"],
        "feasible": validation["feasible"]
    }


# ==================================================
# SAVE BENCHMARK RESULTS
# ==================================================

def save_results(results):

    RESULTS_DIR.mkdir(
        parents=True,
        exist_ok=True
    )

    output_file = RESULTS_DIR / "benchmark_cw_results.csv"

    if not results:
        print("No results to save.")
        return

    fieldnames = list(results[0].keys())

    with open(
        output_file,
        "w",
        newline="",
        encoding="utf-8"
    ) as file:

        writer = csv.DictWriter(
            file,
            fieldnames=fieldnames
        )

        writer.writeheader()
        writer.writerows(results)

    print(f"\nResults saved to: {output_file}")


# ==================================================
# MAIN
# ==================================================

def main():

    print("\nCLARKE-WRIGHT + LOCAL SEARCH BENCHMARK")
    print(f"Restarts   : {RESTARTS}")
    print(f"Random seed: {RANDOM_SEED}")

    results = []

    for instance_file in INSTANCE_FILES:

        try:
            result = run_benchmark(instance_file)
            results.append(result)

        except Exception as error:
            print(
                f"\nERROR while testing {instance_file}: {error}"
            )

    if results:

        save_results(results)

        print("\n" + "=" * 75)
        print("BENCHMARK SUMMARY")
        print("=" * 75)

        print(
            f"{'Instance':<18}"
            f"{'Cost':>10}"
            f"{'BKS':>10}"
            f"{'Gap':>10}"
            f"{'Vehicles':>12}"
            f"{'Feasible':>12}"
        )

        for result in results:

            vehicle_text = (
                f"{result['vehicles_used']}/"
                f"{result['max_vehicles']}"
            )

            print(
                f"{result['instance']:<18}"
                f"{result['total_distance']:>10}"
                f"{result['bks']:>10}"
                f"{result['gap_percent']:>9.2f}%"
                f"{vehicle_text:>12}"
                f"{str(result['feasible']):>12}"
            )

    else:
        print("\nNo benchmark instance was completed.")

    print("\nALL BENCHMARKS COMPLETED")


if __name__ == "__main__":
    main()
