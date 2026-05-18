"""Graph Verifier for AxiomBench.

Uses alternative algorithms per task type to independently verify solver answers.
Implements Requirement 6.5.
"""

from __future__ import annotations

from collections import deque
from typing import Any

import networkx as nx

from axiombench.generators.base import InternalStructure
from axiombench.generators.graph_generator import GraphStructure
from axiombench.verifiers.base import BaseVerifier


class GraphVerifier(BaseVerifier):
    """Verifies graph solver answers using alternative algorithms."""

    def verify(self, structure: InternalStructure, solver_answer: Any) -> bool:
        """Independently verify the solver's answer.

        Returns:
            True if the verifier's result agrees with solver_answer, False otherwise.
        """
        if not isinstance(structure, GraphStructure):
            return False

        try:
            task_type = structure.task_type
            graph = structure.graph
            params = structure.params

            if task_type == "shortest_path":
                return self._verify_shortest_path(graph, params, solver_answer)
            elif task_type == "topological_ordering":
                return self._verify_topological_ordering(graph, solver_answer)
            elif task_type == "cycle_detection":
                return self._verify_cycle_detection(graph, solver_answer)
            elif task_type == "connected_components":
                return self._verify_connected_components(graph, solver_answer)
            else:
                return False
        except Exception:
            return False

    # ------------------------------------------------------------------
    # Per-task-type verifiers
    # ------------------------------------------------------------------

    def _verify_shortest_path(
        self, graph: nx.Graph, params: dict, solver_path: list
    ) -> bool:
        """Verify using nx.all_simple_paths: confirm no shorter path exists."""
        source = params["source"]
        target = params["target"]
        solver_length = len(solver_path) - 1  # number of edges

        # Check all simple paths and confirm none is shorter
        for path in nx.all_simple_paths(graph, source=source, target=target):
            if len(path) - 1 < solver_length:
                return False  # found a shorter path — solver is wrong

        # Also verify the solver's path is actually a valid path in the graph
        if len(solver_path) == 0:
            return False
        if solver_path[0] != source or solver_path[-1] != target:
            return False
        for i in range(len(solver_path) - 1):
            if not graph.has_edge(solver_path[i], solver_path[i + 1]):
                return False

        return True

    def _verify_topological_ordering(
        self, graph: nx.DiGraph, ordering: list
    ) -> bool:
        """Verify by checking every edge (u, v): u must appear before v."""
        if set(ordering) != set(graph.nodes()):
            return False

        position = {node: i for i, node in enumerate(ordering)}
        for u, v in graph.edges():
            if position[u] >= position[v]:
                return False
        return True

    def _verify_cycle_detection(
        self, graph: nx.DiGraph, solver_answer: bool
    ) -> bool:
        """Verify using DFS traversal to detect back edges."""
        has_cycle = self._dfs_has_cycle(graph)
        return has_cycle == solver_answer

    def _dfs_has_cycle(self, graph: nx.DiGraph) -> bool:
        """DFS-based cycle detection using coloring (white/gray/black)."""
        WHITE, GRAY, BLACK = 0, 1, 2
        color = {node: WHITE for node in graph.nodes()}

        def dfs(node: Any) -> bool:
            color[node] = GRAY
            for neighbor in graph.successors(node):
                if color[neighbor] == GRAY:
                    return True  # back edge found — cycle exists
                if color[neighbor] == WHITE:
                    if dfs(neighbor):
                        return True
            color[node] = BLACK
            return False

        for node in graph.nodes():
            if color[node] == WHITE:
                if dfs(node):
                    return True
        return False

    def _verify_connected_components(
        self, graph: nx.Graph, solver_count: int
    ) -> bool:
        """Verify using BFS flood-fill count."""
        verifier_count = self._bfs_component_count(graph)
        return verifier_count == solver_count

    def _bfs_component_count(self, graph: nx.Graph) -> int:
        """Count connected components via BFS flood-fill."""
        visited = set()
        count = 0

        for start in graph.nodes():
            if start not in visited:
                count += 1
                queue = deque([start])
                visited.add(start)
                while queue:
                    node = queue.popleft()
                    for neighbor in graph.neighbors(node):
                        if neighbor not in visited:
                            visited.add(neighbor)
                            queue.append(neighbor)

        return count
