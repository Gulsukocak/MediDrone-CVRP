# Task 1 – Theoretical Foundations (NP-Hardness, Reductions & Metric Preservation)

## 1. NP Membership of CVRP (Decision Version)

**Problem definition (decision):** Given a complete undirected graph $G = (V, E)$ with depot $0$ and customers $\{1, \dots, n\}$, 
edge distances $d : E \to \mathbb{R}^+$, positive customer demands $q_i \in \mathbb{Z}^+$ ($q_i \le Q$), vehicle capacity $Q \in \mathbb{Z}^+$, 
fleet size $K \in \mathbb{Z}^+$, and a cost bound $B \in \mathbb{R}^+$, does there exist a feasible set of at most $K$ routes starting and ending at depot $0$, 
visiting each customer $1, \dots, n$ once, with total demand per route at most $Q$ and total distance at most $B$?

* **Certificate:** A list of at most $K$ routes, where each route is a sequence of vertices starting and ending at $0$ and containing a subset
* of $\{1, \dots, n\}$, together with the claimed total distance. Its encoding size is polynomial in $n$ and $K$ (specifically $O(n + K)$).
* **Verifier:** A deterministic verifier checks in polynomial time that:
  1. The number of routes is at most $K$.
  2. Every route starts at $0$ and ends at $0$.
  3. Every customer $i \in \{1, \dots, n\}$ appears in **exactly one** route and **exactly once** (no missing or duplicate customers).
  4. For every route $R$, $\sum_{i \in R \setminus \{0\}} q_i \le Q$.
  5. The sum of edge weights along all routes is at most $B$.
* **Time complexity:** Checking route count, endpoints, customer coverage/uniqueness, capacity sums, and total distance requires
* scanning $O(n + K)$ route entries and summing at most $O(n + K)$ edges, which runs in $O(n + K)$ (polynomial) time.
* Therefore, **CVRP (decision) $\in \text{NP}$**.

---

## 2. Polynomial-Time Reduction Chain ($\text{HC} \le_p \text{TSP} \le_p \text{CVRP}$)

### Step A: $\text{Hamiltonian Cycle} \le_p \text{TSP (Decision)}$

* **Construction:** Given an instance $(G, E)$ of Hamiltonian Cycle with $|V| = m$ vertices, construct a complete graph $G' = (V, E')$ on the same
* vertex set with edge weights:
  $$w(u, v) = \begin{cases} 1, & \text{if } \{u, v\} \in E, \\ 2, & \text{if } \{u, v\} \notin E. \end{cases}$$
  Set the TSP decision bound to $B_{\text{TSP}} = m$.
* **Polynomial time:** Building the weight matrix over $\binom{m}{2}$ pairs takes $O(m^2)$ time, which is polynomial in $|V|$.
* **Correctness ($\text{YES} \iff \text{YES}$):**
  * $(\Rightarrow)$ If $G$ has a Hamiltonian cycle $(v_1, v_2, \dots, v_m, v_1)$ with all edges in $E$, then the same tour in $G'$ uses $m$ edges
  * of weight $1$, giving total cost $m \le B_{\text{TSP}}$.
  * $(\Leftarrow)$ Since every tour of $m$ vertices in $G'$ uses $m$ edges and each edge has weight at least $1$, total cost is at least $m$, with
  * equality if and only if all $m$ tour edges have weight $1$. By construction, weight-$1$ edges correspond to edges in $E$, so the tour is a Hamiltonian
  * cycle in $G$.

Hence, **TSP (decision) is NP-hard** (and NP-complete).

### Step B: $\text{TSP (Decision)} \le_p \text{CVRP (Decision)}$

* **Construction:** Given a TSP decision instance on $m + 1$ vertices with distance function $d_{\text{TSP}}$ and bound $B$, label one vertex as
* depot $0$ and the remaining $n = m$ vertices as customers $\{1, \dots, n\}$. Set:
  * Customer demands: $q_i = 1$ for all $i \in \{1, \dots, n\}$,
  * Vehicle capacity: $Q = n$,
  * Number of vehicles: $K = 1$,
  * Distance function: $d_{\text{CVRP}} = d_{\text{TSP}}$,
  * Cost bound: $B_{\text{CVRP}} = B$.
* **Polynomial time:** Setting $q_i = 1$, $Q = n$, $K = 1$, and copying $d_{\text{TSP}}$ takes $O(n^2)$ time, which is polynomial in the input size.
* **Correctness ($\text{YES} \iff \text{YES}$):**
  * With $K = 1$ and $Q = n$, the single vehicle must visit all $n$ customers in one route starting and ending at $0$, with total
  * demand $\sum_{i=1}^n q_i = n \le Q$.
  * A single depot-to-depot route visiting all $n$ customers once corresponds bijectively to a Hamiltonian tour of all $n + 1$ vertices in the TSP
  * instance with the exact same total edge weight. Thus, a feasible CVRP route of cost $\le B$ exists if and only if a TSP tour of cost $\le B$ exists.

Hence, **CVRP (decision) is NP-hard**.

### Composition of Polynomial-Time Reductions

Suppose reduction $f_1$ transforms an instance $x$ of $\text{HC}$ into an instance $y = f_1(x)$ of $\text{TSP}$ in $O(p_1(|x|))$ time, and 
reduction $f_2$ transforms an instance $y$ of $\text{TSP}$ into an instance $z = f_2(y)$ of $\text{CVRP}$ in $O(p_2(|y|))$ time, where $p_1, p_2$ are 
polynomials.

Because $f_1$ runs in polynomial time, $|y| = O(p_1(|x|))$. Running $f_2(f_1(x))$ therefore takes $O(p_1(|x|) + p_2(p_1(|x|)))$ time, which is 
a composition/sum of polynomials and hence polynomial in $|x|$. Moreover, $x \in \text{HC} \iff f_1(x) \in \text{TSP} \iff f_2(f_1(x)) \in \text{CVRP}$. 
Therefore, the composition $f_2 \circ f_1$ is a valid polynomial-time reduction, and NP-hardness carries from $\text{HC}$ through $\text{TSP}$ to $\text{CVRP}$.

---

## 3. Hidden Second NP-Hard Subproblem: Feasibility & Bin Packing

Ignore edge distances and consider only the feasibility question: *"Can all customers $\{1, \dots, n\}$ with demands $q_i \in \mathbb{Z}^+$ be 
served using at most $K$ routes of capacity $Q$?"*

* **Reduction from Bin Packing (decision):** Given items with sizes $s_1, \dots, s_n \in \mathbb{Z}^+$, bin capacity $C \in \mathbb{Z}^+$, and bin
* count $B_{\text{bins}} \in \mathbb{Z}^+$, create $n$ customers with demands $q_i = s_i$ (assuming $s_i \le C$), set vehicle capacity $Q = C$, set fleet
* size $K = B_{\text{bins}}$, and set all edge distances to $0$ (or any metric distances). Each route corresponds to one bin because the set of customers
* assigned to a route is feasible iff the sum of their demands is at most $Q$. Thus, a capacity-feasible partition into at most $K$ routes exists if and only
* if the items pack into at most $K$ bins. Since Bin Packing is NP-complete (and checking a proposed partition into at most $K$ subsets of total weight $\le Q$
* is in NP), **the CVRP feasibility subproblem is NP-complete**.
* **Implications for metaheuristics:** Even when we only care about feasibility before optimizing travel cost, deciding whether a valid partition
* into $\le K$ capacity-respecting routes exists is already NP-complete in general. In practice, tight capacity-to-demand ratios or strict vehicle
* limits $K$ can trap local search or population-based methods in infeasible regions or cause moves/splits to violate vehicle limits, making feasible
* initialization, penalty/repair mechanisms, or careful move filtering essential.

---

## 4. Metric / Triangle Inequality Check with Bosphorus Crossing Penalty ($P = 150$)

Let each point $u$ have coordinates $(x_u, y_u)$ and side label $\text{side}(u) \in \{\text{West}, \text{East}\}$ (split at $x = 500$). Let $d_E(u, v)$ 
denote the standard Euclidean distance between $u$ and $v$, which satisfies the triangle inequality:
$$d_E(a, c) \le d_E(a, b) + d_E(b, c) \quad \forall a, b, c.$$

Define the penalized distance for $P = 150 > 0$:
$$d_P(u, v) = d_E(u, v) + P \cdot \mathbb{I}[\text{side}(u) \neq \text{side}(v)],$$
where $\mathbb{I}[\cdot] = 1$ if the condition holds and $0$ otherwise.

We check the triangle inequality $d_P(a, c) \le d_P(a, b) + d_P(b, c)$ for any three points $a, b, c$:

* **Case 1: $\text{side}(a) = \text{side}(c)$ (same side).** Then $\mathbb{I}[\text{side}(a) \neq \text{side}(c)] = 0$, so $d_P(a, c) = d_E(a, c)$. Meanwhile,
* $\mathbb{I}[\text{side}(a) \neq \text{side}(b)] + \mathbb{I}[\text{side}(b) \neq \text{side}(c)] \ge 0$ and $P > 0$.
* Combining with $d_E(a, c) \le d_E(a, b) + d_E(b, c)$ gives:
  $$d_P(a, c) = d_E(a, c) \le d_E(a, b) + d_E(b, c) \le d_P(a, b) + d_P(b, c).$$
* **Case 2: $\text{side}(a) \neq \text{side}(c)$ (opposite sides).** Then $\mathbb{I}[\text{side}(a) \neq \text{side}(c)] = 1$. For any intermediate
* point $b$, either $\text{side}(b) \neq \text{side}(a)$ or $\text{side}(b) \neq \text{side}(c)$ (or both),
*  so $\mathbb{I}[\text{side}(a) \neq \text{side}(b)] + \mathbb{I}[\text{side}(b) \neq \text{side}(c)] \ge 1$. Since $P > 0$ and
*   $d_E(a, c) \le d_E(a, b) + d_E(b, c)$, it follows that:
  $$d_P(a, c) = d_E(a, c) + P \le d_E(a, b) + d_E(b, c) + P\Big(\mathbb{I}[\text{side}(a) \neq \text{side}(b)] +
 \mathbb{I}[\text{side}(b) \neq \text{side}(c)]\Big) = d_P(a, b) + d_P(b, c).$$

*(Note: If a route/path is not restricted to straight segments and instead must physically cross the Bosphorus line $x = 500$, any path from West to 
East must still cross $x = 500$ at least once, so the penalty term cannot be bypassed on a direct crossing.)* Thus, $d_P$ preserves the triangle inequality.

---

## 5. Bonus: Approximation Algorithms for CVRP

Classical approximation algorithms for metric CVRP (such as **iterated tour partitioning** / Haimovich–Rinnooy Kan style tour-splitting schemes) begin 
by computing an $\alpha$-approximate Traveling Salesperson tour over the customers (for example, using Christofides/Serdyukov or metric TSP approximations) and 
then partition that tour into capacity-feasible segments of total demand at most $Q$, connecting each segment back to the depot. Because each resulting route's 
detour to and from the depot is bounded in terms of customer-depot distances and the tour length itself is within $\alpha \cdot \text{OPT}_{\text{TSP}}$, the 
resulting CVRP solution achieves a provable approximation guarantee tied to $\alpha$ (and vehicle/capacity parameters such as $Q$ or fixed $K$), showing how TSP 
approximation bounds carry over into structured CVRP heuristics.
