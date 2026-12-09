from __future__ import annotations

import math
import random
from dataclasses import dataclass
from typing import Callable, List, Optional, Sequence, Tuple

Route = List[int]
GiantTour = List[int]
Matrix = Sequence[Sequence[float]]


@dataclass
class GAResult:
    best_tour: GiantTour
    best_routes: List[Route]
    best_cost: float
    history: List[Tuple[float, float]]  # (elapsed_seconds, best_cost)


def route_distance(route: Route, dist: Matrix) -> float:
    return sum(dist[route[idx]][route[idx + 1]] for idx in range(len(route) - 1))


def total_solution_distance(routes: Sequence[Route], dist: Matrix) -> float:
    return sum(route_distance(route, dist) for route in routes)


def split_dp(
    tour: GiantTour,
    demands: Sequence[int],
    capacity: int,
    dist: Matrix,
    max_vehicles: Optional[int] = None,
    infeasible_vehicle_penalty: float = 1e6,
) -> Tuple[List[Route], float]:
    """
    Optimal Split procedure via shortest path on a DAG (O(n^2) worst-case,
    O(n * L) when each route holds at most L customers).
    """
    n = len(tour)
    if n == 0:
        return [], 0.0

    # Prefix sums of demands along the giant tour for O(1) capacity checks
    prefix_demand = [0] * (n + 1)
    for idx, cust in enumerate(tour, start=1):
        prefix_demand[idx] = prefix_demand[idx - 1] + demands[cust]

    # Prefix sums of consecutive arc distances along the giant tour
    prefix_arc = [0.0] * (n + 1)
    for idx in range(1, n):
        prefix_arc[idx + 1] = prefix_arc[idx] + dist[tour[idx - 1]][tour[idx]]

    inf = float("inf")
    dp = [inf] * (n + 1)
    parent = [-1] * (n + 1)
    dp[0] = 0.0

    for j in range(1, n + 1):
        # Scan backwards from i = j down to 1 while capacity is not exceeded
        for i in range(j, 0, -1):
            load = prefix_demand[j] - prefix_demand[i - 1]
            if load > capacity:
                break

            first_cust = tour[i - 1]
            last_cust = tour[j - 1]
            arc_between = prefix_arc[j] - prefix_arc[i]
            seg_cost = dist[0][first_cust] + arc_between + dist[last_cust][0]

            candidate = dp[i - 1] + seg_cost
            if candidate < dp[j]:
                dp[j] = candidate
                parent[j] = i - 1

    if math.isinf(dp[n]):
        raise ValueError("Split DP failed to find a capacity-feasible split.")

    # Reconstruct routes from parent pointers
    routes: List[Route] = []
    curr = n
    while curr > 0:
        prev = parent[curr]
        routes.append([0] + tour[prev:curr] + [0])
        curr = prev
    routes.reverse()

    cost = total_solution_distance(routes, dist)
    if max_vehicles is not None and len(routes) > max_vehicles:
        cost += infeasible_vehicle_penalty * (len(routes) - max_vehicles)

    return routes, cost


def tournament_selection(
    pop: Sequence[GiantTour],
    fitnesses: Sequence[float],
    rng: random.Random,
    k: int = 2,
) -> GiantTour:
    indices = rng.sample(range(len(pop)), min(k, len(pop)))
    best_idx = min(indices, key=lambda idx: fitnesses[idx])
    return pop[best_idx][:]


def order_crossover_ox(
    p1: GiantTour,
    p2: GiantTour,
    rng: random.Random,
) -> Tuple[GiantTour, GiantTour]:
    size = len(p1)
    if size < 2:
        return p1[:], p2[:]

    a, b = sorted(rng.sample(range(size), 2))

    def make_child(primary: GiantTour, secondary: GiantTour) -> GiantTour:
        child: List[Optional[int]] = [None] * size
        child[a : b + 1] = primary[a : b + 1]
        used = set(primary[a : b + 1])

        pos = (b + 1) % size
        for gene in secondary:
            if gene not in used:
                while child[pos] is not None:
                    pos = (pos + 1) % size
                child[pos] = gene
                used.add(gene)

        return [g for g in child if g is not None]

    return make_child(p1, p2), make_child(p2, p1)


def mutate_tour(
    tour: GiantTour,
    mutation_rate: float,
    rng: random.Random,
) -> GiantTour:
    mutated = tour[:]
    if len(mutated) < 2 or rng.random() > mutation_rate:
        return mutated

    if rng.random() < 0.5:
        # Swap two positions
        i, j = rng.sample(range(len(mutated)), 2)
        mutated[i], mutated[j] = mutated[j], mutated[i]
    else:
        # Inversion (2-opt style segment reversal on giant tour)
        i, j = sorted(rng.sample(range(len(mutated)), 2))
        mutated[i : j + 1] = reversed(mutated[i : j + 1])

    return mutated


def run_genetic_algorithm(
    num_customers: int,
    demands: Sequence[int],
    capacity: int,
    dist: Matrix,
    max_vehicles: Optional[int] = None,
    pop_size: int = 80,
    crossover_rate: float = 0.85,
    mutation_rate: float = 0.20,
    elite_size: int = 4,
    generations: int = 500,
    time_budget_s: Optional[float] = None,
    seed: int = 42,
    initial_tour: Optional[GiantTour] = None,
    clock_fn: Optional[Callable[[], float]] = None,
) -> GAResult:
    import time

    clock = clock_fn if clock_fn is not None else time.perf_counter
    start_time = clock()
    rng = random.Random(seed)

    base_customers = list(range(1, num_customers + 1))

    population: List[GiantTour] = []
    seen = set()

    def try_add_individual(tour: GiantTour) -> bool:
        key = tuple(tour)
        if key in seen:
            return False
        seen.add(key)
        population.append(tour[:])
        return True

    if initial_tour is not None and len(initial_tour) == num_customers:
        try_add_individual(initial_tour)

    while len(population) < pop_size:
        cand = base_customers[:]
        rng.shuffle(cand)
        try_add_individual(cand)

    evaluated = [
        split_dp(ind, demands, capacity, dist, max_vehicles=max_vehicles)
        for ind in population
    ]
    fitnesses = [cost for _, cost in evaluated]

    best_idx = min(range(pop_size), key=lambda idx: fitnesses[idx])
    best_tour = population[best_idx][:]
    best_routes = [r[:] for r in evaluated[best_idx][0]]
    best_cost = fitnesses[best_idx]
    history: List[Tuple[float, float]] = [(0.0, best_cost)]

    for _ in range(generations):
        elapsed = clock() - start_time
        if time_budget_s is not None and elapsed >= time_budget_s:
            break

        # Elitism: preserve top `elite_size` unique individuals
        ranked_indices = sorted(range(len(population)), key=lambda idx: fitnesses[idx])
        next_pop: List[GiantTour] = []
        next_seen = set()

        for idx in ranked_indices[:elite_size]:
            key = tuple(population[idx])
            if key not in next_seen:
                next_seen.add(key)
                next_pop.append(population[idx][:])

        while len(next_pop) < pop_size:
            if time_budget_s is not None and (clock() - start_time) >= time_budget_s:
                break

            parent1 = tournament_selection(population, fitnesses, rng, k=2)
            parent2 = tournament_selection(population, fitnesses, rng, k=2)

            if rng.random() < crossover_rate:
                child1, child2 = order_crossover_ox(parent1, parent2, rng)
            else:
                child1, child2 = parent1[:], parent2[:]

            child1 = mutate_tour(child1, mutation_rate, rng)
            child2 = mutate_tour(child2, mutation_rate, rng)

            for child in (child1, child2):
                key = tuple(child)
                if key not in next_seen and len(next_pop) < pop_size:
                    next_seen.add(key)
                    next_pop.append(child)

        # Fill any remaining slots if diversity rejection stopped early
        while len(next_pop) < pop_size:
            rand_tour = base_customers[:]
            rng.shuffle(rand_tour)
            key = tuple(rand_tour)
            if key not in next_seen:
                next_seen.add(key)
                next_pop.append(rand_tour)

        population = next_pop
        evaluated = [
            split_dp(ind, demands, capacity, dist, max_vehicles=max_vehicles)
            for ind in population
        ]
        fitnesses = [cost for _, cost in evaluated]

        gen_best_idx = min(range(pop_size), key=lambda idx: fitnesses[idx])
        if fitnesses[gen_best_idx] < best_cost:
            best_cost = fitnesses[gen_best_idx]
            best_tour = population[gen_best_idx][:]
            best_routes = [r[:] for r in evaluated[gen_best_idx][0]]
            history.append((clock() - start_time, best_cost))

    return GAResult(
        best_tour=best_tour,
        best_routes=best_routes,
        best_cost=best_cost,
        history=history,
    )
