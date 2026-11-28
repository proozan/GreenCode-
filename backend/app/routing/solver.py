from ortools.constraint_solver import pywrapcp, routing_enums_pb2


def solve_optimal_stop_order(
    distances_m: list[list[int]],
    fill_levels: list[int],
) -> list[int]:
    """
    Solve open-ended TSP starting at node 0 (start_location) and visiting all N containers (nodes 1..N).
    Minimizes driving distance while prioritizing critical containers (fill_level == 5) earlier in the tour.

    Returns ordered 0-based indices into `fill_levels` (0..N-1).
    """
    num_stops = len(fill_levels)
    if num_stops == 0:
        return []
    if num_stops == 1:
        return [0]

    # Node 0 = start_location, Nodes 1..num_stops = containers, Node num_stops + 1 = free dummy end sink
    sink_node = num_stops + 1
    total_nodes = num_stops + 2

    manager = pywrapcp.RoutingIndexManager(total_nodes, 1, [0], [sink_node])
    routing = pywrapcp.RoutingModel(manager)

    def distance_callback(from_index: int, to_index: int) -> int:
        from_node = manager.IndexToNode(from_index)
        to_node = manager.IndexToNode(to_index)
        if from_node == sink_node or to_node == sink_node:
            return 0
        return int(distances_m[from_node][to_node])

    transit_cb_idx = routing.RegisterTransitCallback(distance_callback)
    routing.SetArcCostEvaluatorOfAllVehicles(transit_cb_idx)

    max_possible_distance = max(
        100_000,
        sum(max(row) for row in distances_m if row) + 10_000,
    )
    routing.AddDimension(
        transit_cb_idx,
        0,
        max_possible_distance,
        True,
        "Distance",
    )
    distance_dim = routing.GetDimensionOrDie("Distance")

    # Kritik (fill_level == 5) konteynerlerin rotanın daha erken duraklarında toplanması için öncelik cezası
    for i, level in enumerate(fill_levels):
        if level >= 5:
            node_idx = manager.NodeToIndex(i + 1)
            distance_dim.SetCumulVarSoftUpperBound(node_idx, 0, 2)

    search_params = pywrapcp.DefaultRoutingSearchParameters()
    search_params.first_solution_strategy = (
        routing_enums_pb2.FirstSolutionStrategy.PATH_CHEAPEST_ARC
    )
    search_params.local_search_metaheuristic = (
        routing_enums_pb2.LocalSearchMetaheuristic.GREEDY_DESCENT
    )

    solution = routing.SolveWithParameters(search_params)
    if solution is None:
        return list(range(num_stops))

    ordered_indices: list[int] = []
    index = routing.Start(0)
    while not routing.IsEnd(index):
        node = manager.IndexToNode(index)
        if 1 <= node <= num_stops:
            ordered_indices.append(node - 1)
        index = solution.Value(routing.NextVar(index))

    return ordered_indices
