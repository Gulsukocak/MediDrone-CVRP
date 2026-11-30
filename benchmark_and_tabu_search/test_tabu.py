from cvrplib_parser import check_solution
from tabu_search import tabu_search, tabu_search_k_safe, greedy_initial
from benchmark_instances import make_tiny, exact_optimum


def run_tests():
    def delta_and_feasibility():
        for n, seed in [(20, 1), (40, 2), (60, 3)]:
            inst = make_tiny(n, seed, Q=100)
            start = greedy_initial(inst)
            start_cost = sum(
                sum(inst["dist"][a][b] for a, b in zip([0] + r, r + [0])) for r in start)
            for k in (None, 8):
                routes, cost, _ = tabu_search(inst, start, time_limit=30, seed=seed,
                                              verify_every=1, max_iters=150,
                                              neighbor_k=k)
                # Exceeding K can come from the greedy start; only capacity/customer checks here:
                inst2 = dict(inst, K=None)
                assert check_solution(inst2, routes, claimed_cost=cost) == cost
                assert cost <= start_cost
                print(f"  n={n} k={k}: delta verification OK, {start_cost} -> {cost}")

    def optimum_on_tiny():
        for n in (7, 8, 9):
            inst = make_tiny(n, 100 + n)
            opt, _ = exact_optimum(inst)
            hits = 0
            for s in range(5):
                routes, cost, _ = tabu_search_k_safe(inst, greedy_initial(inst), time_limit=1.0,
                                              seed=s, verify_every=1)
                hits += (cost == opt)
            print(f"  tiny n={n}: optimum={opt}, Tabu found it in {hits}/5 runs")
            assert hits >= 1

    def penalty_mode_and_k_limit():
        """Penalty mode: delta, overload and route-count bookkeeping are exact, and the
        K-safe wrapper returns a solution with at most K routes even from a bad start."""
        for n, seed in [(30, 1), (60, 2)]:
            inst = make_tiny(n, seed, Q=100)
            tight = dict(inst, K=max(2, inst["K"] - 3))        # very tight K, bookkeeping test only
            start = [[c] for c in range(1, n + 1)]             # n routes, far above K
            for ap in (False, True):
                for k in (None, 8):
                    tabu_search(tight, start, time_limit=30, seed=seed, verify_every=1,
                                max_iters=60, neighbor_k=k, adaptive_penalty=ap)
            routes, cost, _ = tabu_search_k_safe(inst, start, time_limit=6, seed=seed)
            assert check_solution(inst, routes, claimed_cost=cost) == cost
            print(f"  n={n}: penalty mode verified; K-safe wrapper gives "
                  f"{len(routes)} routes (K={inst['K']}), cost {cost}")

    print("Delta + feasibility test")
    delta_and_feasibility()
    print("Penalty mode and K limit test")
    penalty_mode_and_k_limit()
    print("Tiny optimum test")
    optimum_on_tiny()
    print("ALL TESTS PASSED")


if __name__ == "__main__":
    run_tests()
