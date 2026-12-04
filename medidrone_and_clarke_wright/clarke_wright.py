import math
import random


def route_cost(route, distance_matrix):
    """Calculate the total distance of a route, including depot returns."""
    if not route:
        return 0

    total = distance_matrix[0][route[0]]

    for i in range(len(route) - 1):
        total += distance_matrix[route[i]][route[i + 1]]

    total += distance_matrix[route[-1]][0]
    return total


def total_cost(routes, distance_matrix):
    return sum(
        route_cost(route, distance_matrix)
        for route in routes
    )


def route_load(route, demands):
    return sum(demands[node] for node in route)


def calculate_savings(distance_matrix):
    """Calculate Clarke-Wright savings for every customer pair."""
    n = len(distance_matrix)
    savings = []

    for i in range(1, n):
        for j in range(i + 1, n):
            saving = (
                distance_matrix[0][i]
                + distance_matrix[0][j]
                - distance_matrix[i][j]
            )

            savings.append((saving, i, j))

    return savings


def create_initial_routes(
    distance_matrix,
    demands,
    capacity,
    max_vehicles,
    rng
):
    """Build routes using the Clarke-Wright savings method."""
    n = len(distance_matrix)

    routes = [
        [customer]
        for customer in range(1, n)
    ]

    route_of = {
        customer: customer - 1
        for customer in range(1, n)
    }

    savings = calculate_savings(distance_matrix)

    # Randomize only equal-saving choices between restarts.
    rng.shuffle(savings)
    savings.sort(
        key=lambda item: item[0],
        reverse=True
    )

    for saving, i, j in savings:

        route_i_index = route_of.get(i)
        route_j_index = route_of.get(j)

        if route_i_index is None or route_j_index is None:
            continue

        if route_i_index == route_j_index:
            continue

        route_i = routes[route_i_index]
        route_j = routes[route_j_index]

        # Customers must be at route endpoints.
        if i not in (route_i[0], route_i[-1]):
            continue

        if j not in (route_j[0], route_j[-1]):
            continue

        if (
            route_load(route_i, demands)
            + route_load(route_j, demands)
            > capacity
        ):
            continue

        # Orient the routes so i and j become adjacent.
        if route_i[-1] != i:
            route_i.reverse()

        if route_j[0] != j:
            route_j.reverse()

        merged_route = route_i + route_j

        routes[route_i_index] = merged_route
        routes[route_j_index] = []

        for customer in merged_route:
            route_of[customer] = route_i_index

    routes = [
        route for route in routes
        if route
    ]

    return routes


def improve_two_opt(route, distance_matrix):
    """Improve the order of customers inside one route."""
    improved = True

    while improved:
        improved = False
        best_delta = 0
        best_move = None

        current_cost = route_cost(
            route,
            distance_matrix
        )

        for i in range(len(route) - 1):
            for j in range(i + 1, len(route)):

                candidate = (
                    route[:i]
                    + route[i:j + 1][::-1]
                    + route[j + 1:]
                )

                candidate_cost = route_cost(
                    candidate,
                    distance_matrix
                )

                delta = candidate_cost - current_cost

                if delta < best_delta:
                    best_delta = delta
                    best_move = candidate

        if best_move is not None:
            route = best_move
            improved = True

    return route


def improve_relocate(
    routes,
    distance_matrix,
    demands,
    capacity
):
    """Move one customer to another route when this reduces total distance."""
    best_delta = 0
    best_routes = None

    current_cost = total_cost(
        routes,
        distance_matrix
    )

    for source_index in range(len(routes)):
        source_route = routes[source_index]

        for customer_position, customer in enumerate(source_route):

            for target_index in range(len(routes)):

                if source_index == target_index:
                    continue

                target_route = routes[target_index]

                if (
                    route_load(target_route, demands)
                    + demands[customer]
                    > capacity
                ):
                    continue

                new_source = (
                    source_route[:customer_position]
                    + source_route[customer_position + 1:]
                )

                # Try every insertion position in the target route.
                for insert_position in range(len(target_route) + 1):

                    new_target = (
                        target_route[:insert_position]
                        + [customer]
                        + target_route[insert_position:]
                    )

                    candidate = [
                        route[:]
                        for route in routes
                    ]

                    if new_source:
                        candidate[source_index] = new_source
                    else:
                        candidate[source_index] = []

                    candidate[target_index] = new_target

                    candidate = [
                        route for route in candidate
                        if route
                    ]

                    candidate_cost = total_cost(
                        candidate,
                        distance_matrix
                    )

                    delta = candidate_cost - current_cost

                    if delta < best_delta:
                        best_delta = delta
                        best_routes = candidate

    if best_routes is not None:
        return best_routes, True

    return routes, False


def improve_swap(
    routes,
    distance_matrix,
    demands,
    capacity
):
    """Swap customers between two routes when this reduces total distance."""
    best_delta = 0
    best_routes = None

    current_cost = total_cost(
        routes,
        distance_matrix
    )

    for route_a_index in range(len(routes)):

        for route_b_index in range(
            route_a_index + 1,
            len(routes)
        ):

            route_a = routes[route_a_index]
            route_b = routes[route_b_index]

            load_a = route_load(route_a, demands)
            load_b = route_load(route_b, demands)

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

                    if new_load_a > capacity or new_load_b > capacity:
                        continue

                    new_a = route_a[:]
                    new_b = route_b[:]

                    new_a[pos_a] = customer_b
                    new_b[pos_b] = customer_a

                    candidate = [
                        route[:]
                        for route in routes
                    ]

                    candidate[route_a_index] = new_a
                    candidate[route_b_index] = new_b

                    candidate_cost = total_cost(
                        candidate,
                        distance_matrix
                    )

                    delta = candidate_cost - current_cost

                    if delta < best_delta:
                        best_delta = delta
                        best_routes = candidate

    if best_routes is not None:
        return best_routes, True

    return routes, False


def improve_or_opt(
    routes,
    distance_matrix,
    demands,
    capacity,
    max_segment_size=3
):
    """
    Relocate a consecutive segment of 2 or 3 customers.

    The segment keeps its internal order.
    Moves may be within the same route or between different routes.
    Only feasible, strictly improving moves are accepted.
    """
    routes = [
        route[:]
        for route in routes
    ]

    current_cost = total_cost(
        routes,
        distance_matrix
    )

    best_delta = 0.0
    best_routes = None

    for source_index, source_route in enumerate(routes):

        max_size = min(
            max_segment_size,
            len(source_route)
        )

        for segment_size in range(2, max_size + 1):

            for start in range(
                len(source_route) - segment_size + 1
            ):

                segment = source_route[
                    start:start + segment_size
                ]

                segment_demand = route_load(
                    segment,
                    demands
                )

                reduced_source = (
                    source_route[:start]
                    + source_route[start + segment_size:]
                )

                # Try inserting the segment into every route.
                for target_index, target_route in enumerate(routes):

                    if target_index != source_index:

                        if (
                            route_load(target_route, demands)
                            + segment_demand
                            > capacity
                        ):
                            continue

                    base_routes = [
                        route[:]
                        for route in routes
                    ]

                    if target_index == source_index:

                        base_routes[source_index] = reduced_source
                        insertion_base = reduced_source

                    else:
                        insertion_base = target_route

                    for insert_position in range(
                        len(insertion_base) + 1
                    ):

                        candidate_route = (
                            insertion_base[:insert_position]
                            + segment
                            + insertion_base[insert_position:]
                        )

                        # Skip placements that recreate the original route.
                        if (
                            target_index == source_index
                            and candidate_route == source_route
                        ):
                            continue

                        candidate = [
                            route[:]
                            for route in base_routes
                        ]

                        if target_index == source_index:

                            candidate[source_index] = candidate_route

                        else:

                            candidate[source_index] = reduced_source
                            candidate[target_index] = candidate_route

                        candidate = [
                            route for route in candidate
                            if route
                        ]

                        # Keep the fleet size unchanged or reduce it.
                        if len(candidate) > len(routes):
                            continue

                        candidate_cost = total_cost(
                            candidate,
                            distance_matrix
                        )

                        delta = candidate_cost - current_cost

                        if delta < best_delta - 1e-9:
                            best_delta = delta
                            best_routes = candidate

    if best_routes is not None:
        return best_routes, True

    return routes, False


def improve_two_opt_star(
    routes,
    distance_matrix,
    demands,
    capacity
):
    """
    Exchange the tail segments of two different routes.
    Accept only capacity-feasible and improving moves.
    """
    current_cost = total_cost(
        routes,
        distance_matrix
    )

    best_delta = 0.0
    best_routes = None

    for route_a_index in range(len(routes)):
        for route_b_index in range(route_a_index + 1, len(routes)):

            route_a = routes[route_a_index]
            route_b = routes[route_b_index]

            # Cut after each customer and exchange the remaining tails.
            for i in range(len(route_a)):
                for j in range(len(route_b)):

                    new_a = route_a[:i + 1] + route_b[j + 1:]
                    new_b = route_b[:j + 1] + route_a[i + 1:]

                    if route_load(new_a, demands) > capacity:
                        continue

                    if route_load(new_b, demands) > capacity:
                        continue

                    candidate = [
                        route[:] for route in routes
                    ]

                    candidate[route_a_index] = new_a
                    candidate[route_b_index] = new_b

                    candidate_cost = total_cost(
                        candidate,
                        distance_matrix
                    )

                    delta = candidate_cost - current_cost

                    if delta < best_delta - 1e-9:
                        best_delta = delta
                        best_routes = candidate

    if best_routes is not None:
        return best_routes, True

    return routes, False


def local_search(
    routes,
    distance_matrix,
    demands,
    capacity,
    max_vehicles
):
    """Apply 2-opt, relocate, swap, Or-opt and 2-opt*."""
    routes = [
        route[:]
        for route in routes
    ]

    # First improve each route internally.
    routes = [
        improve_two_opt(route, distance_matrix)
        for route in routes
    ]

    routes = [
        route for route in routes
        if route
    ]

    improved = True

    while improved:
        improved = False

        # Try relocate first.
        routes, changed = improve_relocate(
            routes,
            distance_matrix,
            demands,
            capacity
        )

        if changed:
            improved = True
            continue

        # Then try swap.
        routes, changed = improve_swap(
            routes,
            distance_matrix,
            demands,
            capacity
        )

        if changed:
            improved = True
            continue

        # Try moving consecutive groups of 2 or 3 customers.
        routes, changed = improve_or_opt(
            routes,
            distance_matrix,
            demands,
            capacity
        )

        if changed:
            improved = True
            continue

        # Try 2-opt* between different routes.
        routes, changed = improve_two_opt_star(
            routes,
            distance_matrix,
            demands,
            capacity
        )

        if changed:
            improved = True
            continue

        # Recheck 2-opt after inter-route changes.
        new_routes = [
            improve_two_opt(route, distance_matrix)
            for route in routes
        ]

        if (
            total_cost(new_routes, distance_matrix)
            < total_cost(routes, distance_matrix)
        ):
            routes = new_routes
            improved = True

    return routes


def is_feasible(
    routes,
    demands,
    capacity,
    max_vehicles
):
    """Check capacity, fleet size and customer coverage."""
    if len(routes) > max_vehicles:
        return False

    expected_customers = set(
        range(1, len(demands))
    )

    visited_customers = []

    for route in routes:

        if not route:
            return False

        if route_load(route, demands) > capacity:
            return False

        visited_customers.extend(route)

    return (
        len(visited_customers) == len(expected_customers)
        and set(visited_customers) == expected_customers
    )


def clarke_wright(
    distance_matrix,
    demands,
    capacity,
    max_vehicles=None,
    restarts=30,
    seed=42
):
    """
    Clarke-Wright Savings Algorithm + Local Search.

    Depot index: 0
    Return format: customer indices only.
    """

    n = len(distance_matrix)

    # 1. Basic input validation
    if n != len(demands):
        raise ValueError(
            "Distance matrix and demands must have the same size."
        )

    if n < 2:
        raise ValueError(
            "At least one customer is required."
        )

    if capacity <= 0:
        raise ValueError(
            "Vehicle capacity must be positive."
        )

    if demands[0] != 0:
        raise ValueError(
            "Depot demand must be 0."
        )

    if any(demand < 0 for demand in demands):
        raise ValueError(
            "Demands cannot be negative."
        )

    if any(
        demand > capacity
        for demand in demands[1:]
    ):
        raise ValueError(
            "At least one customer demand exceeds vehicle capacity."
        )

    # 2. Validate distance matrix
    for i in range(n):

        if len(distance_matrix[i]) != n:
            raise ValueError(
                "Distance matrix must be square."
            )

        for j in range(n):

            distance = distance_matrix[i][j]

            if not math.isfinite(distance) or distance < 0:
                raise ValueError(
                    "Distances must be finite and non-negative."
                )

            if not math.isclose(
                distance,
                distance_matrix[j][i],
                rel_tol=1e-9,
                abs_tol=1e-9
            ):
                raise ValueError(
                    "Distance matrix must be symmetric."
                )

    # 3. Set default vehicle limit
    if max_vehicles is None:

        total_demand = sum(demands[1:])

        max_vehicles = (
            math.ceil(total_demand / capacity) + 1
        )

    if (
        not isinstance(max_vehicles, int)
        or max_vehicles < 1
    ):
        raise ValueError(
            "Maximum vehicle count must be a positive integer."
        )

    if (
        not isinstance(restarts, int)
        or restarts < 1
    ):
        raise ValueError(
            "Restarts must be a positive integer."
        )

    # 4. Run multiple randomized attempts
    rng = random.Random(seed)

    best_feasible_routes = None
    best_feasible_cost = float("inf")

    for _ in range(restarts):

        routes = create_initial_routes(
            distance_matrix,
            demands,
            capacity,
            max_vehicles,
            rng
        )

        routes = local_search(
            routes,
            distance_matrix,
            demands,
            capacity,
            max_vehicles
        )

        # 5. Accept only feasible solutions
        if is_feasible(
            routes,
            demands,
            capacity,
            max_vehicles
        ):

            cost = total_cost(
                routes,
                distance_matrix
            )

            if cost < best_feasible_cost:

                best_feasible_cost = cost

                best_feasible_routes = [
                    route[:]
                    for route in routes
                ]

    # 6. Never return an infeasible solution silently
    if best_feasible_routes is None:
        raise RuntimeError(
            "No feasible solution found. "
            "Try increasing restarts or checking the vehicle limit."
        )

    return best_feasible_routes
