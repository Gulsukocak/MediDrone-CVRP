
import csv
import math
import time
from pathlib import Path


# ==================================================
# PROJECT PARAMETERS
# ==================================================

CAPACITY = 100


# ==================================================
# INITIALIZE ROUTES
# ==================================================

def initialize_routes(num_clinics):
    # Initially, each clinic has its own route
    return [[0, clinic, 0] for clinic in range(1, num_clinics + 1)]


# ==================================================
# CALCULATE SAVINGS
# ==================================================

def calculate_saving(i, j, distance_matrix):
    return (
        distance_matrix[0][i]
        + distance_matrix[0][j]
        - distance_matrix[i][j]
    )


def calculate_all_savings(distance_matrix, num_clinics):
    savings = []

    for i in range(1, num_clinics + 1):
        for j in range(i + 1, num_clinics + 1):
            saving = calculate_saving(i, j, distance_matrix)
            savings.append((saving, i, j))

    # Process the largest savings first
    savings.sort(reverse=True)

    return savings


# ==================================================
# CHECK CAPACITY AND FIND ROUTES
# ==================================================

def check_capacity(route, demands, capacity):
    total_demand = sum(
        demands[clinic] for clinic in route if clinic != 0
    )
    return total_demand <= capacity


def find_route(routes, clinic):
    for route in routes:
        if clinic in route:
            return route

    return None


# ==================================================
# MERGE ROUTES
# ==================================================

def merge_routes(routes, i, j, demands, capacity):
    route_i = find_route(routes, i)
    route_j = find_route(routes, j)

    # Both clinics must belong to different existing routes
    if route_i is None or route_j is None or route_i is route_j:
        return routes

    # Only route endpoints can be connected
    if i not in (route_i[1], route_i[-2]):
        return routes

    if j not in (route_j[1], route_j[-2]):
        return routes

    original_i = route_i
    original_j = route_j

    # Orient the first route so that i is at its end
    if route_i[1] == i:
        route_i = route_i[::-1]

    # Orient the second route so that j is at its beginning
    if route_j[-2] == j:
        route_j = route_j[::-1]

    # Connect the two routes
    merged_route = route_i[:-1] + route_j[1:]

    # Merge only if vehicle capacity is respected
    if not check_capacity(merged_route, demands, capacity):
        return routes

    routes.remove(original_i)
    routes.remove(original_j)
    routes.append(merged_route)

    return routes


# ==================================================
# CLARKE-WRIGHT ALGORITHM
# ==================================================

def clarke_wright(distance_matrix, demands, capacity):
    num_clinics = len(demands) - 1

    if len(distance_matrix) != num_clinics + 1:
        raise ValueError("Distance matrix size does not match clinic count.")

    if any(len(row) != num_clinics + 1 for row in distance_matrix):
        raise ValueError("Distance matrix must be square.")

    if demands[0] != 0:
        raise ValueError("Depot demand must be zero.")

    if any(demand <= 0 for demand in demands[1:]):
        raise ValueError("Clinic demands must be positive.")

    if any(demand > capacity for demand in demands[1:]):
        raise ValueError("A clinic demand exceeds vehicle capacity.")

    routes = initialize_routes(num_clinics)
    savings = calculate_all_savings(distance_matrix, num_clinics)

    for saving, i, j in savings:
        routes = merge_routes(routes, i, j, demands, capacity)

    return routes


# ==================================================
# MAIN PROGRAM
# ==================================================

if __name__ == "__main__":

    project_root = Path(__file__).resolve().parent.parent
    data_folder = project_root / "data"
    results_folder = project_root / "results"

    # Create results folder if it does not exist
    results_folder.mkdir(parents=True, exist_ok=True)

    # Read distance matrix
    with open(data_folder / "distance_matrix.csv", "r", encoding="utf-8") as file:
        reader = csv.reader(file)
        distance_matrix = [
            [float(value) for value in row]
            for row in reader
        ]

    # Read clinic demands
    demands = [0]

    with open(data_folder / "medidrone_instance.csv", "r", encoding="utf-8") as file:
        reader = csv.DictReader(file)

        for row in reader:
            demands.append(int(row["demand"]))

    # Run Clarke-Wright algorithm
    start_time = time.perf_counter()

    routes = clarke_wright(
        distance_matrix,
        demands,
        CAPACITY
    )

    end_time = time.perf_counter()
    runtime = end_time - start_time

    print(f"Runtime: {runtime:.6f} seconds")

    # Calculate vehicle limit
    total_demand = sum(demands)
    vehicle_limit = math.ceil(total_demand / CAPACITY) + 1

    # Validate generated solution
    visited_clinics = [
        clinic
        for route in routes
        for clinic in route[1:-1]
    ]

    if (
        len(visited_clinics) != len(demands) - 1
        or set(visited_clinics) != set(range(1, len(demands)))
    ):
        raise ValueError(
            "Some clinics are missing or visited more than once."
        )

    # Check that every route starts and ends at the depot
    if any(route[0] != 0 or route[-1] != 0 for route in routes):
        raise ValueError("Every route must start and end at the depot.")

    # Check vehicle capacity
    if any(
        not check_capacity(route, demands, CAPACITY)
        for route in routes
    ):
        raise ValueError("Vehicle capacity exceeded.")

    # Check vehicle limit
    if len(routes) > vehicle_limit:
        raise ValueError("Vehicle limit exceeded.")

    # Calculate total distance
    total_distance = sum(
        distance_matrix[route[i]][route[i + 1]]
        for route in routes
        for i in range(len(route) - 1)
    )

    print("\n========== MEDIDRONE CLARKE-WRIGHT RESULTS ==========")

    print("Number of clinics:", len(demands) - 1)
    print("Total demand:", total_demand)
    print("Vehicle capacity:", CAPACITY)
    print("Calculated vehicle limit (K):", vehicle_limit)
    print("Number of routes:", len(routes))
    print("Total distance:", round(total_distance, 2))

    print("-----------------------------------------------------")

    for i, route in enumerate(routes, start=1):
        route_demand = sum(
            demands[clinic] for clinic in route[1:-1]
        )

        print(
            f"Route {i}: {route} | "
            f"Demand: {route_demand}"
        )

    # Save routes to results folder
    output_path = results_folder / "routes.csv"

    with open(output_path, "w", newline="", encoding="utf-8") as file:
        writer = csv.writer(file)

        writer.writerow([
            "route_id",
            "clinic_sequence",
            "total_demand"
        ])

        for i, route in enumerate(routes, start=1):
            route_demand = sum(
                demands[clinic] for clinic in route[1:-1]
            )

            writer.writerow([
                i,
                "-".join(map(str, route)),
                route_demand
            ])

    print("-----------------------------------------------------")
    print("Clinic visit validation: PASSED")
    print("Depot validation: PASSED")
    print("Capacity validation: PASSED")
    print("Vehicle limit validation: PASSED")
    print("Routes saved to:", output_path)
    print("=====================================================")
