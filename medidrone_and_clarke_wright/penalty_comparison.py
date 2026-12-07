
import csv
import math
import time
from pathlib import Path

from clarke_wright import clarke_wright


# ==================================================
# PROJECT PARAMETERS
# ==================================================

DEPOT = (500, 500)
BOSPHORUS_X = 500
CAPACITY = 100
PENALTIES = [0, 150]
DEFAULT_PENALTY = 150


# ==================================================
# LOCATION HELPERS
# ==================================================

def get_side(point):
    return "Europe" if point[0] < BOSPHORUS_X else "Asia"


def get_project_root():
    script_folder = Path(__file__).resolve().parent

    if (script_folder / "data" / "medidrone_instance.csv").exists():
        return script_folder

    if (script_folder.parent / "data" / "medidrone_instance.csv").exists():
        return script_folder.parent

    raise FileNotFoundError(
        "Could not find data/medidrone_instance.csv. "
        "Check your project folder structure."
    )


# ==================================================
# LOAD INSTANCE
# ==================================================

def load_instance(file_path):
    clinics = []
    demands = [0]

    with open(file_path, "r", newline="", encoding="utf-8") as file:
        reader = csv.DictReader(file)

        required_columns = {"x", "y", "demand"}

        if not reader.fieldnames or not required_columns.issubset(reader.fieldnames):
            raise ValueError(
                "Input CSV must contain x, y and demand columns."
            )

        for row_number, row in enumerate(reader, start=2):
            try:
                x = float(row["x"])
                y = float(row["y"])
                demand_value = float(row["demand"])

                if not demand_value.is_integer():
                    raise ValueError

                demand = int(demand_value)

            except (TypeError, ValueError):
                raise ValueError(
                    f"Invalid data in CSV row {row_number}."
                )

            if not math.isfinite(x) or not math.isfinite(y):
                raise ValueError(
                    f"Non-finite coordinates in row {row_number}."
                )

            if not (0 <= x <= 1000 and 0 <= y <= 1000):
                raise ValueError(
                    f"Coordinates out of bounds in row {row_number}."
                )

            if not 1 <= demand <= 30:
                raise ValueError(
                    f"Invalid demand in row {row_number}."
                )

            clinics.append((x, y))
            demands.append(demand)

    if not clinics:
        raise ValueError("No clinics found in the input file.")

    return clinics, demands


# ==================================================
# DISTANCE MATRIX
# ==================================================

def create_distance_matrix(clinics, penalty):
    if not math.isfinite(penalty) or penalty < 0:
        raise ValueError(
            "Penalty must be a finite non-negative number."
        )

    locations = [DEPOT] + clinics
    size = len(locations)

    matrix = [[0.0] * size for _ in range(size)]

    for i in range(size):
        for j in range(i + 1, size):

            distance = math.hypot(
                locations[i][0] - locations[j][0],
                locations[i][1] - locations[j][1]
            )

            if get_side(locations[i]) != get_side(locations[j]):
                distance += penalty

            matrix[i][j] = distance
            matrix[j][i] = distance

    return matrix


# ==================================================
# DISTANCE CALCULATIONS
# ==================================================

def calculate_total_distance(routes, matrix):
    total = 0.0

    for route in routes:
        for i in range(len(route) - 1):
            total += matrix[route[i]][route[i + 1]]

    return total


def calculate_base_distance(routes, locations):
    total = 0.0

    for route in routes:
        for i in range(len(route) - 1):
            point_a = locations[route[i]]
            point_b = locations[route[i + 1]]

            total += math.hypot(
                point_a[0] - point_b[0],
                point_a[1] - point_b[1]
            )

    return total


# ==================================================
# BOSPHORUS CROSSING ANALYSIS
# ==================================================

def count_crossings(routes, locations):
    crossing_routes = 0
    crossing_legs = 0

    for route in routes:
        route_crosses = False

        for i in range(len(route) - 1):

            if get_side(locations[route[i]]) != get_side(locations[route[i + 1]]):
                route_crosses = True
                crossing_legs += 1

        if route_crosses:
            crossing_routes += 1

    return crossing_routes, crossing_legs


# ==================================================
# SOLUTION VALIDATION
# ==================================================

def validate_solution(routes, demands, clinic_count):
    expected_clinics = set(range(1, clinic_count + 1))
    visited = []

    for route in routes:

        if len(route) < 3 or route[0] != 0 or route[-1] != 0:
            raise ValueError("Invalid route structure.")

        if 0 in route[1:-1]:
            raise ValueError("Depot cannot appear inside a route.")

        for clinic in route[1:-1]:

            if not isinstance(clinic, int) or clinic not in expected_clinics:
                raise ValueError("Invalid clinic ID.")

        route_demand = sum(
            demands[clinic] for clinic in route[1:-1]
        )

        if route_demand > CAPACITY:
            raise ValueError("Vehicle capacity exceeded.")

        visited.extend(route[1:-1])

    if len(visited) != clinic_count or set(visited) != expected_clinics:
        raise ValueError("Clinics are missing or duplicated.")

    return True


# ==================================================
# ROUTE HELPERS
# ==================================================

def get_customer_groups(routes):
    return sorted(
        tuple(sorted(route[1:-1]))
        for route in routes
    )


# ==================================================
# SAVE FUNCTIONS
# ==================================================

def save_matrix(matrix, output_path):
    with open(output_path, "w", newline="", encoding="utf-8") as file:
        writer = csv.writer(file)
        writer.writerows(matrix)


def save_routes(routes, demands, output_path):
    with open(output_path, "w", newline="", encoding="utf-8") as file:
        writer = csv.writer(file)

        writer.writerow([
            "route_id",
            "clinic_sequence",
            "total_demand"
        ])

        for route_id, route in enumerate(routes, start=1):

            route_demand = sum(
                demands[clinic] for clinic in route[1:-1]
            )

            writer.writerow([
                route_id,
                "-".join(map(str, route)),
                route_demand
            ])


# ==================================================
# MAIN
# ==================================================

def main():
    project_root = get_project_root()

    data_folder = project_root / "data"
    results_folder = project_root / "results"

    results_folder.mkdir(parents=True, exist_ok=True)

    clinics, demands = load_instance(
        data_folder / "medidrone_instance.csv"
    )

    locations = [DEPOT] + clinics

    total_demand = sum(demands)
    vehicle_limit = math.ceil(total_demand / CAPACITY) + 1

    results = []
    solutions = {}

    for penalty in PENALTIES:

        print(f"\n========== PENALTY: {penalty} ==========")

        matrix = create_distance_matrix(clinics, penalty)

        # Run ONLY the classical Clarke-Wright algorithm.
        start_time = time.perf_counter()

        customer_routes = clarke_wright(
            matrix,
            demands,
            CAPACITY
        )

        algorithm_runtime = time.perf_counter() - start_time

        # Add depot at the beginning and end of each route.
        routes = [
            [0] + route + [0]
            for route in customer_routes
        ]

        # Validate capacity and customer coverage.
        # Classical Clarke-Wright is allowed to exceed K.
        validate_solution(
            routes,
            demands,
            len(clinics)
        )

        total_distance = calculate_total_distance(
            routes,
            matrix
        )

        base_distance = calculate_base_distance(
            routes,
            locations
        )

        crossing_routes, crossing_legs = count_crossings(
            routes,
            locations
        )

        penalty_cost = crossing_legs * penalty

        # Check the distance decomposition.
        if not math.isclose(
            total_distance,
            base_distance + penalty_cost,
            rel_tol=1e-9,
            abs_tol=0.01
        ):
            raise ValueError(
                "Distance decomposition validation failed."
            )

        solutions[penalty] = routes

        save_matrix(
            matrix,
            data_folder / f"distance_matrix_P{penalty}.csv"
        )

        save_routes(
            routes,
            demands,
            results_folder / f"routes_P{penalty}.csv"
        )

        result = {
            "penalty": penalty,
            "algorithm": "Classical Clarke-Wright",
            "algorithm_runtime_seconds": round(algorithm_runtime, 6),
            "routes": len(routes),
            "vehicle_limit": vehicle_limit,
            "vehicle_limit_exceeded": len(routes) > vehicle_limit,
            "total_distance": round(total_distance, 2),
            "base_distance": round(base_distance, 2),
            "penalty_cost": round(penalty_cost, 2),
            "crossing_routes": crossing_routes,
            "crossing_legs": crossing_legs
        }

        results.append(result)

        print("Algorithm: Classical Clarke-Wright")
        print("Number of clinics:", len(clinics))
        print("Total demand:", total_demand)
        print("Vehicle limit K:", vehicle_limit)
        print("Algorithm runtime (seconds):", round(algorithm_runtime, 6))
        print("Number of routes:", len(routes))
        print("Vehicle limit exceeded:", len(routes) > vehicle_limit)
        print("Total distance:", round(total_distance, 2))
        print("Base distance:", round(base_distance, 2))
        print("Crossing penalty cost:", round(penalty_cost, 2))
        print("Routes crossing the Bosphorus:", crossing_routes)
        print("Total crossing legs:", crossing_legs)
        print("Capacity and coverage validation: PASSED")
        print("Distance decomposition: PASSED")

        # Save the default scenario for other project files.
        if penalty == DEFAULT_PENALTY:

            save_matrix(
                matrix,
                data_folder / "distance_matrix.csv"
            )

            save_routes(
                routes,
                demands,
                results_folder / "routes.csv"
            )

    # ==================================================
    # COMPARE PENALTY SCENARIOS
    # ==================================================

    same_customer_groups = (
        get_customer_groups(solutions[PENALTIES[0]])
        == get_customer_groups(solutions[PENALTIES[1]])
    )

    distance_increase = (
        results[1]["total_distance"]
        - results[0]["total_distance"]
    )

    base_distance_change = (
        results[1]["base_distance"]
        - results[0]["base_distance"]
    )

    penalty_cost_change = (
        results[1]["penalty_cost"]
        - results[0]["penalty_cost"]
    )

    print("\n========== COMPARISON ==========")

    print("Algorithm: Classical Clarke-Wright")
    print("Same customer groups:", same_customer_groups)
    print("Distance increase:", round(distance_increase, 2))
    print("Base distance change:", round(base_distance_change, 2))
    print("Crossing penalty cost change:", round(penalty_cost_change, 2))

    decomposition_passed = math.isclose(
        distance_increase,
        base_distance_change + penalty_cost_change,
        rel_tol=1e-9,
        abs_tol=0.01
    )

    print(
        "Distance decomposition check:",
        "PASSED" if decomposition_passed else "FAILED"
    )

    if not decomposition_passed:
        raise ValueError(
            "Comparison distance decomposition failed."
        )

    # ==================================================
    # SAVE COMPARISON SUMMARY
    # ==================================================

    summary_path = results_folder / "penalty_comparison_summary.csv"

    with open(summary_path, "w", newline="", encoding="utf-8") as file:

        fieldnames = [
            "penalty",
            "algorithm",
            "algorithm_runtime_seconds",
            "routes",
            "vehicle_limit",
            "vehicle_limit_exceeded",
            "total_distance",
            "base_distance",
            "penalty_cost",
            "crossing_routes",
            "crossing_legs",
            "same_customer_groups",
            "distance_increase",
            "base_distance_change",
            "penalty_cost_change"
        ]

        writer = csv.DictWriter(
            file,
            fieldnames=fieldnames
        )

        writer.writeheader()

        for result in results:

            writer.writerow({
                **result,
                "same_customer_groups": same_customer_groups,
                "distance_increase": round(distance_increase, 2),
                "base_distance_change": round(base_distance_change, 2),
                "penalty_cost_change": round(penalty_cost_change, 2)
            })

    print("\nSummary saved to:", summary_path)
    print("Default routes saved to:", results_folder / "routes.csv")
    print("Default matrix saved to:", data_folder / "distance_matrix.csv")
    print("\n========== ALL TESTS COMPLETED ==========")


if __name__ == "__main__":
    main()
