
import math
import csv
from pathlib import Path


# Project parameters
PENALTY = 150
BOSPHORUS_X = 500
DEPOT = (500, 500)


def calculate_distance(point1, point2):
    # Calculate Euclidean distance
    dx = point1[0] - point2[0]
    dy = point1[1] - point2[1]
    distance = math.hypot(dx, dy)

    # Add penalty if points are on different sides
    point1_is_europe = point1[0] < BOSPHORUS_X
    point2_is_europe = point2[0] < BOSPHORUS_X

    if point1_is_europe != point2_is_europe:
        distance += PENALTY

    return distance


def create_distance_matrix(clinics, depot):
    locations = [depot] + clinics
    num_locations = len(locations)

    distance_matrix = [
        [0.0] * num_locations
        for _ in range(num_locations)
    ]

    # Calculate each pair only once
    for i in range(num_locations):
        for j in range(i + 1, num_locations):
            distance = calculate_distance(
                locations[i],
                locations[j]
            )

            distance_matrix[i][j] = distance
            distance_matrix[j][i] = distance

    return distance_matrix


if __name__ == "__main__":
    project_root = Path(__file__).resolve().parent.parent
    data_folder = project_root / "data"

    input_path = data_folder / "medidrone_instance.csv"
    output_path = data_folder / "distance_matrix.csv"

    # Read clinic coordinates
    clinics = []

    with open(input_path, "r", encoding="utf-8") as file:
        reader = csv.DictReader(file)

        for row in reader:
            x = float(row["x"])
            y = float(row["y"])

            if not (
                math.isfinite(x)
                and math.isfinite(y)
                and 0 <= x <= 999
                and 0 <= y <= 999
            ):
                raise ValueError("Invalid clinic coordinates.")

            clinics.append((x, y))

    if not clinics:
        raise ValueError("No clinic data found.")

    # Create distance matrix
    distance_matrix = create_distance_matrix(clinics, DEPOT)

    # Validate matrix
    num_locations = len(distance_matrix)

    if any(len(row) != num_locations for row in distance_matrix):
        raise ValueError("Distance matrix must be square.")

    if any(
        not math.isfinite(distance) or distance < 0
        for row in distance_matrix
        for distance in row
    ):
        raise ValueError("Invalid distance value in matrix.")

    if any(
        not math.isclose(distance_matrix[i][i], 0.0)
        for i in range(num_locations)
    ):
        raise ValueError("Matrix diagonal must contain zeros.")

    # Save distance matrix
    with open(output_path, "w", newline="", encoding="utf-8") as file:
        writer = csv.writer(file)
        writer.writerows(distance_matrix)

    print("\n========== DISTANCE MATRIX ==========")
    print("Number of clinics:", len(clinics))
    print("Depot:", DEPOT)
    print("Bosphorus penalty:", PENALTY)
    print("Number of locations:", num_locations)
    print("Matrix size:", num_locations, "x", num_locations)
    print("Matrix validation: PASSED")
    print("Distance matrix saved to:", output_path)
    print("=====================================")
