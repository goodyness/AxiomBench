"""Unit tests for GraphSolver and GraphVerifier.

Covers:
- Shortest path: solver returns correct path; verifier returns True
- Topological ordering: solver returns valid ordering; verifier returns True
- Cycle detection: solver returns True for cyclic graph; verifier agrees
- Cycle detection: solver returns False for DAG; verifier agrees
- Connected components: solver returns correct count; verifier returns True
- Verifier returns False when given wrong answer
- Solver and Verifier agree on GraphGenerator output
"""

from __future__ import annotations

import networkx as nx
import pytest

from axiombench.generators.graph_generator import GraphGenerator, GraphStructure
from axiombench.solvers.graph_solver import GraphSolver
from axiombench.verifiers.graph_verifier import GraphVerifier

generator = GraphGenerator()
solver = GraphSolver()
verifier = GraphVerifier()

TASK_TYPES = ["shortest_path", "topological_ordering", "cycle_detection", "connected_components"]


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def make_structure(task_type: str, seed: int = 0) -> GraphStructure:
    return generator.generate_structure(task_type=task_type, seed=seed)


def make_shortest_path_structure() -> GraphStructure:
    """Known graph: 0-1-2-3, shortest path from 0 to 3 is [0,1,2,3]."""
    g = nx.Graph()
    g.add_edges_from([(0, 1), (1, 2), (2, 3)])
    return GraphStructure(task_type="shortest_path", graph=g, params={"source": 0, "target": 3})


def make_dag_structure() -> GraphStructure:
    """Known DAG: 0->1->2->3."""
    g = nx.DiGraph()
    g.add_edges_from([(0, 1), (1, 2), (2, 3)])
    return GraphStructure(task_type="topological_ordering", graph=g, params={})


def make_cyclic_structure() -> GraphStructure:
    """Known cyclic graph: 0->1->2->0."""
    g = nx.DiGraph()
    g.add_edges_from([(0, 1), (1, 2), (2, 0)])
    return GraphStructure(task_type="cycle_detection", graph=g, params={})


def make_acyclic_structure() -> GraphStructure:
    """Known acyclic directed graph: 0->1, 0->2."""
    g = nx.DiGraph()
    g.add_edges_from([(0, 1), (0, 2)])
    return GraphStructure(task_type="cycle_detection", graph=g, params={})


def make_components_structure() -> GraphStructure:
    """Known graph with 2 components: {0,1,2} and {3,4}."""
    g = nx.Graph()
    g.add_edges_from([(0, 1), (1, 2), (3, 4)])
    return GraphStructure(task_type="connected_components", graph=g, params={})


# ---------------------------------------------------------------------------
# Shortest path
# ---------------------------------------------------------------------------

class TestShortestPath:
    def test_solver_returns_correct_path(self):
        structure = make_shortest_path_structure()
        result = solver.solve(structure)
        assert result == [0, 1, 2, 3]

    def test_solver_returns_list(self):
        structure = make_structure("shortest_path", seed=0)
        result = solver.solve(structure)
        assert isinstance(result, list)

    def test_verifier_true_for_correct_path(self):
        structure = make_shortest_path_structure()
        result = solver.solve(structure)
        assert verifier.verify(structure, result) is True

    def test_verifier_false_for_wrong_path(self):
        structure = make_shortest_path_structure()
        # Wrong path: skips node 1
        wrong_path = [0, 2, 3]
        assert verifier.verify(structure, wrong_path) is False

    def test_solver_verifier_agree(self):
        for seed in range(10):
            structure = make_structure("shortest_path", seed=seed)
            result = solver.solve(structure)
            assert verifier.verify(structure, result) is True, (
                f"Disagreement for seed={seed}"
            )


# ---------------------------------------------------------------------------
# Topological ordering
# ---------------------------------------------------------------------------

class TestTopologicalOrdering:
    def test_solver_returns_valid_ordering(self):
        structure = make_dag_structure()
        result = solver.solve(structure)
        assert isinstance(result, list)
        assert len(result) == 4

    def test_solver_ordering_respects_edges(self):
        structure = make_dag_structure()
        result = solver.solve(structure)
        pos = {node: i for i, node in enumerate(result)}
        for u, v in structure.graph.edges():
            assert pos[u] < pos[v], f"Edge ({u},{v}) violated in ordering {result}"

    def test_verifier_true_for_valid_ordering(self):
        structure = make_dag_structure()
        result = solver.solve(structure)
        assert verifier.verify(structure, result) is True

    def test_verifier_false_for_invalid_ordering(self):
        structure = make_dag_structure()
        # Reverse the correct ordering — violates all edges
        wrong_ordering = [3, 2, 1, 0]
        assert verifier.verify(structure, wrong_ordering) is False

    def test_solver_verifier_agree(self):
        for seed in range(10):
            structure = make_structure("topological_ordering", seed=seed)
            result = solver.solve(structure)
            assert verifier.verify(structure, result) is True, (
                f"Disagreement for seed={seed}"
            )


# ---------------------------------------------------------------------------
# Cycle detection
# ---------------------------------------------------------------------------

class TestCycleDetection:
    def test_solver_returns_true_for_cyclic_graph(self):
        structure = make_cyclic_structure()
        result = solver.solve(structure)
        assert result is True

    def test_solver_returns_false_for_acyclic_graph(self):
        structure = make_acyclic_structure()
        result = solver.solve(structure)
        assert result is False

    def test_verifier_true_for_cyclic_graph(self):
        structure = make_cyclic_structure()
        result = solver.solve(structure)
        assert verifier.verify(structure, result) is True

    def test_verifier_true_for_acyclic_graph(self):
        structure = make_acyclic_structure()
        result = solver.solve(structure)
        assert verifier.verify(structure, result) is True

    def test_verifier_false_when_answer_is_wrong(self):
        structure = make_cyclic_structure()
        # Solver says True (cycle exists), but we pass False
        assert verifier.verify(structure, False) is False

    def test_solver_verifier_agree(self):
        for seed in range(10):
            structure = make_structure("cycle_detection", seed=seed)
            result = solver.solve(structure)
            assert verifier.verify(structure, result) is True, (
                f"Disagreement for seed={seed}"
            )


# ---------------------------------------------------------------------------
# Connected components
# ---------------------------------------------------------------------------

class TestConnectedComponents:
    def test_solver_returns_correct_count(self):
        structure = make_components_structure()
        result = solver.solve(structure)
        assert result == 2

    def test_solver_returns_int(self):
        structure = make_structure("connected_components", seed=0)
        result = solver.solve(structure)
        assert isinstance(result, int)

    def test_verifier_true_for_correct_count(self):
        structure = make_components_structure()
        result = solver.solve(structure)
        assert verifier.verify(structure, result) is True

    def test_verifier_false_for_wrong_count(self):
        structure = make_components_structure()
        assert verifier.verify(structure, 99) is False

    def test_solver_verifier_agree(self):
        for seed in range(10):
            structure = make_structure("connected_components", seed=seed)
            result = solver.solve(structure)
            assert verifier.verify(structure, result) is True, (
                f"Disagreement for seed={seed}"
            )


# ---------------------------------------------------------------------------
# Solver and Verifier agree on all task types from generator
# ---------------------------------------------------------------------------

class TestSolverVerifierAgreementAllTypes:
    def test_agree_on_all_task_types(self):
        for task_type in TASK_TYPES:
            for seed in range(5):
                structure = make_structure(task_type, seed=seed)
                result = solver.solve(structure)
                assert verifier.verify(structure, result) is True, (
                    f"Disagreement for task_type={task_type!r}, seed={seed}"
                )
