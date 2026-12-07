
from collections import defaultdict, deque
from heapq import heappop, heappush
from itertools import count
from typing import Callable


def analyze_dependency_graph(
    node_ids: set[str],
    adjacency: dict[str, set[str]],
    priority_key: Callable,
) -> dict:
    """
    Analyze a directed dependency graph.

    Edge direction:
        prerequisite -> dependent

    Returns:
        ordered_ids: nodes with a valid topological position
        cyclic_ids: nodes actually belonging to a cycle
        blocked_ids: downstream nodes blocked by a cycle

    Uses iterative Kosaraju SCC detection and heap-based
    Kahn topological sorting to avoid recursion-depth and
    repeated-list-sorting problems on large graphs.
    """
    if not node_ids:
        return {
            "ordered_ids": [],
            "cyclic_ids": [],
            "blocked_ids": [],
        }

    # Restrict all graph operations to known nodes.
    graph = {
        node: set(adjacency.get(node, set())) & node_ids
        for node in node_ids
    }

    reverse_graph = {
        node: set()
        for node in node_ids
    }

    for source, dependents in graph.items():
        for dependent in dependents:
            reverse_graph[dependent].add(source)

    # First Kosaraju pass: compute DFS finishing order.
    visited = set()
    finishing_order = []

    for root in sorted(node_ids, key=priority_key):
        if root in visited:
            continue

        visited.add(root)
        stack = [(root, iter(graph[root]))]

        while stack:
            node, neighbors = stack[-1]

            try:
                neighbor = next(neighbors)
            except StopIteration:
                finishing_order.append(node)
                stack.pop()
                continue

            if neighbor not in visited:
                visited.add(neighbor)
                stack.append((neighbor, iter(graph[neighbor])))

    # Second pass on the reversed graph: identify SCCs.
    assigned = set()
    cyclic_ids = set()

    for root in reversed(finishing_order):
        if root in assigned:
            continue

        component = []
        stack = [root]
        assigned.add(root)

        while stack:
            node = stack.pop()
            component.append(node)

            for neighbor in reverse_graph[node]:
                if neighbor not in assigned:
                    assigned.add(neighbor)
                    stack.append(neighbor)

        if len(component) > 1:
            cyclic_ids.update(component)
        elif root in graph[root]:
            cyclic_ids.add(root)

    # Descendants of cyclic nodes are blocked until the cycle
    # is resolved. The cycle members themselves remain separate.
    blocked_ids = set()
    queue = deque(cyclic_ids)

    while queue:
        current = queue.popleft()

        for dependent in graph[current]:
            if dependent in cyclic_ids or dependent in blocked_ids:
                continue

            blocked_ids.add(dependent)
            queue.append(dependent)

    eligible_ids = node_ids - cyclic_ids - blocked_ids

    # Kahn topological sort using a min-heap.
    indegree = {
        node: 0
        for node in eligible_ids
    }

    for source in eligible_ids:
        for dependent in graph[source]:
            if dependent in eligible_ids:
                indegree[dependent] += 1

    sequence = count()
    ready = []

    for node, degree in indegree.items():
        if degree == 0:
            heappush(
                ready,
                (priority_key(node), next(sequence), node),
            )

    ordered_ids = []

    while ready:
        _, _, current = heappop(ready)
        ordered_ids.append(current)

        for dependent in graph[current]:
            if dependent not in eligible_ids:
                continue

            indegree[dependent] -= 1

            if indegree[dependent] == 0:
                heappush(
                    ready,
                    (
                        priority_key(dependent),
                        next(sequence),
                        dependent,
                    ),
                )

    # Defensive consistency check: every eligible node must
    # receive a topological position.
    if len(ordered_ids) != len(eligible_ids):
        raise RuntimeError(
            "Dependency graph analysis produced an incomplete "
            "topological ordering."
        )

    return {
        "ordered_ids": ordered_ids,
        "cyclic_ids": sorted(cyclic_ids),
        "blocked_ids": sorted(blocked_ids),
    }
