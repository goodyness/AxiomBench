"""Graph Solver for AxiomBench.

Uses primary NetworkX algorithms per task type.
Implements Requirement 6.4.
"""

from __future__ import annotations

from typing import Any

import networkx as nx

from axiombench.generators.base import InternalStructure
from axiombench.generators.graph_generator import GraphStructure
from axiombench.solvers.base import BaseSolver


class GraphSolver(BaseSolver):
    """Solves graph reasoning tasks using primary NetworkX algorithms."""

    def solve(self, structure: InternalStructure) -> Any:
        """Compute the answer for a GraphStructure.

        Returns:
            - shortest_path: list of nodes (the shortest path)
            - topological_ordering: list of nodes in topological order
            - cycle_detection: True if cycle exists, False otherwise
            - connected_components: int count of connected components

        Raises:
            TypeError: If structure is not a GraphStructure.
            ValueError: If task_type is unknown.
        """
        if not isinstance(structure, GraphStructure):
            raise TypeError(f"Expected GraphStructure, got {type(structure).__name__}")

        task_type = structure.task_type
        graph = structure.graph
        params = structure.params

        if task_type == "shortest_path":
            source = params["source"]
            target = params["target"]
            return nx.shortest_path(graph, source=source, target=target)

        elif task_type == "topological_ordering":
            return list(nx.topological_sort(graph))

        elif task_type == "cycle_detection":
            try:
                nx.find_cycle(graph)
                return True
            except nx.NetworkXNoCycle:
                return False

        elif task_type == "connected_components":
            return nx.number_connected_components(graph)

        else:
            raise ValueError(f"Unknown task_type: {task_type!r}")
