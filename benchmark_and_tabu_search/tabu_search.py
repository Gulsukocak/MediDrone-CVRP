"""Tabu Search for the CVRP (Task 5).

Solution: list of routes, each route is a list of customers (no depot), e.g. [[3, 5], [1, 2, 4]].

Moves (4 moves, all with O(1) delta evaluation):
  relocate : move one customer to another route
  swap     : exchange one customer between two routes
  2opt     : reverse a segment inside one route
  2opt*    : exchange the tails of two routes

Capacity handling (two modes):
  strict (default)            : infeasible moves are FORBIDDEN; the search stays inside the
                                capacity-feasible region.
  adaptive_penalty=True       : capacity-infeasible moves are allowed and penalised,
                                f = distance + lambda * overload.  lambda is adapted every
                                10 iterations (decreased if the recent solutions were all
                                feasible, increased if they were mostly infeasible).
Number of routes: a solution may use at most K routes. If the starting solution uses more
(e.g. Clarke-Wright on A-n45-k6 gives 7 routes for K = 6), every route above K is penalised
with mu, so the search is pushed to empty a route.
Only solutions that satisfy capacity AND the K limit are accepted as "best" solutions.

Tabu      : edge (arc) based. If a move removes an edge, that edge is tabu for
            tenure iterations; a move is tabu if it adds one of those edges.
Aspiration: a tabu move that yields a new best feasible solution is allowed.
Candidate : if neighbor_k is given, relocate/swap/2opt* only try moves around the
            k nearest neighbours (O(n^2) -> O(n k)).
"""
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
                verify_every=0, stats=None, neighbor_k=None, max_iters=None,
                adaptive_penalty=False, stop_when_feasible=False):
    """Returns (best_routes, best_cost, history); history = [(seconds, best_cost)].

    verify_every > 0 : every this many iterations, compare the delta-tracked cost, overload
                       and route count with a from-scratch recomputation.
    stats (dict)     : filled with iteration count and elapsed time (Task 6).
    neighbor_k       : candidate list size (None = full neighbourhood).
    max_iters        : iteration limit (instead of time, for measurements).
    adaptive_penalty : allow capacity violations with an adaptive penalty (see module doc).
    stop_when_feasible : stop as soon as the first solution satisfying capacity and K is found
                       (used for the route-reduction phase, see tabu_search_k_safe).

    If no solution satisfying capacity and the K limit is ever found, the current solution
    is returned (the caller's feasibility check will then report it).
    """
    d, q, Q = inst["dist"], inst["demand"], inst["capacity"]
    n = inst["n"]
    K = inst["K"] if inst["K"] is not None else 10 ** 9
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

    def ov(load):
        return load - Q if load > Q else 0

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

    strict = not adaptive_penalty

    def neighborhood():
        """Yields (delta, d_over, d_routes, move, added_edges, removed_edges) per candidate.
        delta = change of distance, d_over = change of total overload, d_routes = change of
        the number of routes. All are O(1): only the 2-4 changed edges and routes are used."""
        R = len(routes)
        where = {c: (r, p) for r, rt in enumerate(routes) for p, c in enumerate(rt)}

        def insert_spots(i, r1):
            if near is None:
                for r2 in range(R):
                    if r2 != r1 and not (strict and loads[r2] + q[i] > Q):
                        for p2 in range(len(routes[r2]) + 1):
                            yield r2, p2
            else:
                for c in near[i]:
                    r2, pc = where[c]
                    if r2 != r1 and not (strict and loads[r2] + q[i] > Q):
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
            becomes_empty = len(routes[r1]) == 1
            for p1, i in enumerate(routes[r1]):
                p, nx = around(r1, p1)
                gain = d[p][i] + d[i][nx] - d[p][nx]            # saving from removing i
                for r2, p2 in insert_spots(i, r1):
                    if strict:
                        d_over = 0                  # insert_spots already checked the capacity
                    else:
                        d_over = (ov(loads[r1] - q[i]) + ov(loads[r2] + q[i])
                                  - ov(loads[r1]) - ov(loads[r2]))
                    a = routes[r2][p2 - 1] if p2 > 0 else 0
                    b = routes[r2][p2] if p2 < len(routes[r2]) else 0
                    delta = d[a][i] + d[i][b] - d[a][b] - gain
                    yield (delta, d_over, -1 if becomes_empty else 0,
                           ("relocate", r1, p1, r2, p2),
                           [edge(p, nx), edge(a, i), edge(i, b)],
                           [edge(p, i), edge(i, nx), edge(a, b)])
        # --- SWAP ---
        for r1, p1, r2, p2 in swap_pairs():
            i, j = routes[r1][p1], routes[r2][p2]
            l1 = loads[r1] - q[i] + q[j]
            l2 = loads[r2] - q[j] + q[i]
            if strict:
                if l1 > Q or l2 > Q:
                    continue
                d_over = 0
            else:
                d_over = ov(l1) + ov(l2) - ov(loads[r1]) - ov(loads[r2])
            p, nx = around(r1, p1)
            a, b = around(r2, p2)
            delta = (d[p][j] + d[j][nx] - d[p][i] - d[i][nx]
                     + d[a][i] + d[i][b] - d[a][j] - d[j][b])
            yield (delta, d_over, 0, ("swap", r1, p1, r2, p2),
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
                    yield (delta, 0, 0, ("2opt", r, p1, p2, None),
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
            l1 = pref[r1][p1] + loads[r2] - pref[r2][p2]
            l2 = pref[r2][p2] + loads[r1] - pref[r1][p1]
            if strict:
                if l1 > Q or l2 > Q:
                    continue
                d_over = 0
            else:
                d_over = ov(l1) + ov(l2) - ov(loads[r1]) - ov(loads[r2])
            a = routes[r1][p1 - 1] if p1 > 0 else 0
            b = routes[r1][p1] if p1 < L1 else 0
            c = routes[r2][p2 - 1] if p2 > 0 else 0
            e = routes[r2][p2] if p2 < L2 else 0
            delta = d[a][e] + d[c][b] - d[a][b] - d[c][e]
            d_routes = -(int(p1 == 0 and p2 == L2) + int(p1 == L1 and p2 == 0))
            yield (delta, d_over, d_routes, ("2opt*", r1, p1, r2, p2),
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

    def excess(num_routes):
        return num_routes - K if num_routes > K else 0

    tabu = {}                                           # edge -> iteration until which it is tabu
    cost = total_cost()
    over = sum(ov(l) for l in loads)
    nroutes = len(routes)
    # penalty weights (distance units)
    lam0 = cost / max(1, sum(q))                        # distance per unit of demand
    lam = lam0
    mu = 2.0 * cost / max(1, nroutes) if nroutes > K else 0.0   # only used while routes > K
    recent = []                                         # was the capacity respected recently?

    def is_feasible(o, r):
        return o == 0 and r <= K

    if is_feasible(over, nroutes):
        best_cost, best_routes = cost, [r[:] for r in routes]
    else:
        best_cost, best_routes = float("inf"), None
    t0 = time.perf_counter()
    history = [(0.0, best_cost)] if best_routes is not None else []
    it = 0

    while time.perf_counter() - t0 < time_limit and (max_iters is None or it < max_iters):
        it += 1
        chosen = None
        chosen_f = float("inf")
        for delta, d_over, d_routes, move, added, removed in neighborhood():
            f = delta
            if d_over:
                f += lam * d_over
            if d_routes and mu:
                f += mu * (excess(nroutes + d_routes) - excess(nroutes))
            if f >= chosen_f:
                continue
            if any(tabu.get(e, 0) > it for e in added):
                # aspiration: only if it gives a new best FEASIBLE solution
                if not (is_feasible(over + d_over, nroutes + d_routes)
                        and cost + delta < best_cost - 1e-9):
                    continue
            chosen, chosen_f = (delta, d_over, d_routes, move), f
            chosen_removed = removed
        if chosen is None:                              # everything is tabu
            continue
        delta, d_over, d_routes, move = chosen
        apply_move(move)
        cost += delta
        over += d_over
        nroutes += d_routes
        for e in chosen_removed:                        # removed edges become tabu
            tabu[e] = it + rng.randint(*tenure)
        if verify_every and it % verify_every == 0:
            assert abs(cost - total_cost()) < 1e-6, f"delta error: {cost} != {total_cost()}"
            assert loads == [sum(q[c] for c in r) for r in routes], "load error"
            assert over == sum(ov(l) for l in loads), "overload error"
            assert nroutes == len(routes), "route count error"
            if strict:
                assert all(l <= Q for l in loads), "capacity exceeded"
        if adaptive_penalty:                            # adapt lambda every 10 iterations
            recent.append(over == 0)
            if len(recent) == 10:
                ok = sum(recent)
                if ok >= 8:
                    lam = max(lam / 1.5, lam0 / 100.0)
                elif ok <= 2:
                    lam = min(lam * 1.5, lam0 * 1000.0)
                recent = []
        if is_feasible(over, nroutes) and cost < best_cost - 1e-9:
            best_cost, best_routes = cost, [r[:] for r in routes]
            history.append((time.perf_counter() - t0, best_cost))
            if stop_when_feasible:
                break

    if stats is not None:
        stats["iters"] = it
        stats["elapsed"] = time.perf_counter() - t0
    if best_routes is None:                             # never feasible: return current solution
        return [r[:] for r in routes], cost, history
    return best_routes, best_cost, history


def tabu_search_k_safe(inst, init_routes, time_limit=30.0, repair_fraction=0.3,
                       stats=None, **kwargs):
    """Tabu Search that always respects the K limit when it is possible.

    If the starting solution already uses at most K routes, this is plain (strict) tabu_search.
    If it uses more (e.g. Clarke-Wright on A-n45-k6: 7 routes, K = 6), phase 1 runs the
    penalty mode (capacity violations allowed, routes above K penalised) until the first
    solution with capacity and K satisfied is found (at most repair_fraction of the time
    budget). Phase 2 is then the normal strict tabu_search from that solution.
    Same return value as tabu_search. kwargs are passed to tabu_search (tenure, seed, ...).
    """
    K = inst["K"] if inst["K"] is not None else 10 ** 9
    start = [r[:] for r in init_routes if r]
    if len(start) <= K:
        return tabu_search(inst, start, time_limit=time_limit, stats=stats, **kwargs)

    t0 = time.perf_counter()
    s1 = {}
    routes1, cost1, _ = tabu_search(inst, start, time_limit=time_limit * repair_fraction,
                                    stats=s1, adaptive_penalty=True,
                                    stop_when_feasible=True, **kwargs)
    used = time.perf_counter() - t0
    feasible_found = len(routes1) <= K and all(
        sum(inst["demand"][c] for c in r) <= inst["capacity"] for r in routes1)
    if not feasible_found:                  # repair failed: keep the penalty mode for the rest
        s2 = {}
        routes2, cost2, hist2 = tabu_search(inst, routes1, time_limit=time_limit - used,
                                            stats=s2, adaptive_penalty=True, **kwargs)
        hist2 = [(used + t, c) for t, c in hist2]
    else:
        s2 = {}
        routes2, cost2, hist2 = tabu_search(inst, routes1, time_limit=time_limit - used,
                                            stats=s2, **kwargs)
        hist2 = [(used + t, c) for t, c in hist2]
    if stats is not None:
        stats["iters"] = s1.get("iters", 0) + s2.get("iters", 0)
        stats["elapsed"] = time.perf_counter() - t0
    return routes2, cost2, hist2


if __name__ == "__main__":
    inst = parse_vrp(os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
                                  "data", "A-n32-k5.vrp"))
    start = greedy_initial(inst)                 # later: the Clarke-Wright result
    best, cost, hist = tabu_search(inst, start, time_limit=10, seed=1)
    assert check_solution(inst, best, claimed_cost=cost) == cost
    bks = 784
    print(f"TS: {cost}  gap: {gap_percent(cost, bks):.2f}%  routes: {len(best)}")
