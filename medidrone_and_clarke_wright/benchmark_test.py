
import csv
import math
import re
import statistics
import time
from collections import Counter
from pathlib import Path

from clarke_wright import (
    clarke_wright,
    clarke_wright_fleet_repair
)


# ============================================================
# PROJECT PATHS AND SETTINGS
# ============================================================

PROJECT_DIR = Path(__file__).resolve().parent.parent
DATA_DIR = PROJECT_DIR / "data"
RESULTS_DIR = PROJECT_DIR / "results"

INSTANCE_FILES = [
    "A-n32-k5.vrp",
    "A-n45-k6.vrp",
    "A-n60-k9.vrp",
    "A-n80-k10.vrp"
]

CSV_OUTPUT = RESULTS_DIR / "benchmark_cw_local_search_results.csv"

RUNTIME_REPEATS = 30
LOCAL_SEARCH_MAX_ITERATIONS = 100


# ============================================================
# CVRPLIB FILE PARSER
# ============================================================

def parse_vrp_file(file_path):
    """
    Read a CVRPLIB EUC_2D instance.
    Depot is remapped to index 0.
    Customer indices become 1, 2, ..., n-1.
    Distances use nearest-integer rounding.
    """

    file_path = Path(file_path)

    if not file_path.is_file():
        raise FileNotFoundError(
            f"Instance file not found: {file_path}"
        )

    dimension = None
    capacity = None
    max_vehicles = None
    best_known_solution = None
    edge_weight_type = None

    coordinates = {}
    node_demands = {}
    depot_ids = []
    section = None

    with file_path.open("r", encoding="utf-8") as file:
        for raw_line in file:
            line = raw_line.strip()

            if not line:
                continue

            upper = line.upper()

            if upper == "EOF":
                break

            if upper.startswith("COMMENT"):
                truck_match = re.search(
                    r"no\s+of\s+trucks\s*:\s*(\d+)",
                    line,
                    re.IGNORECASE
                )

                bks_match = re.search(
                    r"optimal\s+value\s*:\s*(\d+)",
                    line,
                    re.IGNORECASE
                )

                if truck_match:
                    max_vehicles = int(truck_match.group(1))

                if bks_match:
                    best_known_solution = int(bks_match.group(1))

                continue

            if upper.startswith("DIMENSION"):
                dimension = int(line.split(":", 1)[1].strip())
                continue

            if upper.startswith("CAPACITY"):
                capacity = int(line.split(":", 1)[1].strip())
                continue

            if upper.startswith("EDGE_WEIGHT_TYPE"):
                edge_weight_type = (
                    line.split(":", 1)[1].strip().upper()
                )
                continue

            if upper == "NODE_COORD_SECTION":
                section = "coordinates"
                continue

            if upper == "DEMAND_SECTION":
                section = "demands"
                continue

            if upper == "DEPOT_SECTION":
                section = "depot"
                continue

            parts = line.split()

            if section == "coordinates":
                if len(parts) != 3:
                    raise ValueError(
                        f"Invalid coordinate row: {line}"
                    )

                node_id = int(parts[0])
                x = float(parts[1])
                y = float(parts[2])
                coordinates[node_id] = (x, y)

            elif section == "demands":
                if len(parts) != 2:
                    raise ValueError(
                        f"Invalid demand row: {line}"
                    )

                node_id = int(parts[0])
                demand = int(parts[1])
                node_demands[node_id] = demand

            elif section == "depot":
                node_id = int(parts[0])

                if node_id == -1:
                    section = None
                else:
                    depot_ids.append(node_id)

    # Header validation
    if dimension is None:
        raise ValueError("DIMENSION is missing.")

    if capacity is None:
        raise ValueError("CAPACITY is missing.")

    if max_vehicles is None:
        raise ValueError(
            "Fleet size (No of trucks) is missing from COMMENT."
        )

    if best_known_solution is None:
        raise ValueError(
            "Optimal value (BKS) is missing from COMMENT."
        )

    if edge_weight_type != "EUC_2D":
        raise ValueError(
            f"Unsupported EDGE_WEIGHT_TYPE: {edge_weight_type}"
        )

    # Data validation
    if len(depot_ids) != 1:
        raise ValueError(
            f"Expected exactly one depot, found {depot_ids}"
        )

    if len(coordinates) != dimension:
        raise ValueError(
            f"Expected {dimension} coordinate rows, "
            f"found {len(coordinates)}"
        )

    if len(node_demands) != dimension:
        raise ValueError(
            f"Expected {dimension} demand rows, "
            f"found {len(node_demands)}"
        )

    depot_id = depot_ids[0]

    if depot_id not in coordinates:
        raise ValueError("Depot coordinate is missing.")

    if depot_id not in node_demands:
        raise ValueError("Depot demand is missing.")

    if node_demands[depot_id] != 0:
        raise ValueError("Depot demand must be zero.")

    if set(coordinates) != set(node_demands):
        raise ValueError(
            "Coordinate and demand node IDs do not match."
        )

    if set(coordinates) != set(range(1, dimension + 1)):
        raise ValueError(
            "Node IDs must be consecutive integers from 1 to DIMENSION."
        )

    if capacity <= 0 or max_vehicles <= 0:
        raise ValueError(
            "Capacity and fleet size must be positive."
        )

    if best_known_solution <= 0:
        raise ValueError("BKS must be positive.")

    # Remap depot to index 0
    customer_ids = sorted(
        node_id
        for node_id in coordinates
        if node_id != depot_id
    )

    original_node_ids = [depot_id] + customer_ids

    demands = [
        node_demands[node_id]
        for node_id in original_node_ids
    ]

    # Build distance matrix
    distance_matrix = []

    for node_i in original_node_ids:
        x1, y1 = coordinates[node_i]
        row = []

        for node_j in original_node_ids:
            x2, y2 = coordinates[node_j]

            euclidean_distance = math.hypot(
                x1 - x2,
                y1 - y2
            )

            distance = math.floor(
                euclidean_distance + 0.5
            )

            row.append(distance)

        distance_matrix.append(row)

    return (
        distance_matrix,
        demands,
        capacity,
        max_vehicles,
        best_known_solution,
        original_node_ids
    )


# ============================================================
# COST AND LOAD HELPERS
# ============================================================

def calculate_route_cost(route, distance_matrix):
    if not route:
        return 0

    cost = distance_matrix[0][route[0]]

    for a, b in zip(route, route[1:]):
        cost += distance_matrix[a][b]

    cost += distance_matrix[route[-1]][0]

    return cost


def calculate_solution_cost(routes, distance_matrix):
    return sum(
        calculate_route_cost(route, distance_matrix)
        for route in routes
    )


def calculate_route_load(route, demands):
    return sum(demands[customer] for customer in route)


# ============================================================
# INDEPENDENT SOLUTION VALIDATION
# ============================================================

def validate_solution(
    routes,
    demands,
    capacity,
    max_vehicles,
    distance_matrix
):
    expected_customers = set(range(1, len(demands)))

    visited = []
    route_details = []
    route_costs = []

    capacity_valid = True
    route_structure_valid = True

    for route in routes:
        if not route:
            route_structure_valid = False
            capacity_valid = False
            continue

        if any(
            not isinstance(customer, int)
            or customer < 1
            or customer >= len(demands)
            for customer in route
        ):
            route_structure_valid = False
            continue

        load = calculate_route_load(route, demands)

        if load > capacity:
            capacity_valid = False

        visited.extend(route)

        cost = calculate_route_cost(
            route,
            distance_matrix
        )

        route_costs.append(cost)

        route_details.append({
            "route": route[:],
            "load": load,
            "distance": cost
        })

    counts = Counter(visited)

    customer_coverage_valid = (
        route_structure_valid
        and set(counts) == expected_customers
        and all(count == 1 for count in counts.values())
        and len(visited) == len(expected_customers)
    )

    used_vehicles = len(routes)

    vehicle_count_valid = (
        used_vehicles <= max_vehicles
    )

    total_distance = sum(route_costs)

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
        "used_vehicles": used_vehicles,
        "total_distance": total_distance,
        "route_details": route_details
    }


# ============================================================
# LOCAL SEARCH
# ============================================================

def local_search(
    routes,
    distance_matrix,
    demands,
    capacity,
    max_vehicles=None,
    max_iterations=LOCAL_SEARCH_MAX_ITERATIONS
):
    """
    Independent deterministic Local Search.

    Moves:
    1. Relocate
    2. Swap
    3. 2-opt

    Only strictly improving moves are accepted.

    If max_vehicles is None, the algorithm does not enforce
    the fleet-size constraint. This allows us to measure
    Local Search independently on the classical CW solution.

    Capacity and customer coverage are always preserved.
    """

    current = [route[:] for route in routes]

    def is_valid(candidate):
        visited = [
            customer
            for route in candidate
            for customer in route
        ]

        expected = set(range(1, len(demands)))

        if set(visited) != expected:
            return False

        if len(visited) != len(expected):
            return False

        if any(
            calculate_route_load(route, demands) > capacity
            for route in candidate
        ):
            return False

        if any(not route for route in candidate):
            return False

        if (
            max_vehicles is not None
            and len(candidate) > max_vehicles
        ):
            return False

        return True

    if not is_valid(current):
        raise ValueError(
            "Local Search requires a solution with valid "
            "customer coverage and route capacities."
        )

    current_cost = calculate_solution_cost(
        current,
        distance_matrix
    )

    # Best-improvement descent
    for _ in range(max_iterations):
        best_candidate = None
        best_cost = current_cost

        # ----------------------------------------------------
        # MOVE 1: RELOCATE
        # ----------------------------------------------------

        for a in range(len(current)):
            for pos_a, customer in enumerate(current[a]):
                customer_demand = demands[customer]

                for b in range(len(current)):
                    if a == b:
                        continue

                    load_b = calculate_route_load(
                        current[b],
                        demands
                    )

                    if load_b + customer_demand > capacity:
                        continue

                    for pos_b in range(len(current[b]) + 1):
                        candidate = [
                            route[:]
                            for route in current
                        ]

                        moved_customer = candidate[a].pop(pos_a)

                        # Insert into the original target route index
                        # before removing the source route.
                        candidate[b].insert(
                            pos_b,
                            moved_customer
                        )

                        # Remove the empty source route exactly once.
                        if not candidate[a]:
                            candidate.pop(a)

                        if not is_valid(candidate):
                            continue

                        candidate_cost = calculate_solution_cost(
                            candidate,
                            distance_matrix
                        )

                        if candidate_cost < best_cost - 1e-9:
                            best_cost = candidate_cost
                            best_candidate = candidate

        # ----------------------------------------------------
        # MOVE 2: SWAP
        # ----------------------------------------------------

        for a in range(len(current)):
            for b in range(a + 1, len(current)):
                route_a = current[a]
                route_b = current[b]

                load_a = calculate_route_load(route_a, demands)
                load_b = calculate_route_load(route_b, demands)

                for pos_a, customer_a in enumerate(route_a):
                    for pos_b, customer_b in enumerate(route_b):
                        new_load_a = (
                            load_a
                            - demands[customer_a]
                            + demands[customer_b]
                        )

                        new_load_b = (
                            load_b
                            - demands[customer_b]
                            + demands[customer_a]
                        )

                        if (
                            new_load_a > capacity
                            or new_load_b > capacity
                        ):
                            continue

                        candidate = [
                            route[:]
                            for route in current
                        ]

                        candidate[a][pos_a] = customer_b
                        candidate[b][pos_b] = customer_a

                        candidate_cost = calculate_solution_cost(
                            candidate,
                            distance_matrix
                        )

                        if candidate_cost < best_cost - 1e-9:
                            if is_valid(candidate):
                                best_cost = candidate_cost
                                best_candidate = candidate

        # ----------------------------------------------------
        # MOVE 3: 2-OPT
        # ----------------------------------------------------

        for route_index, route in enumerate(current):
            if len(route) < 3:
                continue

            for i in range(len(route) - 1):
                for j in range(i + 1, len(route)):
                    candidate = [
                        r[:]
                        for r in current
                    ]

                    candidate[route_index][i:j + 1] = (
                        candidate[route_index][i:j + 1][::-1]
                    )

                    candidate_cost = calculate_solution_cost(
                        candidate,
                        distance_matrix
                    )

                    if candidate_cost < best_cost - 1e-9:
                        if is_valid(candidate):
                            best_cost = candidate_cost
                            best_candidate = candidate

        # No improving move found
        if best_candidate is None:
            break

        current = best_candidate
        current_cost = best_cost

    if not is_valid(current):
        raise RuntimeError(
            "Local Search returned an invalid solution."
        )

    return current


# ============================================================
# ALGORITHM WRAPPERS
# ============================================================

def solve_classical(D, demands, capacity, max_vehicles):
    return clarke_wright(
        D,
        demands,
        capacity
    )


def solve_fleet_repair(D, demands, capacity, max_vehicles):
    return clarke_wright_fleet_repair(
        D,
        demands,
        capacity,
        max_vehicles
    )


def solve_classical_local_search(
    D,
    demands,
    capacity,
    max_vehicles
):
    """
    Local Search directly starts from classical Clarke-Wright.
    Fleet Repair is NOT called here.
    """

    initial_routes = clarke_wright(
        D,
        demands,
        capacity
    )

    return local_search(
        initial_routes,
        D,
        demands,
        capacity,
        max_vehicles=None
    )


def solve_repair_local_search(
    D,
    demands,
    capacity,
    max_vehicles
):
    """
    Fleet Repair is applied first.
    Local Search is then applied to the repaired solution.
    """

    repaired_routes = clarke_wright_fleet_repair(
        D,
        demands,
        capacity,
        max_vehicles
    )

    return local_search(
        repaired_routes,
        D,
        demands,
        capacity,
        max_vehicles=max_vehicles
    )


# ============================================================
# RUN AND EVALUATE ALGORITHM
# ============================================================

def evaluate_algorithm(
    distance_matrix,
    demands,
    capacity,
    max_vehicles,
    bks,
    algorithm_name,
    solver
):
    print(f"\nRunning: {algorithm_name}")

    runtimes = []
    run_costs = []

    first_routes = None
    identical_routes_runs = 0

    for _ in range(RUNTIME_REPEATS):
        start_time = time.perf_counter()

        current = solver(
            distance_matrix,
            demands,
            capacity,
            max_vehicles
        )

        runtimes.append(
            time.perf_counter() - start_time
        )

        run_costs.append(
            calculate_solution_cost(
                current,
                distance_matrix
            )
        )

        if first_routes is None:
            first_routes = [
                route[:]
                for route in current
            ]

        if current == first_routes:
            identical_routes_runs += 1

    routes = first_routes

    identical_cost_runs = sum(
        1
        for cost in run_costs
        if cost == run_costs[0]
    )

    deterministic = (
        identical_routes_runs == RUNTIME_REPEATS
        and identical_cost_runs == RUNTIME_REPEATS
    )

    runtime_seconds = statistics.mean(runtimes)

    runtime_std_seconds = (
        statistics.stdev(runtimes)
        if len(runtimes) > 1
        else 0.0
    )

    runtime_min_seconds = min(runtimes)
    runtime_max_seconds = max(runtimes)

    validation = validate_solution(
        routes,
        demands,
        capacity,
        max_vehicles,
        distance_matrix
    )

    total_distance = validation["total_distance"]

    algorithm_cost = calculate_solution_cost(
        routes,
        distance_matrix
    )

    if algorithm_cost != total_distance:
        raise AssertionError(
            "Algorithm cost does not match independent validation."
        )

    gap_percent = (
        100.0 * (total_distance - bks) / bks
    )

    print("-" * 60)

    print(f"Total distance      : {total_distance}")
    print(f"Best known solution : {bks}")
    print(f"Gap                 : {gap_percent:.2f}%")

    print(
        f"Vehicles used       : "
        f"{validation['used_vehicles']} / {max_vehicles}"
    )

    print(
        f"Runtime mean ({RUNTIME_REPEATS} runs): "
        f"{runtime_seconds:.8f} seconds"
    )

    print(
        f"Runtime std dev     : "
        f"{runtime_std_seconds:.8f} seconds"
    )

    print("\nDETERMINISM CHECK")

    print(
        f"Identical routes    : "
        f"{identical_routes_runs} / {RUNTIME_REPEATS}"
    )

    print(
        f"Identical cost      : "
        f"{identical_cost_runs} / {RUNTIME_REPEATS}"
    )

    print(
        f"Deterministic       : "
        f"{'PASSED' if deterministic else 'FAILED'}"
    )

    print("\nINDEPENDENT VALIDATION")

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

    if not validation["vehicle_count_valid"]:
        print(
            f"NOTE: {algorithm_name} used "
            f"{validation['used_vehicles']} routes (K = {max_vehicles}). "
            "The fleet limit is exceeded."
        )

    return {
        "algorithm": algorithm_name,
        "routes": routes,
        "total_distance": total_distance,
        "bks": bks,
        "gap_percent": round(gap_percent, 4),
        "vehicles_used": validation["used_vehicles"],
        "max_vehicles": max_vehicles,
        "runtime_seconds": round(runtime_seconds, 8),
        "runtime_std_seconds": round(runtime_std_seconds, 8),
        "runtime_min_seconds": round(runtime_min_seconds, 8),
        "runtime_max_seconds": round(runtime_max_seconds, 8),
        "runtime_runs": RUNTIME_REPEATS,
        "identical_routes_runs": identical_routes_runs,
        "identical_cost_runs": identical_cost_runs,
        "deterministic": deterministic,
        "customer_coverage": validation["customer_coverage_valid"],
        "capacity_valid": validation["capacity_valid"],
        "vehicle_limit_valid": validation["vehicle_count_valid"],
        "feasible": validation["feasible"],
        "route_details": validation["route_details"]
    }


# ============================================================
# PRINT ROUTE DETAILS
# ============================================================

def print_route_details(
    result,
    original_node_ids,
    capacity
):
    print("\nROUTE DETAILS")
    print("=" * 75)

    for route_number, detail in enumerate(
        result["route_details"],
        start=1
    ):
        original_ids = [
            original_node_ids[index]
            for index in detail["route"]
        ]

        print(
            f"Vehicle {route_number}: "
            f"Depot -> {original_ids} -> Depot | "
            f"Load: {detail['load']}/{capacity} | "
            f"Distance: {detail['distance']}"
        )


# ============================================================
# RUN ONE BENCHMARK INSTANCE
# ============================================================

def run_benchmark(instance_file):
    file_path = DATA_DIR / instance_file

    print("\n" + "=" * 80)
    print(f"BENCHMARK INSTANCE: {instance_file}")
    print("=" * 80)

    (
        distance_matrix,
        demands,
        capacity,
        max_vehicles,
        bks,
        original_node_ids
    ) = parse_vrp_file(file_path)

    customer_count = len(demands) - 1
    total_demand = sum(demands[1:])

    print(f"Customers           : {customer_count}")
    print(f"Total demand        : {total_demand}")
    print(f"Vehicle capacity    : {capacity}")
    print(f"Maximum vehicles    : {max_vehicles}")
    print(f"Best known solution : {bks}")

    algorithms = [
        (
            "Classical Clarke-Wright",
            solve_classical
        ),
        (
            "Clarke-Wright + Fleet Repair",
            solve_fleet_repair
        ),
        (
            "Classical CW + Local Search",
            solve_classical_local_search
        ),
        (
            "CW + Fleet Repair + Local Search",
            solve_repair_local_search
        )
    ]

    summaries = []

    for algorithm_name, solver in algorithms:
        result = evaluate_algorithm(
            distance_matrix,
            demands,
            capacity,
            max_vehicles,
            bks,
            algorithm_name,
            solver
        )

        if instance_file == "A-n45-k6.vrp":
            print_route_details(
                result,
                original_node_ids,
                capacity
            )

        summaries.append({
            "instance": instance_file,
            "customers": customer_count,
            "total_demand": total_demand,
            "algorithm": algorithm_name,
            "total_distance": result["total_distance"],
            "bks": result["bks"],
            "gap_percent": result["gap_percent"],
            "vehicles_used": result["vehicles_used"],
            "max_vehicles": result["max_vehicles"],
            "runtime_seconds": result["runtime_seconds"],
            "runtime_std_seconds": result["runtime_std_seconds"],
            "runtime_min_seconds": result["runtime_min_seconds"],
            "runtime_max_seconds": result["runtime_max_seconds"],
            "runtime_runs": result["runtime_runs"],
            "identical_routes_runs": result["identical_routes_runs"],
            "identical_cost_runs": result["identical_cost_runs"],
            "deterministic": result["deterministic"],
            "customer_coverage": result["customer_coverage"],
            "capacity_valid": result["capacity_valid"],
            "vehicle_limit_valid": result["vehicle_limit_valid"],
            "feasible": result["feasible"]
        })

    return summaries


# ============================================================
# SAVE RESULTS TO CSV
# ============================================================

def save_results(results):
    RESULTS_DIR.mkdir(
        parents=True,
        exist_ok=True
    )

    if not results:
        print("No benchmark results to save.")
        return

    fieldnames = list(results[0].keys())

    with CSV_OUTPUT.open(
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

    print(
        f"\nBenchmark results saved to:\n{CSV_OUTPUT}"
    )


# ============================================================
# PRINT FINAL SUMMARY
# ============================================================

def print_final_summary(results):
    print("\n")
    print("=" * 175)
    print("FINAL CLARKE-WRIGHT AND LOCAL SEARCH BENCHMARK")
    print("=" * 175)

    print(
        f"{'Instance':<18}"
        f"{'Algorithm':<38}"
        f"{'Cost':>9}"
        f"{'BKS':>9}"
        f"{'Gap':>10}"
        f"{'Vehicles':>12}"
        f"{'Feasible':>12}"
        f"{'Mean(ms)':>11}"
        f"{'Std(ms)':>10}"
        f"{'Determ.':>10}"
    )

    print("-" * 175)

    for result in results:
        vehicle_text = (
            f"{result['vehicles_used']}/"
            f"{result['max_vehicles']}"
        )

        print(
            f"{result['instance']:<18}"
            f"{result['algorithm']:<38}"
            f"{result['total_distance']:>9}"
            f"{result['bks']:>9}"
            f"{result['gap_percent']:>9.2f}%"
            f"{vehicle_text:>12}"
            f"{str(result['feasible']):>12}"
            f"{result['runtime_seconds'] * 1000:>11.3f}"
            f"{result['runtime_std_seconds'] * 1000:>10.3f}"
            f"{'PASSED' if result['deterministic'] else 'FAILED':>10}"
        )

    print("=" * 175)


# ============================================================
# MAIN
# ============================================================

def main():
    print("\nMEDIDRONE CVRP BENCHMARK")

    print(
        "Classical Clarke-Wright, Fleet Repair and "
        "Independent Local Search Comparison"
    )

    print("-" * 75)

    print(f"Project folder : {PROJECT_DIR}")
    print(f"Data folder    : {DATA_DIR}")
    print(f"Results folder : {RESULTS_DIR}")

    all_results = []
    failed_instances = []

    for instance_file in INSTANCE_FILES:
        try:
            result = run_benchmark(instance_file)
            all_results.extend(result)

        except Exception as error:
            failed_instances.append(instance_file)

            print(
                f"\nERROR while testing {instance_file}: "
                f"{type(error).__name__}: {error}"
            )

    if all_results:
        save_results(all_results)
        print_final_summary(all_results)

    else:
        print("\nNo benchmark instance completed successfully.")

    if failed_instances:
        print("\nInstances that could not be completed:")

        for instance in failed_instances:
            print(f"- {instance}")

    if len(failed_instances) == 0:
        print(
            "\nAll benchmark instances completed."
        )

    else:
        print(
            "\nBenchmark finished with missing or failed instances."
        )


# ============================================================
# SCRIPT ENTRY POINT
# ============================================================

if __name__ == "__main__":
    main()
