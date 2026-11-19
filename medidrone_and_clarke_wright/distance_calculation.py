
import math

PENALTY = 150


def calculate_distance(point1, point2):
    # Calculate Euclidean distance
    dx = point1[0] - point2[0]
    dy = point1[1] - point2[1]
    distance = math.hypot(dx, dy)

    # Check whether points are on different sides
    point1_is_europe = point1[0] < 500
    point2_is_europe = point2[0] < 500

    if point1_is_europe != point2_is_europe:
        distance += PENALTY

    return distance

# Test the distance calculatio
if __name__ == "__main__":
    point1 = (200, 300)  # Europe
    point2 = (700, 600)  # Asia

    print("Distance:", calculate_distance(point1, point2))
