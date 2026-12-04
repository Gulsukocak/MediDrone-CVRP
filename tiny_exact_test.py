"""
Exact CVRP Solver for Tiny Benchmark Instances

1. Held-Karp Dynamic Programming:
   Calculates the minimum cost of every capacity-feasible route.

2. Set-Partitioning Dynamic Programming:
   Finds the exact CVRP optimum using at most K vehicles.

Expected JSON fields:
name, n, K, capacity, demand, dist

Run from the project root:
    python src/tiny_exact_test.py
"""

import csv
import json
from pathlib import Path


def solve_exact(instance):
    n = instance["n"]
    max_vehicles = instance["K"]
    capacity = instance["capacity"]
    demand = instance["demand"]
    distance = instance["dist"]

    number_of_masks = 1 << n
    infinity = float("inf")

    # held_karp[mask][j] stores the minimum cost of a path
    # starting at depot 0, visiting all customers in mask,
    # and ending at customer j.
    held_karp = [
        [infinity] * (n + 1)
        for _ in range(number_of_masks)
    ]

    # Initialize paths containing only one customer.
    for customer in range(1, n + 1):
        mask = 1 << (customer - 1)
        held_karp[mask][customer] = distance[0][customer]

    # Minimum closed route cost for each subset.
    route_cost = [infinity] * number_of_masks
    route_end = [None] * number_of_masks
    route_cost[0] = 0

    for mask in range(1, number_of_masks):

        subset_demand = sum(
            demand[customer]
            for customer in range(1, n + 1)
            if mask & (1 << (customer - 1))
        )

        # Skip subsets exceeding vehicle capacity.
        if subset_demand > capacity:
            continue

        for last in range(1, n + 1):

            last_bit = 1 << (last - 1)

            if not (mask & last_bit):
                continue

            previous_mask = mask ^ last_bit

            if previous_mask:

                best_path_cost = infinity

                for previous in range(1, n + 1):

                    if previous_mask & (1 << (previous - 1)):

                        candidate = (
                            held_karp[previous_mask][previous]
                            + distance[previous][last]
                        )

                        best_path_cost = min(
                            best_path_cost,
                            candidate
                        )

                held_karp[mask][last] = best_path_cost

            # Return from the last customer to the depot.
            closed_route_cost = (
                held_karp[mask][last]
                + distance[last][0]
            )

            if closed_route_cost < route_cost[mask]:

                route_cost[mask] = closed_route_cost
                route_end[mask] = last

    def reconstruct_route(mask):
        """Reconstruct the minimum-cost route for a subset."""

        last = route_end[mask]
        reverse_route = [last]
        current_mask = mask

        while current_mask != (1 << (last - 1)):

            previous_mask = current_mask ^ (1 << (last - 1))

            best_previous = None
            best_cost = infinity

            for previous in range(1, n + 1):

                if previous_mask & (1 << (previous - 1)):

                    candidate = (
                        held_karp[previous_mask][previous]
                        + distance[previous][last]
                    )

                    if candidate < best_cost:
                        best_cost = candidate
                        best_previous = previous

            last = best_previous
            current_mask = previous_mask
            reverse_route.append(last)

        return [0] + list(reversed(reverse_route)) + [0]

    # partition_dp[mask][r] stores the minimum cost of serving
    # exactly the customers in mask using exactly r routes.
    partition_dp = [
        [infinity] * (max_vehicles + 1)
        for _ in range(number_of_masks)
    ]

    choice = [
        [None] * (max_vehicles + 1)
        for _ in range(number_of_masks)
    ]

    partition_dp[0][0] = 0

    for mask in range(1, number_of_masks):

        first_bit = mask & -mask
        subset = mask

        # The selected subset must contain the first customer.
        # This avoids counting identical partitions in different orders.
        while subset:

            if (
                subset & first_bit
                and route_cost[subset] < infinity
            ):

                remaining = mask ^ subset

                for route_count in range(1, max_vehicles + 1):

                    candidate = (
                        partition_dp[remaining][route_count - 1]
                        + route_cost[subset]
                    )

                    if candidate < partition_dp[mask][route_count]:

                        partition_dp[mask][route_count] = candidate
                        choice[mask][route_count] = subset

            subset = (subset - 1) & mask

    # Find the best solution using at most K vehicles.
    full_mask = number_of_masks - 1

    optimum_cost, optimum_vehicles = min(
        (
            partition_dp[full_mask][r],
            r
        )
        for r in range(1, max_vehicles + 1)
    )

    if optimum_cost == infinity:
        raise ValueError(
            "No feasible solution exists for this instance."
        )

    # Reconstruct the exact set of routes.
    routes = []
    remaining_mask = full_mask
    remaining_routes = optimum_vehicles

    while remaining_mask:

        selected_subset = choice[
            remaining_mask
        ][remaining_routes]

        if selected_subset is None:
            raise RuntimeError(
                "Could not reconstruct the exact solution."
            )

        routes.append(reconstruct_route(selected_subset))

        remaining_mask ^= selected_subset
        remaining_routes -= 1

    return optimum_cost, optimum_vehicles, routes


def main():

    project_root = Path(__file__).resolve().parent.parent
    tiny_folder = project_root / "data" / "tiny"

    filenames = [
        "tiny-n7-s107.json",
        "tiny-n8-s108.json",
        "tiny-n9-s109.json"
    ]

    print("=" * 64)
    print("TINY CVRP - EXACT OPTIMUM RESULTS")
    print("=" * 64)

    # Create results folder if it does not exist.
    results_folder = project_root / "results"
    results_folder.mkdir(parents=True, exist_ok=True)

    csv_path = results_folder / "tiny_exact_results.csv"

    csv_rows = []

    for filename in filenames:

        file_path = tiny_folder / filename

        with file_path.open("r", encoding="utf-8") as file:
            instance = json.load(file)

        optimum, vehicles, routes = solve_exact(instance)

        print(f"\nInstance: {instance['name']}")
        print(f"Customers: {instance['n']}")
        print(f"Capacity: {instance['capacity']}")
        print(f"Maximum vehicles: {instance['K']}")
        print(f"Exact optimum cost: {optimum}")
        print(f"Vehicles used: {vehicles}")

        route_texts = []

        for route_number, route in enumerate(routes, start=1):

            route_text = " -> ".join(map(str, route))
            route_texts.append(route_text)

            print(f"  Route {route_number}: {route_text}")

        # Store this instance's results for the CSV file.
        csv_rows.append({
            "instance": instance["name"],
            "customers": instance["n"],
            "capacity": instance["capacity"],
            "maximum_vehicles": instance["K"],
            "exact_optimum_cost": optimum,
            "vehicles_used": vehicles,
            "routes": " | ".join(route_texts)
        })

    # Write all exact results to CSV.
    fieldnames = [
        "instance",
        "customers",
        "capacity",
        "maximum_vehicles",
        "exact_optimum_cost",
        "vehicles_used",
        "routes"
    ]

    with csv_path.open(
        "w",
        newline="",
        encoding="utf-8-sig"
    ) as file:

        writer = csv.DictWriter(
            file,
            fieldnames=fieldnames
        )

        writer.writeheader()
        writer.writerows(csv_rows)

    print("\nAll exact solutions calculated successfully.")
    print(f"Results saved to: {csv_path}")


if __name__ == "__main__":
    main()