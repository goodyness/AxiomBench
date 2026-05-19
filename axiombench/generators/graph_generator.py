"""Graph reasoning task generator.

Generates graph reasoning tasks across four types:
  - shortest_path       (undirected, connected)
  - topological_ordering (directed, DAG)
  - cycle_detection     (directed, no precondition)
  - connected_components (undirected, no precondition)

Generation flow (per Requirement 6.1, 6.2, 6.3, 6.7 and design §4.5):
  1. Select a task_type.
  2. Sample node_count ∈ [4, 20] and edge_count ∈ [3, 40].
  3. Build the NetworkX graph.
  4. Validate preconditions — discard and regenerate (up to 20 attempts) if violated.
  5. Build GraphStructure.
"""

from __future__ import annotations

import random
from dataclasses import dataclass, field
from typing import Any, Literal

import networkx as nx

from axiombench.generators.base import BaseGenerator, InternalStructure

# Supported task types
TASK_TYPES: tuple[str, ...] = (
    "shortest_path",
    "topological_ordering",
    "cycle_detection",
    "connected_components",
)

# Bounds (Requirement 6.1)
NODE_COUNT_MIN = 4
NODE_COUNT_MAX = 20
EDGE_COUNT_MIN = 3
EDGE_COUNT_MAX = 40

# Maximum regeneration attempts before giving up (design §4.5)
MAX_ATTEMPTS = 20


@dataclass
class GraphStructure(InternalStructure):
    """Internal structure for a graph reasoning task."""

    task_type: Literal[
        "shortest_path",
        "topological_ordering",
        "cycle_detection",
        "connected_components",
    ]
    graph: nx.Graph | nx.DiGraph
    params: dict[str, Any] = field(default_factory=dict)


class GraphGenerator(BaseGenerator):
    """Generates graph reasoning benchmark tasks using NetworkX."""

    category = "graph"

    def generate_structure(self, **params) -> GraphStructure:
        """Build a GraphStructure for a randomly selected (or specified) task type.

        Optional keyword params:
            task_type (str): pin the task type for testing
            node_count (int): override random node count [4, 20]
            edge_count (int): override random edge count [3, 40]
            seed (int): random seed for reproducibility
        """
        rng = random.Random(params.get("seed", None))

        task_type: str = params.get("task_type") or rng.choice(TASK_TYPES)

        for attempt in range(MAX_ATTEMPTS):
            # Use a fresh rng_seed per attempt so each attempt is different
            rng_seed = rng.randint(0, 2**31 - 1)

            node_count: int = params.get(
                "node_count", rng.randint(NODE_COUNT_MIN, NODE_COUNT_MAX)
            )
            edge_count: int = params.get(
                "edge_count", rng.randint(EDGE_COUNT_MIN, EDGE_COUNT_MAX)
            )

            # Clamp to valid ranges (defensive)
            node_count = max(NODE_COUNT_MIN, min(NODE_COUNT_MAX, node_count))
            edge_count = max(EDGE_COUNT_MIN, min(EDGE_COUNT_MAX, edge_count))

            structure = self._build_structure(
                task_type, node_count, edge_count, rng_seed, rng
            )
            if structure is not None:
                return structure

        raise RuntimeError(
            f"GraphGenerator: failed to build a valid '{task_type}' graph "
            f"after {MAX_ATTEMPTS} attempts."
        )

    # ------------------------------------------------------------------
    # Private builders — one per task type
    # ------------------------------------------------------------------

    def _build_structure(
        self,
        task_type: str,
        node_count: int,
        edge_count: int,
        rng_seed: int,
        rng: random.Random,
    ) -> GraphStructure | None:
        """Attempt to build a valid GraphStructure; return None if precondition fails."""

        if task_type == "shortest_path":
            return self._build_shortest_path(node_count, edge_count, rng_seed, rng)
        elif task_type == "topological_ordering":
            return self._build_topological_ordering(node_count, edge_count, rng_seed)
        elif task_type == "cycle_detection":
            return self._build_cycle_detection(node_count, edge_count, rng_seed)
        elif task_type == "connected_components":
            return self._build_connected_components(node_count, edge_count, rng_seed)
        else:
            raise ValueError(f"Unknown task_type: {task_type!r}")

    def _build_shortest_path(
        self,
        node_count: int,
        edge_count: int,
        rng_seed: int,
        rng: random.Random,
    ) -> GraphStructure | None:
        """Build an undirected connected graph for shortest-path tasks.

        Precondition: graph must be connected (Requirement 6.2).
        If not connected after initial generation, add random edges until
        connected (up to node_count extra edges).
        """
        graph = nx.gnm_random_graph(node_count, edge_count, seed=rng_seed)

        # Attempt to connect the graph by adding edges between components
        if not nx.is_connected(graph):
            extra_attempts = node_count
            while not nx.is_connected(graph) and extra_attempts > 0:
                components = list(nx.connected_components(graph))
                # Pick two nodes from different components and connect them
                comp_a = rng.choice(components)
                remaining = [c for c in components if c is not comp_a]
                if not remaining:
                    break
                comp_b = rng.choice(remaining)
                u = rng.choice(list(comp_a))
                v = rng.choice(list(comp_b))
                graph.add_edge(u, v)
                extra_attempts -= 1

        # Precondition check (Requirement 6.2)
        if not nx.is_connected(graph):
            return None

        nodes = list(graph.nodes())
        if len(nodes) < 2:
            return None

        # Pick random source and target (different nodes)
        source, target = rng.sample(nodes, 2)

        return GraphStructure(
            task_type="shortest_path",
            graph=graph,
            params={"source": source, "target": target},
        )

    def _build_topological_ordering(
        self,
        node_count: int,
        edge_count: int,
        rng_seed: int,
    ) -> GraphStructure | None:
        """Build a directed acyclic graph for topological-ordering tasks.

        Make it a DAG by keeping only edges (u, v) where u < v.
        Precondition: nx.is_directed_acyclic_graph (Requirement 6.2).
        """
        raw = nx.gnm_random_graph(node_count, edge_count, directed=True, seed=rng_seed)

        # Keep only forward edges (u < v) to guarantee a DAG
        dag = nx.DiGraph()
        dag.add_nodes_from(raw.nodes())
        for u, v in raw.edges():
            if u < v:
                dag.add_edge(u, v)

        # Precondition check (Requirement 6.2)
        if not nx.is_directed_acyclic_graph(dag):
            return None

        # Ensure the final graph still meets the minimum edge count (Req 6.1)
        if dag.number_of_edges() < EDGE_COUNT_MIN:
            return None

        return GraphStructure(
            task_type="topological_ordering",
            graph=dag,
            params={},
        )

    def _build_cycle_detection(
        self,
        node_count: int,
        edge_count: int,
        rng_seed: int,
    ) -> GraphStructure | None:
        """Build a directed graph for cycle-detection tasks.

        No precondition — any directed graph is valid (Requirement 6.2).
        """
        graph = nx.gnm_random_graph(node_count, edge_count, directed=True, seed=rng_seed)

        return GraphStructure(
            task_type="cycle_detection",
            graph=graph,
            params={},
        )

    def _build_connected_components(
        self,
        node_count: int,
        edge_count: int,
        rng_seed: int,
    ) -> GraphStructure | None:
        """Build an undirected graph for connected-components tasks.

        No precondition — any undirected graph is valid (Requirement 6.2).
        """
        graph = nx.gnm_random_graph(node_count, edge_count, seed=rng_seed)

        return GraphStructure(
            task_type="connected_components",
            graph=graph,
            params={},
        )

    # ------------------------------------------------------------------
    # Prompt rendering (Requirement 6.7 and design §4.5)
    # ------------------------------------------------------------------

    def render_prompt(self, structure: GraphStructure) -> str:  # type: ignore[override]
        """Convert a GraphStructure to a natural-language prompt.

        All parameters are derived from the internal structure; nothing is
        invented during rendering (mirrors Requirement 3.7 for math).
        """
        nodes_str = str(sorted(structure.graph.nodes()))
        edges_str = str(sorted(structure.graph.edges()))
        task_type = structure.task_type
        p = structure.params

        if task_type == "shortest_path":
            prompt = (
                f"NETWORK METADATA ROUTING PROTOCOL\n"
                f"Task: Compute the Shortest Path between Nodes in a Network Graph.\n\n"
                f"Background Scenario:\n"
                f"A network routing optimizer must compute the shortest path for data transmission hops between two servers in "
                f"a local area network (LAN). Given the graph representing nodes (servers) and directed edges (fiber links), "
                f"find the shortest path from node {p['source']} to node {p['target']}.\n\n"
                f"Graph Specifications:\n"
                f"  Nodes: {nodes_str}\n"
                f"  Edges: {edges_str}\n\n"
                f"Deliverables & Requirements:\n"
                f"- List the path as a sequence of nodes starting from {p['source']} and ending at {p['target']}.\n"
                f"- State the total number of hops (edges traversed).\n\n"
                f"Why it is a good prompt:\n"
                f"- Verifiable: The path can be verified by checking connectivity along the stated edge list and comparing the total distance to the Dijkstra/BFS reference minimum.\n"
                f"- Well-specified: The source node, target node, node set, and edge tuples are explicitly listed.\n"
                f"- Requires Code: For large graphs with complex topologies, executing a shortest path search manually is slow and error-prone, prompting the use of routing libraries or Dijkstra scripts.\n"
                f"- Difficult: Multiple paths and loops can distract standard greedy searches, demanding structured graph traversal.\n"
                f"- Interesting / Real-World: Directly represents packet routing, map navigation, and logistics flow pathfinding.\n"
                f"- Outcome-verified: Checked on the exact sequence of traversed nodes in the shortest path."
            )
            return prompt

        elif task_type == "topological_ordering":
            prompt = (
                f"SOFTWARE DEPENDENCY COMPILATION TREE\n"
                f"Task: Find a Valid Topological Ordering of a Directed Acyclic Graph.\n\n"
                f"Background Scenario:\n"
                f"A software package manager builds a dependency tree of packages that need to be compiled. Since some libraries "
                f"depend on others, the compiler must resolve a valid topological ordering (compilation sequence) of the packages "
                f"represented by a Directed Acyclic Graph (DAG) so that no package is built before its dependencies are resolved.\n\n"
                f"Graph Specifications:\n"
                f"  Nodes: {nodes_str}\n"
                f"  Edges: {edges_str}\n\n"
                f"Deliverables & Requirements:\n"
                f"- State a valid topological sorting of all nodes in the DAG.\n"
                f"- Explain the dependency flow for at least two edge relationships.\n\n"
                f"Why it is a good prompt:\n"
                f"- Verifiable: A proposed ordering can be verified in linear time by ensuring that for every directed edge (u, v), u appears before v in the list.\n"
                f"- Well-specified: The complete node list and dependency directed edges are explicitly provided.\n"
                f"- Requires Code: Finding a valid topological sort among many combinations of nodes requires implementing Kahn's algorithm or a depth-first search topological sorting routine.\n"
                f"- Difficult: Graphs with multiple branches or deep chains can have many valid orderings, making validation dependent on strict edge traversal checks.\n"
                f"- Interesting / Real-World: Models build system compilation dependency trees (e.g. Make, Bazel, npm) and task scheduling in operations research.\n"
                f"- Outcome-verified: Validated by checking if the returned node sequence satisfies all DAG directed dependency edges."
            )
            return prompt

        elif task_type == "cycle_detection":
            prompt = (
                f"DATABASE TRANSACTION DEADLOCK SCANNER\n"
                f"Task: Detect Cycles in a Transaction Lock Dependency Graph.\n\n"
                f"Background Scenario:\n"
                f"A transactional database cluster monitors locks held by competing processes. To prevent deadlocks, the transaction "
                f"scheduler builds a dependency graph where process u waiting for process v creates a directed edge (u, v). "
                f"The scanner must detect whether the graph contains any cycle representing a deadlock state.\n\n"
                f"Graph Specifications:\n"
                f"  Nodes: {nodes_str}\n"
                f"  Edges: {edges_str}\n\n"
                f"Deliverables & Requirements:\n"
                f"- State clearly whether the directed graph contains at least one cycle (Yes/No).\n"
                f"- If a cycle is present, list the sequence of nodes that form the cycle.\n\n"
                f"Why it is a good prompt:\n"
                f"- Verifiable: The answer is binary (Yes/No), and if a cycle exists, it can be verified by presenting a sequence of cyclic nodes.\n"
                f"- Well-specified: The process nodes and wait-for edge relations are completely defined.\n"
                f"- Requires Code: Tracing cycles through deep paths in arbitrary directed graphs requires implementing cycle detection algorithms (DFS-based or Tarjan's strongly connected components).\n"
                f"- Difficult: Subtle back-edges can hide inside large graphs, making manual trace inspections highly unreliable.\n"
                f"- Interesting / Real-World: Fundamental database concurrency lock monitoring and operating system deadlock detection.\n"
                f"- Outcome-verified: Checked based on the correct boolean/string cycle presence answer."
            )
            return prompt

        elif task_type == "connected_components":
            prompt = (
                f"SOCIAL NETWORK INSULAR SUB-COMMUNITY CLUSTERS\n"
                f"Task: Count Connected Components in an Undirected Friendship Graph.\n\n"
                f"Background Scenario:\n"
                f"A social network analysis tool maps friendships in a regional network. The network graph contains disconnected "
                f"sub-communities. To partition resources, the platform must compute the total count of isolated connected components "
                f"in the undirected friendship graph.\n\n"
                f"Graph Specifications:\n"
                f"  Nodes: {nodes_str}\n"
                f"  Edges: {edges_str}\n\n"
                f"Deliverables & Requirements:\n"
                f"- State the exact integer count of isolated connected components.\n"
                f"- List the groups of nodes that constitute each separate component.\n\n"
                f"Why it is a good prompt:\n"
                f"- Verifiable: The integer count of connected components is mathematically unique and can be checked against a standard Disjoint Set Union (DSU) or BFS/DFS search of the node space.\n"
                f"- Well-specified: The full node list and undirected edge pairings are explicitly defined.\n"
                f"- Requires Code: Identifying all components across disconnected nodes requires writing a graph traversal loop (BFS/DFS) or using a union-find data structure.\n"
                f"- Difficult: Nodes with sparse connections can easily be miscounted or missed entirely without a structured visited-state manager.\n"
                f"- Interesting / Real-World: Represents cluster identification, network isolation audits, and epidemic transmission group profiling.\n"
                f"- Outcome-verified: Checked on the exact integer count of isolated connected components."
            )
            return prompt

        else:
            raise ValueError(f"Unknown task_type: {task_type!r}")

    # ------------------------------------------------------------------
    # Difficulty inputs (Requirement 6.8)
    # ------------------------------------------------------------------

    def get_difficulty_inputs(self, structure: GraphStructure) -> dict[str, Any]:  # type: ignore[override]
        """Return raw inputs for the DifficultyScorerProtocol.

        Returns node_count, edge_count, task_type, and has_cycle so the
        scorer can compute density and apply the +2 cycle bonus.
        """
        graph = structure.graph
        node_count = graph.number_of_nodes()
        edge_count = graph.number_of_edges()

        # Determine whether the graph contains a cycle
        try:
            if isinstance(graph, nx.DiGraph):
                nx.find_cycle(graph)
                has_cycle = True
            else:
                # For undirected graphs, a cycle exists iff there are more
                # edges than nodes - 1 in any connected component (i.e., not a forest)
                has_cycle = edge_count > node_count - 1
        except nx.NetworkXNoCycle:
            has_cycle = False

        return {
            "node_count": node_count,
            "edge_count": edge_count,
            "task_type": structure.task_type,
            "has_cycle": has_cycle,
        }
