"""Task 6: complexity measurements (Tabu Search side).

  python complexity_bench.py delta        # delta vs full re-evaluation (per move)
  python complexity_bench.py iter         # time per iteration vs n (full neighbourhood and candidate list)
  python complexity_bench.py iter 512     # set the largest n (default 256)

Output: results/complexity_delta.csv, results/complexity_iter.csv, plots (.png)
and the log-log slopes on screen. Theory:
  move evaluation with delta        : O(1)       (slope ~ 0)
  full re-evaluation                : O(n)       (slope ~ 1)
  one iteration, full neighbourhood : O(n^2)     (slope ~ 2)
  one iteration, candidate list     : O(n k)     (slope ~ 1)
"""
import csv
import math
import os
import random
import statistics
import sys
import time

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

from tabu_search import tabu_search, greedy_initial
from benchmark_instances import make_tiny, RESULTS_DIR, PLOTS_DIR

OUT = RESULTS_DIR


def bench(mode, nmax=256):
    def slope(xs, ys):
        lx, ly = [math.log(x) for x in xs], [math.log(y) for y in ys]
        mx, my = statistics.mean(lx), statistics.mean(ly)
        return (sum((a - mx) * (b - my) for a, b in zip(lx, ly))
                / sum((a - mx) ** 2 for a in lx))

    def save(path, header, rows):
        with open(path, "w", newline="") as f:
            w = csv.writer(f)
            w.writerow(header)
            w.writerows(rows)

    os.makedirs(OUT, exist_ok=True)
    os.makedirs(PLOTS_DIR, exist_ok=True)

    if mode == "delta":
        sizes = [50, 100, 200, 400, 800, 1600]
        M = 3000
        rows = []
        for n in sizes:
            inst = make_tiny(n, seed=n, Q=100)
            d = inst["dist"]
            routes = greedy_initial(inst)
            rng = random.Random(1)

            def sample():
                moves = []
                while len(moves) < M:
                    r1, r2 = rng.sample(range(len(routes)), 2)
                    moves.append((r1, rng.randrange(len(routes[r1])),
                                  r2, rng.randrange(len(routes[r2]) + 1)))
                return moves
            moves = sample()

            def delta_eval(r1, p1, r2, p2):          # O(1): 6 distance look-ups
                i = routes[r1][p1]
                p = routes[r1][p1 - 1] if p1 > 0 else 0
                nx = routes[r1][p1 + 1] if p1 + 1 < len(routes[r1]) else 0
                a = routes[r2][p2 - 1] if p2 > 0 else 0
                b = routes[r2][p2] if p2 < len(routes[r2]) else 0
                return d[a][i] + d[i][b] - d[a][b] - (d[p][i] + d[i][nx] - d[p][nx])

            def full_eval(r1, p1, r2, p2):           # O(n): copy + recompute the whole cost
                new = [r[:] for r in routes]
                i = new[r1].pop(p1)
                new[r2].insert(p2, i)
                s = 0
                for r in new:
                    path = [0] + r + [0]
                    s += sum(d[path[k]][path[k + 1]] for k in range(len(path) - 1))
                return s

            base = full_eval(0, 0, 1, 0) * 0           # warm-up
            t = time.perf_counter()
            for m in moves:
                delta_eval(*m)
            t_delta = (time.perf_counter() - t) / M
            t = time.perf_counter()
            for m in moves[:500]:
                full_eval(*m)
            t_full = (time.perf_counter() - t) / 500
            # correctness: delta == full difference
            cur = sum(sum(d[a][b] for a, b in zip([0] + r, r + [0])) for r in routes)
            for m in moves[:200]:
                assert full_eval(*m) - cur == delta_eval(*m)
            rows.append([n, t_delta, t_full, t_full / t_delta])
            print(f"n={n:5d}  delta={t_delta*1e6:7.2f} us  full={t_full*1e6:9.1f} us  "
                  f"speed-up x{t_full / t_delta:8.1f}")
        save(f"{OUT}/complexity_delta.csv",
             ["n", "sec_per_move_delta", "sec_per_move_full", "speedup"], rows)
        ns = [r[0] for r in rows]
        print(f"log-log slope: delta={slope(ns, [r[1] for r in rows]):.2f} (theory 0), "
              f"full={slope(ns, [r[2] for r in rows]):.2f} (theory 1)")
        plt.figure(figsize=(5, 4))
        plt.loglog(ns, [r[1] for r in rows], "o-", label="delta O(1)")
        plt.loglog(ns, [r[2] for r in rows], "s-", label="full re-evaluation O(n)")
        plt.xlabel("n")
        plt.ylabel("seconds per move evaluation")
        plt.legend()
        plt.tight_layout()
        plt.savefig(f"{PLOTS_DIR}/complexity_delta.png", dpi=150)

    elif mode == "iter":
        sizes = [s for s in (32, 64, 128, 256, 512) if s <= nmax]
        series = {"full neighborhood": None, "candidate list k=10": 10}
        rows, curves = [], {}
        for label, k in series.items():
            curves[label] = []
            for n in sizes:
                inst = make_tiny(n, seed=n, Q=100)
                stats = {}
                tabu_search(inst, greedy_initial(inst), time_limit=1e9, seed=1,
                            max_iters=20, neighbor_k=k, stats=stats)
                spi = stats["elapsed"] / stats["iters"]
                curves[label].append(spi)
                rows.append([label, n, spi])
                print(f"{label:22s} n={n:4d}  {spi*1000:9.2f} ms/iter", flush=True)
            print(f"  -> slope ({label}) = {slope(sizes, curves[label]):.2f}")
        save(f"{OUT}/complexity_iter.csv", ["variant", "n", "sec_per_iter"], rows)
        plt.figure(figsize=(5, 4))
        for label, ys in curves.items():
            plt.loglog(sizes, ys, "o-", label=f"{label} (slope {slope(sizes, ys):.2f})")
        plt.xlabel("n")
        plt.ylabel("seconds / iteration")
        plt.legend()
        plt.tight_layout()
        plt.savefig(f"{PLOTS_DIR}/complexity_iter.png", dpi=150)


if __name__ == "__main__":
    bench(sys.argv[1] if len(sys.argv) > 1 else "delta",
          int(sys.argv[2]) if len(sys.argv) > 2 else 256)
