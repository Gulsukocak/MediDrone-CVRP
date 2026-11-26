
import random
import math
import csv
from pathlib import Path


# ==================================================
# 1. PROJECT PARAMETERS
# ==================================================

SEED = 9762

NUM_CLINICS = 100
VEHICLE_CAPACITY = 100

RANDOM_CLINIC_RATIO = 0.20
CLINICS_PER_CLUSTER = 16
CLUSTER_SPREAD = 45

MIN_DEMAND = 1
MAX_DEMAND = 30

BOSPHORUS_X = 500
COORDINATE_MIN = 0
COORDINATE_MAX = 999

# Three clusters on the European side
# Two clusters on the Asian side
CLUSTER_CENTERS = [
    (150, 200),
    (300, 350),
    (200, 750),
    (700, 250),
    (800, 700)
]

OUTPUT_FILENAME = "medidrone_instance.csv"


# Dedicated random number generator
rng = random.Random(SEED)


# ==================================================
# 2. VALIDATE PROJECT PARAMETERS
# ==================================================

NUM_CLUSTERS = len(CLUSTER_CENTERS)
NUM_RANDOM_CLINICS = int(NUM_CLINICS * RANDOM_CLINIC_RATIO)
NUM_CLUSTER_CLINICS = NUM_CLUSTERS * CLINICS_PER_CLUSTER

if NUM_CLINICS <= 0:
    raise ValueError("Number of clinics must be positive.")

if VEHICLE_CAPACITY <= 0:
    raise ValueError("Vehicle capacity must be positive.")

if not 4 <= NUM_CLUSTERS <= 6:
    raise ValueError("The number of clusters must be between 4 and 6.")

if CLINICS_PER_CLUSTER <= 0:
    raise ValueError("Clinics per cluster must be positive.")

if CLUSTER_SPREAD <= 0:
    raise ValueError("Cluster spread must be positive.")

if not 0 < RANDOM_CLINIC_RATIO < 1:
    raise ValueError("Random clinic ratio must be between 0 and 1.")

if NUM_CLUSTER_CLINICS + NUM_RANDOM_CLINICS != NUM_CLINICS:
    raise ValueError(
        "Cluster clinics and random clinics must add up to NUM_CLINICS."
    )

if MIN_DEMAND <= 0 or MAX_DEMAND < MIN_DEMAND:
    raise ValueError("Invalid demand range.")

for center_x, center_y in CLUSTER_CENTERS:
    if not (
        COORDINATE_MIN <= center_x <= COORDINATE_MAX
        and COORDINATE_MIN <= center_y <= COORDINATE_MAX
    ):
        raise ValueError("Cluster center is outside the coordinate boundaries.")


# ==================================================
# 3. GENERATE CLUSTERED CLINICS
# ==================================================

def generate_cluster(center_x, center_y, count):
    clinics = []

    for _ in range(count):
        x = rng.gauss(center_x, CLUSTER_SPREAD)
        y = rng.gauss(center_y, CLUSTER_SPREAD)

        # Keep clinics on their designated side of the Bosphorus
        if center_x < BOSPHORUS_X:
            x = max(
                COORDINATE_MIN,
                min(BOSPHORUS_X - 0.01, x)
            )
        else:
            x = max(
                BOSPHORUS_X,
                min(COORDINATE_MAX, x)
            )

        y = max(
            COORDINATE_MIN,
            min(COORDINATE_MAX, y)
        )

        clinics.append((round(x, 2), round(y, 2)))

    return clinics


clinics = []

for center_x, center_y in CLUSTER_CENTERS:
    clinics.extend(
        generate_cluster(
            center_x,
            center_y,
            CLINICS_PER_CLUSTER
        )
    )


# ==================================================
# 4. GENERATE RANDOM CLINICS
# ==================================================

for _ in range(NUM_RANDOM_CLINICS):
    x = rng.uniform(COORDINATE_MIN, COORDINATE_MAX)
    y = rng.uniform(COORDINATE_MIN, COORDINATE_MAX)

    clinics.append((round(x, 2), round(y, 2)))


# ==================================================
# 5. GENERATE CLINIC DEMANDS
# ==================================================

demands = [
    rng.randint(MIN_DEMAND, MAX_DEMAND)
    for _ in range(NUM_CLINICS)
]


# ==================================================
# 6. VALIDATE GENERATED DATA
# ==================================================

if len(clinics) != NUM_CLINICS:
    raise ValueError("Generated clinic count does not match NUM_CLINICS.")

if len(demands) != NUM_CLINICS:
    raise ValueError("Generated demand count does not match NUM_CLINICS.")

for (x, y), demand in zip(clinics, demands):
    if not (
        COORDINATE_MIN <= x <= COORDINATE_MAX
        and COORDINATE_MIN <= y <= COORDINATE_MAX
    ):
        raise ValueError("Generated clinic has invalid coordinates.")

    if not MIN_DEMAND <= demand <= MAX_DEMAND:
        raise ValueError("Generated clinic has invalid demand.")


# ==================================================
# 7. CALCULATE VEHICLE COUNT
# ==================================================

total_demand = sum(demands)

num_vehicles = (
    math.ceil(total_demand / VEHICLE_CAPACITY) + 1
)


# ==================================================
# 8. CLASSIFY CLINIC LOCATIONS
# ==================================================

europe_count = sum(
    1 for x, y in clinics
    if x < BOSPHORUS_X
)

asia_count = NUM_CLINICS - europe_count


# ==================================================
# 9. SAVE DATASET
# ==================================================

project_root = Path(__file__).resolve().parent.parent
data_folder = project_root / "data"

data_folder.mkdir(parents=True, exist_ok=True)

file_path = data_folder / OUTPUT_FILENAME

with open(file_path, "w", newline="", encoding="utf-8") as file:
    writer = csv.writer(file)

    writer.writerow([
        "clinic_id",
        "x",
        "y",
        "demand",
        "side"
    ])

    for clinic_id, ((x, y), demand) in enumerate(
        zip(clinics, demands),
        start=1
    ):
        side = "Europe" if x < BOSPHORUS_X else "Asia"

        writer.writerow([
            clinic_id,
            x,
            y,
            demand,
            side
        ])


# ==================================================
# 10. DISPLAY GENERATION SUMMARY
# ==================================================

print("\n========== MEDIDRONE INSTANCE ==========")

print(f"Random seed: {SEED}")
print(f"Number of clusters: {NUM_CLUSTERS}")
print(f"Clinics per cluster: {CLINICS_PER_CLUSTER}")
print(f"Cluster clinics: {NUM_CLUSTER_CLINICS}")
print(f"Random clinics: {NUM_RANDOM_CLINICS}")

print("----------------------------------------")

print(f"Total clinics: {len(clinics)}")
print(f"European clinics: {europe_count}")
print(f"Asian clinics: {asia_count}")

print("----------------------------------------")

print(f"Total demand: {total_demand}")
print(f"Demand range: {MIN_DEMAND}-{MAX_DEMAND}")
print(f"Vehicle capacity: {VEHICLE_CAPACITY}")
print(f"Calculated vehicle limit (K): {num_vehicles}")

print("----------------------------------------")

print(f"Dataset saved to: {file_path}")
print("Data validation: PASSED")
print("========================================")
