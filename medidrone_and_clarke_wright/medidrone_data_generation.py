import random
import math

random.seed(9762)

# Project parameters
NUM_CLINICS = 100
DEPOT = (500, 500)
VEHICLE_CAPACITY = 100
PENALTY = 150

CLUSTER_COUNT = 5
CLINICS_PER_CLUSTER = 16
RANDOM_CLINICS = 20
CLUSTER_SPREAD = 45

def generate_cluster(center_x, center_y, count):
    clinics = []

    for _ in range(count):
        x = random.gauss(center_x, CLUSTER_SPREAD)
        y = random.gauss(center_y, CLUSTER_SPREAD)

        if center_x < 500:
            x = max(0, min(499.99, x))
        else:
            x = max(500, min(999, x))

        y = max(0, min(999, y))

        clinics.append((round(x, 2), round(y, 2)))

    return clinics

# Cluster centers: 3 on the European side, 2 on the Asian side
cluster_centers = [
    (150, 200),
    (300, 350),
    (200, 750),
    (700, 250),
    (800, 700)
]

clinics = []

for center_x, center_y in cluster_centers:
    clinics.extend(
        generate_cluster(center_x, center_y, CLINICS_PER_CLUSTER)
    )

print("Cluster clinics:", len(clinics))

# Generate 20 random clinics
for _ in range(RANDOM_CLINICS):
    x = random.uniform(0, 999)
    y = random.uniform(0, 999)

    clinics.append((round(x, 2), round(y, 2)))

print("Total clinics:", len(clinics))

# Generate random demands
demands = []

for _ in range(NUM_CLINICS):
    demand = random.randint(1, 30)
    demands.append(demand)

print("Total demand:", sum(demands))
print("Number of demands:", len(demands))

# Calculate number of vehicles
K = math.ceil(sum(demands) / VEHICLE_CAPACITY) + 1

print("Number of vehicles:", K)
