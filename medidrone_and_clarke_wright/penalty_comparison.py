
import csv
import math
from pathlib import Path

from clarke_wright import clarke_wright


# Project parameters
DEPOT = (500, 500)
BOSPHORUS_X = 500
CAPACITY = 100
PENALTIES = [0, 150]


def get_side(point):
    return "Europe" if point[0] < BOSPHORUS_X else "Asia"


def load_instance(file_path):
    clinics = []
    demands = [0]

    with open(file_path, "r", newline="", encoding="utf-8") as file:
        reader = csv.DictReader(file)

        required_columns = {"x", "y", "demand"}
        if not reader.fieldnames or not required_columns.issubset(reader.fieldnames):
            raise ValueError("Input CSV must contain x, y and demand columns.")

        for row_number, row in enumerate(reader, start=2):
            try:
                x = float(row["x"])
                y = float(row["y"])
                demand = int(row["demand"])
            except (TypeError, ValueError):
                raise ValueError(f"Invalid data in CSV row {row_number}.")

            if not math.isfinite(x) or not math.isfinite(y):
                raise ValueError(f"Non-finite coordinates in row {row_number}.")

            if not (0 <= x <= 1000 and 0 <= y <= 1000):
                raise ValueError(f"Coordinates out of bounds in row {row_number}.")

            if not 1 <= demand <= 30:
                raise ValueError(f"Invalid demand in row {row_number}.")

            clinics.append((x, y))
            demands.append(demand)

    if not clinics:
        raise ValueError("No clinics found in the input file.")

    return clinics, demands


def create_distance_matrix(clinics, penalty):
    if not math.isfinite(penalty) or penalty < 0:
        raise ValueError("Penalty must be a finite non-negative number.")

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


def calculate_total_distance(routes, matrix):
    total = 0.0

    for route in routes:
        for i in range(len(route) - 1):
            total += matrix[route[i]][route[i + 1]]

    return total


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


def validate_solution(routes, demands, clinic_count, vehicle_limit):
    expected_clinics = set(range(1, clinic_count + 1))
    visited = []

    if len(routes) > vehicle_limit:
        raise ValueError("Vehicle limit exceeded.")

    for route in routes:
        if len(route) < 3 or route[0] != 0 or route[-1] != 0:
            raise ValueError("Invalid route structure.")

        if 0 in route[1:-1]:
            raise ValueError("Depot cannot appear inside a route.")

        for clinic in route[1:-1]:
            if not isinstance(clinic, int) or clinic not in expected_clinics:
                raise ValueError("Invalid clinic ID.")

        route_demand = sum(demands[clinic] for clinic in route[1:-1])

        if route_demand > CAPACITY:
            raise ValueError("Vehicle capacity exceeded.")

        visited.extend(route[1:-1])

    if len(visited) != clinic_count or set(visited) != expected_clinics:
        raise ValueError("Clinics are missing or duplicated.")

    return True


def get_customer_groups(routes):
    return sorted(
        tuple(sorted(route[1:-1]))
        for route in routes
    )


def save_matrix(matrix, output_path):
    with open(output_path, "w", newline="", encoding="utf-8") as file:
        writer = csv.writer(file)
        writer.writerows(matrix)


def save_routes(routes, demands, output_path):
    with open(output_path, "w", newline="", encoding="utf-8") as file:
        writer = csv.writer(file)

        writer.writerow(["route_id", "clinic_sequence", "total_demand"])

        for route_id, route in enumerate(routes, start=1):
            route_demand = sum(demands[clinic] for clinic in route[1:-1])

            writer.writerow([
                route_id,
                "-".join(map(str, route)),
                route_demand
            ])


def main():
    project_root = Path(__file__).resolve().parent.parent
    data_folder = project_root / "data"
    results_folder = project_root / "results"

    # Create results folder if it does not exist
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
        matrix = create_distance_matrix(clinics, penalty)

        routes = clarke_wright(matrix, demands, CAPACITY)

        validate_solution(
            routes,
            demands,
            len(clinics),
            vehicle_limit
        )

        total_distance = calculate_total_distance(routes, matrix)

        crossing_routes, crossing_legs = count_crossings(
            routes,
            locations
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

        results.append({
            "penalty": penalty,
            "routes": len(routes),
            "total_distance": round(total_distance, 2),
            "crossing_routes": crossing_routes,
            "crossing_legs": crossing_legs
        })

        print(f"\n========== PENALTY: {penalty} ==========")
        print("Number of clinics:", len(clinics))
        print("Total demand:", total_demand)
        print("Number of routes:", len(routes))
        print("Total distance:", round(total_distance, 2))
        print("Routes crossing the Bosphorus:", crossing_routes)
        print("Total crossing legs:", crossing_legs)
        print("Feasibility validation: PASSED")

    # Compare customer assignments between penalty scenarios
    same_customer_groups = (
        get_customer_groups(solutions[PENALTIES[0]])
        == get_customer_groups(solutions[PENALTIES[1]])
    )

    distance_increase = (
        results[1]["total_distance"] - results[0]["total_distance"]
    )

    expected_increase = (
        results[1]["crossing_legs"] * PENALTIES[1]
        - results[0]["crossing_legs"] * PENALTIES[0]
    )

    increase_consistent = math.isclose(
        distance_increase,
        expected_increase,
        rel_tol=1e-9,
        abs_tol=0.01
    )

    print("\n========== COMPARISON ==========")
    print("Same customer groups:", same_customer_groups)
    print("Distance increase:", round(distance_increase, 2))
    print("Expected increase from crossing penalties:", round(expected_increase, 2))
    print("Distance increase validation:", "PASSED" if increase_consistent else "FAILED")

    if not increase_consistent:
        raise ValueError("Distance increase does not match the crossing penalty.")

    # Save comparison summary
    summary_path = results_folder / "penalty_comparison_summary.csv"

    with open(summary_path, "w", newline="", encoding="utf-8") as file:
        fieldnames = [
            "penalty",
            "routes",
            "total_distance",
            "crossing_routes",
            "crossing_legs",
            "same_customer_groups",
            "distance_increase",
            "expected_increase"
        ]

        writer = csv.DictWriter(file, fieldnames=fieldnames)
        writer.writeheader()

        for index, result in enumerate(results):
            writer.writerow({
                **result,
                "same_customer_groups": same_customer_groups,
                "distance_increase": round(distance_increase, 2),
                "expected_increase": round(expected_increase, 2)
            })

    print("\nSummary saved to:", summary_path)
    print("================================")


if __name__ == "__main__":
    main()
