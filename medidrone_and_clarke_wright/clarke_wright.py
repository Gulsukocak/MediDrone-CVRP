from __future__ import annotations

from collections import Counter
from typing import List, Sequence

Route = List[int]
Routes = List[Route]


# ============================================================
# COST AND LOAD
# ============================================================

def route_cost(route: Sequence[int], distance_matrix) -> int:
    """Distance of Depot -> route -> Depot."""

    if not route:
        return 0

    total = distance_matrix[0][route[0]]

    for a, b in zip(route, route[1:]):
        total += distance_matrix[a][b]

    return total + distance_matrix[route[-1]][0]


def total_cost(routes: Routes, distance_matrix) -> int:
    """Total distance of all routes."""
    return sum(route_cost(r, distance_matrix) for r in routes)


def calculate_total_cost(routes: Routes, distance_matrix) -> int:
    """Alias kept for the benchmark script."""
    return total_cost(routes, distance_matrix)


def route_load(route: Sequence[int], demands: Sequence[int]) -> int:
    """Total demand on a route."""
    return sum(demands[c] for c in route)


# ============================================================
# INDEPENDENT FEASIBILITY CHECKER
# ============================================================

def validate_solution(
    routes: Routes,
    demands: Sequence[int],
    capacity: int,
    max_vehicles: int = None
) -> dict:
    """
    Check:
    - Every customer exactly once
    - Capacity per route
    - Number of routes <= K, if given
    """

    n_nodes = len(demands)
    expected = set(range(1, n_nodes))

    visited = [c for r in routes for c in r]
    counts = Counter(visited)

    coverage_ok = (
        set(counts) == expected
        and len(visited) == len(expected)
        and all(v == 1 for v in counts.values())
    )

    capacity_ok = all(
        len(r) > 0
        and all(
            isinstance(c, int) and 1 <= c < n_nodes
            for c in r
        )
        and route_load(r, demands) <= capacity
        for r in routes
    )

    vehicle_ok = (
        max_vehicles is None
        or len(routes) <= max_vehicles
    )

    return {
        "customer_coverage": coverage_ok,
        "capacity_valid": capacity_ok,
        "vehicle_limit_valid": vehicle_ok,
        "feasible": coverage_ok and capacity_ok and vehicle_ok,
        "vehicles_used": len(routes),
        "route_loads": [route_load(r, demands) for r in routes],
    }


# ============================================================
# SAVINGS
# ============================================================

def calculate_savings(distance_matrix):
    """
    Calculate all savings (s, i, j), where i < j.

    Sort by decreasing savings.
    Ties are broken by (i, j) for determinism.

    Complexity:
    O(n^2) pairs and O(n^2 log n) sorting.
    """

    n = len(distance_matrix)
    d0 = distance_matrix[0]
    savings = []

    for i in range(1, n):
        row = distance_matrix[i]

        for j in range(i + 1, n):
            savings.append(
                (d0[i] + d0[j] - row[j], i, j)
            )

    savings.sort(
        key=lambda t: (-t[0], t[1], t[2])
    )

    return savings


# ============================================================
# CLASSICAL CLARKE-WRIGHT (PARALLEL VERSION)
# ============================================================

def clarke_wright(
    distance_matrix,
    demands: Sequence[int],
    capacity: int
) -> Routes:
    """
    Classical parallel Clarke-Wright savings algorithm.

    Returns routes of customer indices (depot excluded).
    The route count is NOT forced to respect fleet size K.
    """

    n_nodes = len(demands)

    if n_nodes < 2:
        raise ValueError("At least one customer is required.")

    if len(distance_matrix) != n_nodes:
        raise ValueError(
            "Distance matrix and demands sizes do not match."
        )

    if capacity <= 0:
        raise ValueError("Vehicle capacity must be positive.")

    if any(q > capacity for q in demands[1:]):
        raise ValueError(
            "A customer demand exceeds vehicle capacity."
        )

    # One route per customer. Route ID = customer - 1.
    routes: List[Route] = [
        [c] for c in range(1, n_nodes)
    ]

    loads = [
        demands[c] for c in range(1, n_nodes)
    ]

    route_of = {
        c: c - 1 for c in range(1, n_nodes)
    }

    # Savings, sorted decreasingly; then greedy merging.
    for _, i, j in calculate_savings(distance_matrix):

        ri, rj = route_of[i], route_of[j]

        if ri == rj:
            continue

        route_i = routes[ri]
        route_j = routes[rj]

        # Both customers must be route endpoints.
        if i != route_i[0] and i != route_i[-1]:
            continue

        if j != route_j[0] and j != route_j[-1]:
            continue

        # Capacity-feasible merge.
        if loads[ri] + loads[rj] > capacity:
            continue

        left = (
            route_i
            if route_i[-1] == i
            else route_i[::-1]
        )

        right = (
            route_j
            if route_j[0] == j
            else route_j[::-1]
        )

        merged = left + right

        routes[ri] = merged
        loads[ri] += loads[rj]

        routes[rj] = []
        loads[rj] = 0

        for c in merged:
            route_of[c] = ri

    return [r for r in routes if r]


# ============================================================
# CLARKE-WRIGHT + FLEET REPAIR
# ============================================================

def _insertion_delta(route, pos, customer, D):

    prev_node = route[pos - 1] if pos > 0 else 0
    next_node = route[pos] if pos < len(route) else 0

    return (
        D[prev_node][customer]
        + D[customer][next_node]
        - D[prev_node][next_node]
    )


def _removal_gain(route, pos, D):

    customer = route[pos]
    prev_node = route[pos - 1] if pos > 0 else 0
    next_node = (
        route[pos + 1]
        if pos + 1 < len(route)
        else 0
    )

    return (
        D[prev_node][customer]
        + D[customer][next_node]
        - D[prev_node][next_node]
    )


def _overload(loads, capacity):
    return sum(
        max(0, load - capacity)
        for load in loads
    )


def _repair_attempt(
    routes,
    D,
    demands,
    capacity,
    max_vehicles,
    max_iterations,
    tabu_tenure
):

    work = [r[:] for r in routes]

    # Step 1: dissolve the lightest surplus routes.
    while len(work) > max_vehicles:

        work.sort(
            key=lambda r: (
                route_load(r, demands),
                min(r)
            )
        )

        victim = work.pop(0)

        for customer in sorted(
            victim,
            key=lambda c: (-D[0][c], c)
        ):

            best = None

            for ri, route in enumerate(work):

                load = route_load(route, demands)

                over = max(
                    0,
                    load + demands[customer] - capacity
                )

                for pos in range(len(route) + 1):

                    key = (
                        over,
                        _insertion_delta(
                            route, pos, customer, D
                        ),
                        ri,
                        pos
                    )

                    if best is None or key < best:
                        best = key

            if best is None:
                return None

            _, _, ri, pos = best

            work[ri].insert(pos, customer)

    loads = [
        route_load(r, demands)
        for r in work
    ]

    over = _overload(loads, capacity)

    if over == 0:
        return work

    # Step 2: tabu search to remove capacity overload.
    tabu = {}
    K = len(work)

    for it in range(max_iterations):

        best_move = None

        # ----------------------------------------------------
        # RELOCATE FROM OVERLOADED ROUTES
        # ----------------------------------------------------

        for a in range(K):

            if loads[a] <= capacity:
                continue

            for pa, c in enumerate(work[a]):

                gain = _removal_gain(work[a], pa, D)
                q = demands[c]

                for b in range(K):

                    if (
                        b == a
                        or tabu.get((c, b), -1) > it
                    ):
                        continue

                    new_over = (
                        over
                        - max(0, loads[a] - capacity)
                        - max(0, loads[b] - capacity)
                        + max(0, loads[a] - q - capacity)
                        + max(0, loads[b] + q - capacity)
                    )

                    ins = min(
                        (
                            _insertion_delta(
                                work[b], pb, c, D
                            ),
                            pb
                        )
                        for pb in range(len(work[b]) + 1)
                    )

                    key = (
                        new_over,
                        ins[0] - gain,
                        0,
                        a,
                        pa,
                        b,
                        ins[1]
                    )

                    if best_move is None or key < best_move:
                        best_move = key

        # ----------------------------------------------------
        # SWAPS INVOLVING AN OVERLOADED ROUTE
        # ----------------------------------------------------

        for a in range(K):

            for b in range(a + 1, K):

                if (
                    loads[a] <= capacity
                    and loads[b] <= capacity
                ):
                    continue

                ra = work[a]
                rb = work[b]

                for pa, ca in enumerate(ra):

                    for pb, cb in enumerate(rb):

                        if (
                            tabu.get((ca, b), -1) > it
                            or tabu.get((cb, a), -1) > it
                        ):
                            continue

                        na = (
                            loads[a]
                            - demands[ca]
                            + demands[cb]
                        )

                        nb = (
                            loads[b]
                            - demands[cb]
                            + demands[ca]
                        )

                        new_over = (
                            over
                            - max(0, loads[a] - capacity)
                            - max(0, loads[b] - capacity)
                            + max(0, na - capacity)
                            + max(0, nb - capacity)
                        )

                        a1 = ra[pa - 1] if pa > 0 else 0
                        a2 = (
                            ra[pa + 1]
                            if pa + 1 < len(ra)
                            else 0
                        )

                        b1 = rb[pb - 1] if pb > 0 else 0
                        b2 = (
                            rb[pb + 1]
                            if pb + 1 < len(rb)
                            else 0
                        )

                        delta = (
                            D[a1][cb]
                            + D[cb][a2]
                            - D[a1][ca]
                            - D[ca][a2]
                            + D[b1][ca]
                            + D[ca][b2]
                            - D[b1][cb]
                            - D[cb][b2]
                        )

                        key = (
                            new_over,
                            delta,
                            1,
                            a,
                            pa,
                            b,
                            pb
                        )

                        if best_move is None or key < best_move:
                            best_move = key

        if best_move is None:
            return None

        _, _, kind, a, pa, b, pb = best_move

        if kind == 0:

            c = work[a].pop(pa)
            work[b].insert(pb, c)

            tabu[(c, a)] = it + tabu_tenure

        else:

            ca = work[a][pa]
            cb = work[b][pb]

            work[a][pa], work[b][pb] = cb, ca

            tabu[(ca, a)] = it + tabu_tenure
            tabu[(cb, b)] = it + tabu_tenure

        loads = [
            route_load(r, demands)
            for r in work
        ]

        over = _overload(loads, capacity)

        if over == 0:
            return work

    return None


def clarke_wright_fleet_repair(
    distance_matrix,
    demands: Sequence[int],
    capacity: int,
    max_vehicles: int
) -> Routes:
    """
    Clarke-Wright followed by deterministic fleet repair.

    If classical Clarke-Wright already uses <= K routes,
    its result is returned unchanged.

    Raises RuntimeError if no K-route solution is found.
    """

    if (
        not isinstance(max_vehicles, int)
        or max_vehicles < 1
    ):
        raise ValueError(
            "max_vehicles must be a positive integer."
        )

    if sum(demands[1:]) > max_vehicles * capacity:
        raise ValueError(
            "Total demand exceeds total fleet capacity."
        )

    routes = clarke_wright(
        distance_matrix,
        demands,
        capacity
    )

    if len(routes) <= max_vehicles:
        return routes

    # Deterministic retries with different tabu tenures.
    for tenure in (12, 7, 20, 30, 5):

        repaired = _repair_attempt(
            routes,
            distance_matrix,
            demands,
            capacity,
            max_vehicles,
            5000,
            tenure
        )

        if repaired is not None:
            repaired.sort(key=lambda r: min(r))
            return repaired

    raise RuntimeError(
        "Fleet repair could not find a feasible solution with "
        f"{max_vehicles} routes."
    )


# ============================================================
# CLARKE-WRIGHT + FLEET REPAIR + LOCAL SEARCH
# ============================================================

def local_search(
    routes: Routes,
    distance_matrix,
    demands: Sequence[int],
    capacity: int,
    max_vehicles: int = None,
    max_iterations: int = 100
) -> Routes:
    """
    Deterministic best-improvement local search.

    Moves:
    1. Inter-route Relocate
    2. Inter-route Swap
    3. Intra-route 2-opt

    Every accepted solution preserves customer coverage,
    capacity and (when supplied) the fleet-size limit.

    This is an additional local-search baseline.
    It is NOT the O(1)-delta Tabu Search required in Task 5.
    """

    if max_iterations < 0:
        raise ValueError(
            "max_iterations cannot be negative."
        )

    if max_vehicles is not None:

        if (
            not isinstance(max_vehicles, int)
            or max_vehicles < 1
        ):
            raise ValueError(
                "max_vehicles must be a positive integer."
            )

    current = [
        route[:]
        for route in routes
    ]

    initial_check = validate_solution(
        current,
        demands,
        capacity,
        max_vehicles
    )

    if not initial_check["feasible"]:
        raise ValueError(
            "Local search requires a feasible starting solution. "
            f"Validation result: {initial_check}"
        )

    current_cost = total_cost(
        current,
        distance_matrix
    )

    for _ in range(max_iterations):

        best_routes = None
        best_cost = current_cost

        # ----------------------------------------------------
        # MOVE 1: INTER-ROUTE RELOCATE
        # ----------------------------------------------------

        for a in range(len(current)):

            for pos_a, customer in enumerate(current[a]):

                demand_customer = demands[customer]

                for b in range(len(current)):

                    if a == b:
                        continue

                    load_b = route_load(
                        current[b],
                        demands
                    )

                    if load_b + demand_customer > capacity:
                        continue

                    for pos_b in range(len(current[b]) + 1):

                        candidate = [
                            route[:]
                            for route in current
                        ]

                        moved_customer = candidate[a].pop(pos_a)

                        # Insert into the original target route index.
                        # The source route is removed only afterwards.
                        candidate[b].insert(
                            pos_b,
                            moved_customer
                        )

                        # Remove the empty source route exactly once.
                        if not candidate[a]:
                            candidate.pop(a)

                        candidate_cost = total_cost(
                            candidate,
                            distance_matrix
                        )

                        if candidate_cost < best_cost - 1e-9:

                            check = validate_solution(
                                candidate,
                                demands,
                                capacity,
                                max_vehicles
                            )

                            if check["feasible"]:
                                best_cost = candidate_cost
                                best_routes = candidate

        # ----------------------------------------------------
        # MOVE 2: INTER-ROUTE SWAP
        # ----------------------------------------------------

        for a in range(len(current)):

            for b in range(a + 1, len(current)):

                route_a = current[a]
                route_b = current[b]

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

                        candidate_cost = total_cost(
                            candidate,
                            distance_matrix
                        )

                        if candidate_cost < best_cost - 1e-9:

                            check = validate_solution(
                                candidate,
                                demands,
                                capacity,
                                max_vehicles
                            )

                            if check["feasible"]:
                                best_cost = candidate_cost
                                best_routes = candidate

        # ----------------------------------------------------
        # MOVE 3: INTRA-ROUTE 2-OPT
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

                    candidate_cost = total_cost(
                        candidate,
                        distance_matrix
                    )

                    if candidate_cost < best_cost - 1e-9:

                        check = validate_solution(
                            candidate,
                            demands,
                            capacity,
                            max_vehicles
                        )

                        if check["feasible"]:
                            best_cost = candidate_cost
                            best_routes = candidate

        # No improving move exists: local optimum reached.
        if best_routes is None:
            break

        current = best_routes
        current_cost = best_cost

    final_check = validate_solution(
        current,
        demands,
        capacity,
        max_vehicles
    )

    if not final_check["feasible"]:
        raise RuntimeError(
            "Local search produced an invalid solution: "
            f"{final_check}"
        )

    return current


def clarke_wright_fleet_repair_local_search(
    distance_matrix,
    demands: Sequence[int],
    capacity: int,
    max_vehicles: int,
    max_iterations: int = 100
) -> Routes:
    """
    Full improvement pipeline:

        Classical Clarke-Wright
                  |
                  v
             Fleet Repair
                  |
                  v
       Local Search (Relocate + Swap + 2-opt)
    """

    repaired_routes = clarke_wright_fleet_repair(
        distance_matrix,
        demands,
        capacity,
        max_vehicles
    )

    improved_routes = local_search(
        repaired_routes,
        distance_matrix,
        demands,
        capacity,
        max_vehicles=max_vehicles,
        max_iterations=max_iterations
    )

    return improved_routes


# ============================================================
# MODULE INFO
# ============================================================

if __name__ == "__main__":

    print("MediDrone classical Clarke-Wright module")
    print("Functions:")
    print("  - clarke_wright")
    print("  - clarke_wright_fleet_repair")
    print("  - local_search")
    print("  - clarke_wright_fleet_repair_local_search")
    print("  - calculate_savings")
    print("  - route_cost")
    print("  - total_cost")
    print("  - route_load")
    print("  - validate_solution")
