import csv
import json
import math
import os
import random

from cvrplib_parser import check_solution, parse_vrp
from tabu_search import tabu_search_k_safe, greedy_initial

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DATA_DIR = os.path.join(BASE_DIR, "data")
RESULTS_DIR = os.path.join(BASE_DIR, "results")
PLOTS_DIR = os.path.join(BASE_DIR, "plots")

# (file name, BKS): CHECK the BKS values against CVRPLIB!
_BENCH = {
    "A-n32-k5": ("A-n32-k5.vrp", 784),
    "A-n45-k6": ("A-n45-k6.vrp", 944),
    "A-n60-k9": ("A-n60-k9.vrp", 1354),
    "A-n80-k10": ("A-n80-k10.vrp", 1763),
    # The team's MediDrone instance (distance_matrix.csv is read from the same folder). No BKS -> None
    "MediDrone": ("medidrone_instance.csv", None),
}
BENCHMARKS = {k: (os.path.join(DATA_DIR, f), bks) for k, (f, bks) in _BENCH.items()}


def load_medidrone(instance_csv, capacity=100, matrix_name="distance_matrix.csv"):
    """The team's MediDrone instance: medidrone_instance.csv (clinic_id,x,y,demand,side)
    + distance_matrix.csv in the same folder (101x101, no header, Bosphorus penalty included).
    Depot at the centre (500, 500); K = ceil(sum(q)/Q) + 1 (assignment rule)."""
    coords, demand, side = [(500.0, 500.0)], [0], ["Depot"]
    with open(instance_csv, newline="", encoding="utf-8") as f:
        for row in csv.DictReader(f):
            coords.append((float(row["x"]), float(row["y"])))
            demand.append(int(row["demand"]))
            side.append(row["side"])
    matrix_path = os.path.join(os.path.dirname(instance_csv), matrix_name)
    with open(matrix_path, newline="", encoding="utf-8") as f:
        dist = [[float(v) for v in row] for row in csv.reader(f) if row]
    n = len(demand) - 1
    assert len(dist) == n + 1 and all(len(r) == n + 1 for r in dist), "distance matrix size does not match"
    return {"name": "MediDrone", "n": n, "K": math.ceil(sum(demand) / capacity) + 1,
            "capacity": capacity, "coords": coords, "demand": demand, "side": side,
            "dist": dist}


def load_instance(path):
    """Turns a .vrp (CVRPLIB), .csv (MediDrone) or .json (tiny) file into an instance dictionary."""
    if path.endswith(".csv"):
        return load_medidrone(path)
    if path.endswith(".json"):
        with open(path) as f:
            return json.load(f)
    return parse_vrp(path)


def make_tiny(n, seed, Q=50):
    """Random tiny instance; same dictionary format as cvrplib_parser.parse_vrp."""
    def build():
        rng = random.Random(seed)
        coords = [(50.0, 50.0)] + [(rng.uniform(0, 100), rng.uniform(0, 100))
                                   for _ in range(n)]
        demand = [0] + [rng.randint(5, 25) for _ in range(n)]
        dist = [[int(math.hypot(a[0] - b[0], a[1] - b[1]) + 0.5)
                 for b in coords] for a in coords]
        K = math.ceil(sum(demand) / Q) + 1
        return {"name": f"tiny-n{n}-s{seed}", "n": n, "K": K, "capacity": Q,
                "coords": coords, "demand": demand, "dist": dist}
    return build()


def exact_optimum(inst):
    """(optimal_cost, optimal_routes). Bitmask DP, bit i  <->  customer i+1."""
    n, K, Q = inst["n"], inst["K"], inst["capacity"]
    d, q = inst["dist"], inst["demand"]
    INF = float("inf")
    full = (1 << n) - 1

    load = [0] * (full + 1)
    for mask in range(1, full + 1):
        low = (mask & -mask).bit_length() - 1
        load[mask] = load[mask & (mask - 1)] + q[low + 1]

    # --- 1) Held-Karp: hk[mask][j] = shortest path from the depot visiting mask and ending at j ---
    hk = [[INF] * n for _ in range(full + 1)]
    par = [[-1] * n for _ in range(full + 1)]
    for j in range(n):
        hk[1 << j][j] = d[0][j + 1]
    for mask in range(1, full + 1):
        if load[mask] > Q:
            continue                                   # does not fit into one route
        for j in range(n):
            cur = hk[mask][j]
            if cur == INF:
                continue
            for k in range(n):
                if mask >> k & 1:
                    continue
                nm = mask | (1 << k)
                v = cur + d[j + 1][k + 1]
                if v < hk[nm][k]:
                    hk[nm][k] = v
                    par[nm][k] = j

    rcost = [INF] * (full + 1)
    rlast = [-1] * (full + 1)
    for mask in range(1, full + 1):
        if load[mask] > Q:
            continue
        for j in range(n):
            v = hk[mask][j] + d[j + 1][0]
            if v < rcost[mask]:
                rcost[mask], rlast[mask] = v, j

    def route_of(mask):
        seq, j = [], rlast[mask]
        while mask:
            seq.append(j + 1)
            pj = par[mask][j]
            mask ^= 1 << j
            j = pj
        return seq[::-1]

    # --- 2) Partition DP: dp[k][mask] = minimum cost with at most k routes ---
    dp = [[INF] * (full + 1) for _ in range(K + 1)]
    choice = [[0] * (full + 1) for _ in range(K + 1)]
    dp[0][0] = 0
    for k in range(1, K + 1):
        dp[k][0] = 0
        for mask in range(1, full + 1):
            low = mask & -mask                          # fix the lowest bit to avoid counting a partition twice
            rest = mask ^ low
            sub = rest
            while True:
                s = sub | low
                if rcost[s] < INF:
                    v = rcost[s] + dp[k - 1][mask ^ s]
                    if v < dp[k][mask]:
                        dp[k][mask], choice[k][mask] = v, s
                if sub == 0:
                    break
                sub = (sub - 1) & rest

    best = dp[K][full]
    routes, mask, k = [], full, K
    while mask:
        s = choice[k][mask]
        routes.append(route_of(s))
        mask ^= s
        k -= 1
    return int(best), routes


def run_experiment(sizes=(7, 8, 9), seeds=range(10), time_limit=2.0,
                   out_csv=None):
    out_csv = out_csv or os.path.join(RESULTS_DIR, "tiny_results.csv")
    os.makedirs(RESULTS_DIR, exist_ok=True)
    os.makedirs(os.path.join(DATA_DIR, "tiny"), exist_ok=True)
    rows = []
    for n in sizes:
        inst = make_tiny(n, seed=100 + n)
        opt, opt_routes = exact_optimum(inst)
        assert check_solution(inst, opt_routes, claimed_cost=opt) == opt
        with open(os.path.join(DATA_DIR, "tiny", f"{inst['name']}.json"), "w") as f:       # reproducibility
            json.dump(inst, f)
        hits = 0
        for s in seeds:
            start = greedy_initial(inst)
            routes, cost, _ = tabu_search_k_safe(inst, start, time_limit=time_limit, seed=s)
            try:
                check_solution(inst, routes, claimed_cost=cost)
                ok = True
            except AssertionError:
                ok = False                                  # e.g. K exceeded
            hit = ok and cost == opt
            hits += hit
            rows.append([inst["name"], n, opt, s, cost, ok, hit])
        print(f"{inst['name']}: optimum={opt}, Tabu reached the optimum: {hits}/{len(list(seeds))}")
    with open(out_csv, "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["instance", "n", "optimum", "seed", "ts_cost", "feasible", "hit_optimum"])
        w.writerows(rows)


if __name__ == "__main__":
    run_experiment()
