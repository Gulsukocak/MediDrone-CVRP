
import csv
from pathlib import Path
import matplotlib.pyplot as plt


# ==================================================
# PROJECT PARAMETERS
# ==================================================

DEPOT = (500, 500)
BOSPHORUS_X = 500

INPUT_DATA = "medidrone_instance.csv"
INPUT_ROUTES = "routes.csv"
OUTPUT_PLOT = "medidrone_routes.png"


# ==================================================
# PROJECT FOLDERS
# ==================================================

project_root = Path(__file__).resolve().parent.parent
data_folder = project_root / "data"
results_folder = project_root / "results"
plots_folder = project_root / "plots"

plots_folder.mkdir(parents=True, exist_ok=True)


# ==================================================
# READ CLINIC DATA
# ==================================================

clinics = []

with open(data_folder / INPUT_DATA, "r", encoding="utf-8") as file:
    reader = csv.DictReader(file)

    for row in reader:
        clinics.append((
            float(row["x"]),
            float(row["y"])
        ))

if not clinics:
    raise ValueError("No clinic data found.")

num_clinics = len(clinics)


# ==================================================
# READ SAVED ROUTES
# ==================================================

routes = []

with open(results_folder / INPUT_ROUTES, "r", encoding="utf-8") as file:
    reader = csv.DictReader(file)

    for row in reader:
        route = [
            int(node)
            for node in row["clinic_sequence"].split("-")
        ]
        routes.append(route)

if not routes:
    raise ValueError("No routes found.")


# ==================================================
# VALIDATE ROUTES
# ==================================================

visited_clinics = []

for route in routes:

    # Check route length and depot positions
    if len(route) < 3:
        raise ValueError("Invalid route: route must contain at least one clinic.")

    if route[0] != 0 or route[-1] != 0:
        raise ValueError("Invalid route: every route must start and end at the depot.")

    # Depot must not appear inside a route
    if 0 in route[1:-1]:
        raise ValueError("Invalid route: depot cannot appear inside a route.")

    # Check clinic IDs
    if any(node < 1 or node > num_clinics for node in route[1:-1]):
        raise ValueError("Invalid route: contains an invalid clinic ID.")

    visited_clinics.extend(route[1:-1])


# Check that every clinic is visited exactly once
if len(visited_clinics) != num_clinics:
    raise ValueError("Invalid solution: not every clinic is visited exactly once.")

if len(set(visited_clinics)) != num_clinics:
    raise ValueError("Invalid solution: some clinics are visited more than once.")

if set(visited_clinics) != set(range(1, num_clinics + 1)):
    raise ValueError("Invalid solution: some clinic IDs are missing.")


# ==================================================
# PREPARE LOCATIONS
# ==================================================

locations = [DEPOT] + clinics

europe = [
    point for point in clinics
    if point[0] < BOSPHORUS_X
]

asia = [
    point for point in clinics
    if point[0] >= BOSPHORUS_X
]


# ==================================================
# CREATE ROUTE VISUALIZATION
# ==================================================

fig, ax = plt.subplots(figsize=(13, 10))


# Plot European clinics
ax.scatter(
    [point[0] for point in europe],
    [point[1] for point in europe],
    color="royalblue",
    s=40,
    label="Europe clinics",
    zorder=3
)


# Plot Asian clinics
ax.scatter(
    [point[0] for point in asia],
    [point[1] for point in asia],
    color="darkorange",
    s=40,
    label="Asia clinics",
    zorder=3
)


# Plot depot
ax.scatter(
    DEPOT[0],
    DEPOT[1],
    color="black",
    marker="*",
    s=250,
    label="Depot",
    zorder=5
)


# Draw Clarke-Wright routes
route_colors = plt.cm.tab20.colors

for i, route in enumerate(routes):

    route_x = [locations[node][0] for node in route]
    route_y = [locations[node][1] for node in route]

    ax.plot(
        route_x,
        route_y,
        color=route_colors[i % len(route_colors)],
        linewidth=1.6,
        alpha=0.85,
        label=f"Route {i + 1}",
        zorder=2
    )


# Mark the Bosphorus boundary
ax.axvline(
    x=BOSPHORUS_X,
    color="gray",
    linestyle="--",
    linewidth=1.5,
    alpha=0.7,
    label="Bosphorus boundary"
)


# ==================================================
# FORMAT AND SAVE FIGURE
# ==================================================

ax.set_title(
    "MediDrone Istanbul - Clarke-Wright Routes",
    fontsize=15,
    pad=15
)

ax.set_xlabel("X Coordinate")
ax.set_ylabel("Y Coordinate")

ax.set_xlim(0, 1000)
ax.set_ylim(0, 1000)

ax.set_aspect("equal", adjustable="box")
ax.grid(alpha=0.2)

ax.legend(
    bbox_to_anchor=(1.02, 1),
    loc="upper left",
    fontsize=8
)

fig.tight_layout()

output_path = plots_folder / OUTPUT_PLOT

fig.savefig(
    output_path,
    dpi=300,
    bbox_inches="tight"
)

plt.close(fig)


# ==================================================
# DISPLAY RESULTS
# ==================================================

print("\n========== MEDIDRONE VISUALIZATION ==========")

print("Number of clinics:", num_clinics)
print("European clinics:", len(europe))
print("Asian clinics:", len(asia))
print("Number of routes:", len(routes))

print("----------------------------------------------")

print("Depot validation: PASSED")
print("Clinic ID validation: PASSED")
print("Every clinic visited exactly once: PASSED")
print("Route structure validation: PASSED")

print("----------------------------------------------")

print("Visualization saved to:", output_path)

print("==============================================")
