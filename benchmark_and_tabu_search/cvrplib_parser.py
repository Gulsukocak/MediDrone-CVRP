import math
import re


def parse_vrp(path):
    """Reads a .vrp file and returns the common instance dictionary.

    inst = {
        "name": str, "n": number of customers, "K": number of vehicles (from the file name),
        "capacity": Q, "coords": [(x, y), ...],   # index 0 = depot
        "demand": [0, q1, ..., qn], "dist": (n+1)x(n+1) int matrix
    }
    Note: in Augerat Set A the depot is node 1 -> index 0.
    """
    def read_all():
        header, coords, demand = {}, {}, {}
        section = None
        with open(path) as f:
            for raw in f:
                ln = raw.strip()
                if not ln:
                    continue
                up = ln.upper()
                if up.startswith("NODE_COORD_SECTION"):
                    section = "coord"
                elif up.startswith("DEMAND_SECTION"):
                    section = "demand"
                elif up.startswith("DEPOT_SECTION"):
                    section = "depot"
                elif up.startswith("EOF"):
                    break
                elif section is None:
                    if ":" in ln:
                        k, v = ln.split(":", 1)
                        header[k.strip().upper()] = v.strip()
                elif section == "coord":
                    i, x, y = ln.split()[:3]
                    coords[int(i)] = (float(x), float(y))
                elif section == "demand":
                    i, qv = ln.split()[:2]
                    demand[int(i)] = int(qv)
        return header, coords, demand

    def nint(x):
        return int(x + 0.5)

    header, coords, demand = read_all()
    ids = sorted(coords)                      # 1..n+1  ->  0..n
    xy = [coords[i] for i in ids]
    dem = [demand[i] for i in ids]
    size = len(ids)
    dist = [[nint(math.hypot(xy[a][0] - xy[b][0], xy[a][1] - xy[b][1]))
             for b in range(size)] for a in range(size)]

    name = header.get("NAME", path)
    m = re.search(r"-k(\d+)", name)           # "A-n32-k5" -> K = 5
    return {
        "name": name,
        "n": size - 1,
        "K": int(m.group(1)) if m else None,
        "capacity": int(header["CAPACITY"]),
        "coords": xy,
        "demand": dem,
        "dist": dist,
    }


def check_solution(inst, routes, claimed_cost=None):
    """Independent verification: every customer exactly once, capacity, K limit,
    the cost is recomputed FROM SCRATCH. Raises AssertionError on any violation."""
    d, q, Q = inst["dist"], inst["demand"], inst["capacity"]

    def route_cost(r):
        path = [0] + list(r) + [0]
        return sum(d[path[i]][path[i + 1]] for i in range(len(path) - 1))

    routes = [r for r in routes if r]
    seen = sorted(c for r in routes for c in r)
    assert seen == list(range(1, inst["n"] + 1)), "customer missing or duplicated"
    for r in routes:
        assert sum(q[c] for c in r) <= Q, f"capacity exceeded: {r}"
    if inst["K"] is not None:
        assert len(routes) <= inst["K"], f"{len(routes)} routes > K={inst['K']}"
    total = sum(route_cost(r) for r in routes)
    if claimed_cost is not None:
        assert abs(total - claimed_cost) <= 1e-6 * max(1.0, abs(total)), \
            f"cost mismatch: {total} != {claimed_cost}"
    return total


def gap_percent(cost, bks):
    return 100.0 * (cost - bks) / bks

