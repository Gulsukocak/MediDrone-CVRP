
import csv
import math
import sys
from pathlib import Path


# ==================================================
# PROJECT PARAMETERS
# ==================================================

CAPACITY = 100

INPUT_DATA = "medidrone_instance.csv"
INPUT_ROUTES = "routes.csv"
INPUT_MATRIX = "distance_matrix.csv"


# ==================================================
# LOAD CLINIC DEMANDS
# ==================================================

def load_demands(data_folder):

    demands = [0]

    with open(data_folder / INPUT_DATA, "r", encoding="utf-8") as file:
        reader = csv.DictReader(file)

        if reader.fieldnames is None or "demand" not in reader.fieldnames:
            raise ValueError("The demand column is missing from the instance file.")

        for row in reader:
            demand = int(row["demand"])

            if not 0 < demand <= CAPACITY:
                raise ValueError(
                    "Every clinic demand must be between 1 and vehicle capacity."
                )

            demands.append(demand)

    if len(demands) == 1:
        raise ValueError("No clinic demands found.")

    return demands


# ==================================================
# LOAD SAVED ROUTES
# ==================================================

def load_routes(results_folder):

    routes = []
    recorded_demands = []

    with open(results_folder / INPUT_ROUTES, "r", encoding="utf-8") as file:
        reader = csv.DictReader(file)

        required_columns = {"clinic_sequence", "total_demand"}

        if reader.fieldnames is None or not required_columns.issubset(reader.fieldnames):
            raise ValueError("Required columns are missing from routes.csv.")

        for row in reader:

            route = [
                int(node)
                for node in row["clinic_sequence"].split("-")
            ]

            recorded_demand = int(row["total_demand"])

            routes.append(route)
            recorded_demands.append(recorded_demand)

    if not routes:
        raise ValueError("No routes found.")

    return routes, recorded_demands


# ==================================================
# LOAD DISTANCE MATRIX
# ==================================================

def load_distance_matrix(data_folder):

    with open(data_folder / INPUT_MATRIX, "r", encoding="utf-8") as file:
        reader = csv.reader(file)

        matrix = [
            [float(value) for value in row]
            for row in reader
            if row
        ]

    if not matrix:
        raise ValueError("Distance matrix is empty.")

    return matrix


# ==================================================
# CHECK SOLUTION FEASIBILITY
# ==================================================

def check_solution(routes, recorded_demands, demands, distance_matrix):

    num_clinics = len(demands) - 1
    num_locations = num_clinics + 1

    # --------------------------------------------------
    # 1. CHECK DISTANCE MATRIX
    # --------------------------------------------------

    matrix_dimensions_ok = (
        len(distance_matrix) == num_locations
        and all(len(row) == num_locations for row in distance_matrix)
    )

    matrix_values_ok = (
        matrix_dimensions_ok
        and all(
            math.isfinite(value) and value >= 0
            for row in distance_matrix
            for value in row
        )
    )

    matrix_symmetric = (
        matrix_values_ok
        and all(
            math.isclose(
                distance_matrix[i][j],
                distance_matrix[j][i],
                rel_tol=1e-9,
                abs_tol=1e-9
            )
            for i in range(num_locations)
            for j in range(i + 1, num_locations)
        )
    )

    matrix_diagonal_ok = (
        matrix_values_ok
        and all(
            math.isclose(
                distance_matrix[i][i],
                0.0,
                abs_tol=1e-9
            )
            for i in range(num_locations)
        )
    )

    matrix_ok = (
        matrix_dimensions_ok
        and matrix_values_ok
        and matrix_symmetric
        and matrix_diagonal_ok
    )

    # --------------------------------------------------
    # 2. CHECK ROUTE STRUCTURE
    # --------------------------------------------------

    depot_ok = all(
        len(route) >= 3
        and route[0] == 0
        and route[-1] == 0
        and 0 not in route[1:-1]
        for route in routes
    )

    # --------------------------------------------------
    # 3. CHECK CLINIC IDs
    # --------------------------------------------------

    valid_ids = all(
        1 <= clinic <= num_clinics
        for route in routes
        for clinic in route[1:-1]
    )

    # --------------------------------------------------
    # 4. CHECK EVERY CLINIC IS VISITED EXACTLY ONCE
    # --------------------------------------------------

    visited = [
        clinic
        for route in routes
        for clinic in route[1:-1]
    ]

    all_clinics_visited_once = (
        depot_ok
        and valid_ids
        and len(visited) == num_clinics
        and len(set(visited)) == num_clinics
        and set(visited) == set(range(1, num_clinics + 1))
    )

    # --------------------------------------------------
    # 5. CHECK VEHICLE CAPACITIES
    # --------------------------------------------------

    route_demands = [
        sum(
            demands[clinic]
            for clinic in route[1:-1]
        )
        if (
            len(route) >= 3
            and all(1 <= clinic <= num_clinics for clinic in route[1:-1])
        )
        else float("inf")
        for route in routes
    ]

    capacity_ok = (
        valid_ids
        and depot_ok
        and all(demand <= CAPACITY for demand in route_demands)
    )

    # --------------------------------------------------
    # 6. CHECK VEHICLE COUNT
    # --------------------------------------------------

    vehicle_limit = math.ceil(
        sum(demands[1:]) / CAPACITY
    ) + 1

    vehicle_count_ok = (
        0 < len(routes) <= vehicle_limit
    )

    # --------------------------------------------------
    # 7. CHECK RECORDED ROUTE DEMANDS
    # --------------------------------------------------

    recorded_demand_ok = (
        len(recorded_demands) == len(routes)
        and all(
            saved == calculated
            for saved, calculated in zip(recorded_demands, route_demands)
        )
    )

    # --------------------------------------------------
    # 8. INDEPENDENTLY CALCULATE TOTAL DISTANCE
    # --------------------------------------------------

    total_distance = None

    if matrix_ok and valid_ids and depot_ok:
        total_distance = sum(
            distance_matrix[route[i]][route[i + 1]]
            for route in routes
            for i in range(len(route) - 1)
        )

    # --------------------------------------------------
    # RETURN RESULTS
    # --------------------------------------------------

    return {
        "matrix_ok": matrix_ok,
        "depot_ok": depot_ok,
        "valid_ids": valid_ids,
        "all_clinics_visited_once": all_clinics_visited_once,
        "capacity_ok": capacity_ok,
        "vehicle_count_ok": vehicle_count_ok,
        "recorded_demand_ok": recorded_demand_ok,
        "total_distance": total_distance
    }


# ==================================================
# MAIN PROGRAM
# ==================================================

if __name__ == "__main__":

    project_root = Path(__file__).resolve().parent.parent

    data_folder = project_root / "data"
    results_folder = project_root / "results"

    try:

        # Load input files
        demands = load_demands(data_folder)

        routes, recorded_demands = load_routes(results_folder)

        distance_matrix = load_distance_matrix(data_folder)

        # Run independent feasibility checks
        results = check_solution(
            routes,
            recorded_demands,
            demands,
            distance_matrix
        )

        # Display validation results
        print("\n========== INDEPENDENT FEASIBILITY CHECK ==========")

        print(
            "Distance matrix validation:",
            "PASSED" if results["matrix_ok"] else "FAILED"
        )

        print(
            "Depot validation:",
            "PASSED" if results["depot_ok"] else "FAILED"
        )

        print(
            "Clinic ID validation:",
            "PASSED" if results["valid_ids"] else "FAILED"
        )

        print(
            "Every clinic visited exactly once:",
            "PASSED" if results["all_clinics_visited_once"] else "FAILED"
        )

        print(
            "Vehicle capacity validation:",
            "PASSED" if results["capacity_ok"] else "FAILED"
        )

        print(
            "Vehicle count validation:",
            "PASSED" if results["vehicle_count_ok"] else "FAILED"
        )

        print(
            "Recorded route demands validation:",
            "PASSED" if results["recorded_demand_ok"] else "FAILED"
        )

        if results["total_distance"] is not None:
            print(
                "Independently calculated total distance:",
                round(results["total_distance"], 2)
            )
        else:
            print("Total distance: Could not be calculated.")

        # Final result
        all_checks_passed = all([
            results["matrix_ok"],
            results["depot_ok"],
            results["valid_ids"],
            results["all_clinics_visited_once"],
            results["capacity_ok"],
            results["vehicle_count_ok"],
            results["recorded_demand_ok"],
            results["total_distance"] is not None
        ])

        print("---------------------------------------------------")
        print("OVERALL RESULT:", "PASS" if all_checks_passed else "FAIL")
        print("===================================================")

        # Return an error code if any check fails
        if not all_checks_passed:
            sys.exit(1)

    except (FileNotFoundError, KeyError, ValueError, IndexError, OverflowError) as error:

        print("\nValidation error:", error)
        sys.exit(1)
