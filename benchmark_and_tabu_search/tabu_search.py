import os
import random
import time

from cvrplib_parser import parse_vrp, check_solution, gap_percent


def greedy_initial(inst):
    """Simple nearest-neighbour start, used only when Clarke-Wright is not available.
    May use more than K routes; the real start should be the Clarke-Wright result."""
    def build():
        d, q, Q = inst["dist"], inst["demand"], inst["capacity"]
        left = set(range(1, inst["n"] + 1))
        routes = []
        while left:
            route, load, cur = [], 0, 0
            while True:
                fits = [c for c in left if load + q[c] <= Q]
                if not fits:
                    break
                nxt = min(fits, key=lambda c: d[cur][c])
                route.append(nxt)
                left.remove(nxt)
                load += q[nxt]
                cur = nxt
            routes.append(route)
        return routes
    return build()


def tabu_search(inst, init_routes, time_limit=30.0, tenure=(5, 15), seed=0,
                verify_every=0, stats=None, neighbor_k=None, max_iters=None):
    """Returns (best_routes, best_cost, history); history = [(seconds, best_cost)].

    verify_every > 0 : every this many iterations, compare the delta-tracked cost and loads
                       with a from-scratch recomputation (delta verification test).
    stats (dict)     : filled with iteration count and elapsed time (Task 6).
    neighbor_k       : candidate list size (None = full neighbourhood).
    max_iters        : iteration limit (instead of time, for measurements).
    """
    d, q, Q = inst["dist"], inst["demand"], inst["capacity"]
    n = inst["n"]
    rng = random.Random(seed)
    routes = [r[:] for r in init_routes if r]
    loads = [sum(q[c] for c in r) for r in routes]

    near = None
    if neighbor_k:
        near = [[]] + [sorted((c for c in range(1, n + 1) if c != i),
                              key=lambda c: d[i][c])[:neighbor_k]
                       for i in range(1, n + 1)]

    def edge(a, b):
        return (a, b) if a < b else (b, a)

    def around(r, p):
        """Predecessor and successor of customer routes[r][p] (depot = 0 at route ends)."""
        route = routes[r]
        prev = route[p - 1] if p > 0 else 0
        nxt = route[p + 1] if p + 1 < len(route) else 0
        return prev, nxt

    def total_cost():
        s = 0
        for r in routes:
            path = [0] + r + [0]
            s += sum(d[path[i]][path[i + 1]] for i in range(len(path) - 1))
        return s

    def neighborhood():
        """Yields (delta, move, added_edges, removed_edges) for every candidate.
        All deltas are O(1): only the 2-4 changed edges are looked at."""
        R = len(routes)
        where = {c: (r, p) for r, rt in enumerate(routes) for p, c in enumerate(rt)}

        def insert_spots(i, r1):
            if near is None:
                for r2 in range(R):
                    if r2 != r1 and loads[r2] + q[i] <= Q:
                        for p2 in range(len(routes[r2]) + 1):
                            yield r2, p2
            else:
                for c in near[i]:
                    r2, pc = where[c]
                    if r2 != r1 and loads[r2] + q[i] <= Q:
                        yield r2, pc          # before c
                        yield r2, pc + 1      # after c

        def swap_pairs():
            if near is None:
                for r1 in range(R):
                    for r2 in range(r1 + 1, R):
                        for p1 in range(len(routes[r1])):
                            for p2 in range(len(routes[r2])):
                                yield r1, p1, r2, p2
            else:
                for r1 in range(R):
                    for p1, i in enumerate(routes[r1]):
                        for j in near[i]:
                            r2, p2 = where[j]
                            if r2 != r1:
                                yield r1, p1, r2, p2

        def star_cuts():
            """2-opt*: cut r1 at p1 and r2 at p2 (the tails swap places)."""
            if near is None:
                for r1 in range(R):
                    for r2 in range(r1 + 1, R):
                        for p1 in range(len(routes[r1]) + 1):
                            for p2 in range(len(routes[r2]) + 1):
                                yield r1, p1, r2, p2
            else:
                for r1 in range(R):
                    for p1 in range(1, len(routes[r1]) + 1):
                        a = routes[r1][p1 - 1]
                        for x in near[a]:      # a's new successor is a near customer
                            r2, p2 = where[x]
                            if r2 != r1:
                                yield r1, p1, r2, p2

        # --- RELOCATE ---
        for r1 in range(R):
            for p1, i in enumerate(routes[r1]):
                p, nx = around(r1, p1)
                gain = d[p][i] + d[i][nx] - d[p][nx]            # saving from removing i
                for r2, p2 in insert_spots(i, r1):
                    a = routes[r2][p2 - 1] if p2 > 0 else 0
                    b = routes[r2][p2] if p2 < len(routes[r2]) else 0
                    delta = d[a][i] + d[i][b] - d[a][b] - gain
                    yield (delta, ("relocate", r1, p1, r2, p2),
                           [edge(p, nx), edge(a, i), edge(i, b)],
                           [edge(p, i), edge(i, nx), edge(a, b)])
        # --- SWAP ---
        for r1, p1, r2, p2 in swap_pairs():
            i, j = routes[r1][p1], routes[r2][p2]
            if (loads[r1] - q[i] + q[j] > Q or loads[r2] - q[j] + q[i] > Q):
                continue
            p, nx = around(r1, p1)
            a, b = around(r2, p2)
            delta = (d[p][j] + d[j][nx] - d[p][i] - d[i][nx]
                     + d[a][i] + d[i][b] - d[a][j] - d[j][b])
            yield (delta, ("swap", r1, p1, r2, p2),
                   [edge(p, j), edge(j, nx), edge(a, i), edge(i, b)],
                   [edge(p, i), edge(i, nx), edge(a, j), edge(j, b)])
        # --- 2-OPT (reverse a segment inside a route) ---
        for r in range(R):
            route = routes[r]
            L = len(route)
            for p1 in range(L - 1):
                for p2 in range(p1 + 1, L):
                    if p1 == 0 and p2 == L - 1:
                        continue                       # reversing the whole route changes nothing
                    a = route[p1 - 1] if p1 > 0 else 0
                    b = route[p2 + 1] if p2 + 1 < L else 0
                    u, v = route[p1], route[p2]
                    delta = d[a][v] + d[u][b] - d[a][u] - d[v][b]
                    yield (delta, ("2opt", r, p1, p2, None),
                           [edge(a, v), edge(u, b)],
                           [edge(a, u), edge(v, b)])
        # --- 2-OPT* (tail exchange, capacity check with prefix loads in O(1)) ---
        pref = []
        for rt in routes:
            acc = [0]
            for c in rt:
                acc.append(acc[-1] + q[c])
            pref.append(acc)
        for r1, p1, r2, p2 in star_cuts():
            L1, L2 = len(routes[r1]), len(routes[r2])
            if (p1 == 0 and p2 == 0) or (p1 == L1 and p2 == L2):
                continue                               # pointless / no change
            if (pref[r1][p1] + loads[r2] - pref[r2][p2] > Q or
                    pref[r2][p2] + loads[r1] - pref[r1][p1] > Q):
                continue
            a = routes[r1][p1 - 1] if p1 > 0 else 0
            b = routes[r1][p1] if p1 < L1 else 0
            c = routes[r2][p2 - 1] if p2 > 0 else 0
            e = routes[r2][p2] if p2 < L2 else 0
            delta = d[a][e] + d[c][b] - d[a][b] - d[c][e]
            yield (delta, ("2opt*", r1, p1, r2, p2),
                   [edge(a, e), edge(c, b)],
                   [edge(a, b), edge(c, e)])

    def apply_move(move):
        kind, r1, p1, r2, p2 = move
        if kind == "relocate":
            i = routes[r1].pop(p1)
            routes[r2].insert(p2, i)
            loads[r1] -= q[i]
            loads[r2] += q[i]
        elif kind == "swap":
            i, j = routes[r1][p1], routes[r2][p2]
            routes[r1][p1], routes[r2][p2] = j, i
            loads[r1] += q[j] - q[i]
            loads[r2] += q[i] - q[j]
        elif kind == "2opt*":
            t1, t2 = routes[r1], routes[r2]
            routes[r1] = t1[:p1] + t2[p2:]
            routes[r2] = t2[:p2] + t1[p1:]
            loads[r1] = sum(q[c] for c in routes[r1])
            loads[r2] = sum(q[c] for c in routes[r2])
        else:                                           # 2opt: r1 = route, p1..r2 = positions
            routes[r1][p1:r2 + 1] = routes[r1][p1:r2 + 1][::-1]
        if any(not r for r in routes):                  # remove routes that became empty
            keep = [k for k, r in enumerate(routes) if r]
            routes[:] = [routes[k] for k in keep]
            loads[:] = [loads[k] for k in keep]

    tabu = {}                                           # edge -> iteration until which it is tabu
    cost = total_cost()
    best_cost, best_routes = cost, [r[:] for r in routes]
    t0 = time.perf_counter()
    history = [(0.0, best_cost)]
    it = 0

    while time.perf_counter() - t0 < time_limit and (max_iters is None or it < max_iters):
        it += 1
        chosen, chosen_delta, chosen_removed = None, float("inf"), None
        for delta, move, added, removed in neighborhood():
            if delta >= chosen_delta:
                continue
            is_tabu = any(tabu.get(e, 0) > it for e in added)
            if is_tabu and not (cost + delta < best_cost - 1e-9):   # aspiration
                continue
            chosen, chosen_delta, chosen_removed = move, delta, removed
        if chosen is None:                                   # everything is tabu
            continue
        apply_move(chosen)
        cost += chosen_delta
        for e in chosen_removed:                             # removed edges become tabu
            tabu[e] = it + rng.randint(*tenure)
        if verify_every and it % verify_every == 0:
            assert abs(cost - total_cost()) < 1e-6, f"delta error: {cost} != {total_cost()}"
            assert loads == [sum(q[c] for c in r) for r in routes], "load error"
            assert all(l <= Q for l in loads), "capacity exceeded"
        if cost < best_cost - 1e-9:
            best_cost, best_routes = cost, [r[:] for r in routes]
            history.append((time.perf_counter() - t0, best_cost))

    if stats is not None:
        stats["iters"] = it
        stats["elapsed"] = time.perf_counter() - t0
    return best_routes, best_cost, history


if __name__ == "__main__":
    inst = parse_vrp(os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "data", "A-n32-k5.vrp"))
    start = greedy_initial(inst)                 # later: the Clarke-Wright result
    best, cost, hist = tabu_search(inst, start, time_limit=10, seed=1)
    assert check_solution(inst, best, claimed_cost=cost) == cost
    bks = 784
    print(f"TS: {cost}  gap: {gap_percent(cost, bks):.2f}%  routes: {len(best)}")

