def initialize_routes(num_clinics):
    routes = []

    for clinic in range(1, num_clinics + 1):
        routes.append([0, clinic, 0])

    return routes

def calculate_saving(i, j, distance_matrix):
    saving = (
        distance_matrix[0][i]
        + distance_matrix[0][j]
        - distance_matrix[i][j]
    )

    return saving

def calculate_all_savings(distance_matrix, num_clinics):
    savings = []

    for i in range(1, num_clinics + 1):
        for j in range(i + 1, num_clinics + 1):
            saving = calculate_saving(i, j, distance_matrix)
            savings.append((saving, i, j))

    savings.sort(reverse=True)

    return savings

def check_capacity(route, demands, capacity):
    total_demand = sum(demands[clinic] for clinic in route if clinic != 0)

    return total_demand <= capacity

def find_route(routes, clinic):
    for route in routes:
        if clinic in route:
            return route

    return None

def merge_routes(routes, i, j, demands, capacity):
    route_i = find_route(routes, i)
    route_j = find_route(routes, j)

    if route_i is None or route_j is None or route_i == route_j:
        return routes

    if i not in (route_i[1], route_i[-2]):
        return routes

    if j not in (route_j[1], route_j[-2]):
        return routes

    # Keep the original routes for removal
    original_i = route_i
    original_j = route_j

    if route_i[1] == i:
        route_i = route_i[::-1]

    if route_j[-2] == j:
        route_j = route_j[::-1]

    merged_route = route_i[:-1] + route_j[1:]

    if not check_capacity(merged_route, demands, capacity):
        return routes

    routes.remove(original_i)
    routes.remove(original_j)
    routes.append(merged_route)

    return routes

def clarke_wright(distance_matrix, demands, capacity):
    num_clinics = len(demands) - 1

    routes = initialize_routes(num_clinics)
    savings = calculate_all_savings(distance_matrix, num_clinics)

    for saving, i, j in savings:
        routes = merge_routes(routes, i, j, demands, capacity)

    return routes

if __name__ == "__main__":

    distance_matrix = [
        [0, 100, 120, 90],
        [100, 0, 50, 80],
        [120, 50, 0, 60],
        [90, 80, 60, 0]
    ]

    demands = [0, 20, 30, 40]
    capacity = 100

    routes = clarke_wright(distance_matrix, demands, capacity)

    print("Final routes:", routes)
