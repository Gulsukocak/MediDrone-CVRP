from __future__ import annotations

import math
import random
import sys
import unittest
from pathlib import Path
from typing import List, Sequence

REPO_ROOT = Path(__file__).resolve().parent.parent
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from theory_and_genetic_algorithm.genetic_algorithm_split_dp import (
    mutate_tour,
    order_crossover_ox,
    route_distance,
    run_genetic_algorithm,
    split_dp,
    total_solution_distance,
)


def make_euclidean_matrix(coords: Sequence[tuple[float, float]]) -> List[List[float]]:
    size = len(coords)
    matrix = [[0.0] * size for _ in range(size)]
    for i in range(size):
        xi, yi = coords[i]
        for j in range(size):
            if i == j:
                continue
            xj, yj = coords[j]
            matrix[i][j] = math.hypot(xi - xj, yi - yj)
    return matrix


class TestGASplitDP(unittest.TestCase):
    def setUp(self) -> None:
        # Depot at index 0, 8 clinics at indices 1..8
        self.coords = [
            (500.0, 500.0),
            (480.0, 510.0),
            (460.0, 490.0),
            (470.0, 530.0),
            (450.0, 520.0),
            (520.0, 515.0),
            (540.0, 495.0),
            (530.0, 470.0),
            (510.0, 480.0),
        ]
        self.dist = make_euclidean_matrix(self.coords)
        self.demands = [0, 35, 40, 30, 25, 45, 35, 30, 20]
        self.capacity = 100
        self.num_customers = len(self.demands) - 1

    def _assert_feasible_routes(self, routes: List[List[int]]) -> None:
        visited: List[int] = []
        for route in routes:
            self.assertGreaterEqual(len(route), 3, "Route must visit at least one customer.")
            self.assertEqual(route[0], 0, "Route must start at depot 0.")
            self.assertEqual(route[-1], 0, "Route must end at depot 0.")

            customers = route[1:-1]
            self.assertNotIn(0, customers, "Depot must not appear inside a route.")
            load = sum(self.demands[c] for c in customers)
            self.assertLessEqual(
                load,
                self.capacity,
                f"Route {route} exceeds capacity {self.capacity} with load {load}.",
            )
            visited.extend(customers)

        self.assertEqual(
            sorted(visited),
            list(range(1, self.num_customers + 1)),
            "Every customer 1..n must be visited once and only once.",
        )

    def test_split_dp_feasibility_and_cost(self) -> None:
        tour = [1, 2, 3, 4, 5, 6, 7, 8]
        routes, cost = split_dp(
            tour=tour,
            demands=self.demands,
            capacity=self.capacity,
            dist=self.dist,
        )
        self._assert_feasible_routes(routes)
        expected_cost = total_solution_distance(routes, self.dist)
        self.assertAlmostEqual(cost, expected_cost, places=6)
        self.assertGreater(route_distance(routes[0], self.dist), 0.0)

    def test_split_dp_infeasible_single_demand(self) -> None:
        heavy_demands = [0, 150, 20, 20, 20, 20, 20, 20, 20]
        with self.assertRaises(ValueError):
            split_dp(
                tour=[1, 2, 3, 4, 5, 6, 7, 8],
                demands=heavy_demands,
                capacity=self.capacity,
                dist=self.dist,
            )

    def test_ox_preserves_permutation(self) -> None:
        rng = random.Random(123)
        p1 = [1, 2, 3, 4, 5, 6, 7, 8]
        p2 = [8, 7, 6, 5, 4, 3, 2, 1]
        expected_sorted = sorted(p1)

        for _ in range(25):
            c1, c2 = order_crossover_ox(p1, p2, rng)
            self.assertEqual(sorted(c1), expected_sorted)
            self.assertEqual(sorted(c2), expected_sorted)

    def test_mutation_preserves_permutation(self) -> None:
        rng = random.Random(456)
        tour = [3, 1, 4, 2, 8, 5, 7, 6]
        expected_sorted = sorted(tour)

        for _ in range(30):
            mutated = mutate_tour(tour, mutation_rate=1.0, rng=rng)
            self.assertEqual(sorted(mutated), expected_sorted)

    def test_ga_with_initial_tour_and_time_budget(self) -> None:
        cw_seed_tour = [1, 3, 4, 2, 5, 6, 7, 8]
        result = run_genetic_algorithm(
            num_customers=self.num_customers,
            demands=self.demands,
            capacity=self.capacity,
            dist=self.dist,
            max_vehicles=5,
            pop_size=20,
            crossover_rate=0.85,
            mutation_rate=0.25,
            elite_size=2,
            generations=200,
            time_budget_s=0.25,
            seed=7,
            initial_tour=cw_seed_tour,
        )

        self._assert_feasible_routes(result.best_routes)
        self.assertEqual(sorted(result.best_tour), list(range(1, self.num_customers + 1)))
        self.assertGreaterEqual(len(result.history), 1)
        self.assertEqual(result.history[0][0], 0.0)

        # History best_cost should be monotonically non-increasing
        for idx in range(1, len(result.history)):
            self.assertLessEqual(result.history[idx][1], result.history[idx - 1][1] + 1e-9)
            self.assertGreaterEqual(result.history[idx][0], result.history[idx - 1][0])


if __name__ == "__main__":
    unittest.main()
