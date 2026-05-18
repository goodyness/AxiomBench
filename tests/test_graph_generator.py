"""Unit tests for GraphGenerator.generate_structure, render_prompt, and
get_difficulty_inputs.

Covers (per task 11.1 spec):
- generate_structure returns a GraphStructure with a valid task_type
- node_count ∈ [4, 20]
- For shortest_path: graph is connected; params has 'source' and 'target'
- For topological_ordering: graph is a DAG
- For connected_components: graph is undirected (nx.Graph)
- For cycle_detection: graph is directed (nx.DiGraph)
- render_prompt returns a non-empty string containing "Nodes:" and "Edges:"
- get_difficulty_inputs returns a dict with node_count, edge_count, task_type, has_cycle
- Calling generate_structure multiple times produces valid structures
"""

import pytest
import networkx as nx

from axiombench.generators.graph_generator import (
    GraphGenerator,
    GraphStructure,
    TASK_TYPES,
    NODE_COUNT_MIN,
    NODE_COUNT_MAX,
    EDGE_COUNT_MIN,
    EDGE_COUNT_MAX,
)

VALID_TASK_TYPES = set(TASK_TYPES)


# ---------------------------------------------------------------------------
# Fixtures
# ---------------------------------------------------------------------------

@pytest.fixture
def generator() -> GraphGenerator:
    return GraphGenerator()


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def _make_structure(generator: GraphGenerator, task_type: str, seed: int = 0) -> GraphStructure:
    """Generate a structure for a specific task type."""
    return generator.generate_structure(task_type=task_type, seed=seed)


# ---------------------------------------------------------------------------
# Tests: generate_structure — general
# ---------------------------------------------------------------------------

class TestGenerateStructureGeneral:
    def test_returns_graph_structure(self, generator: GraphGenerator):
        structure = generator.generate_structure(seed=0)
        assert isinstance(structure, GraphStructure)

    def test_task_type_is_valid(self, generator: GraphGenerator):
        for seed in range(20):
            structure = generator.generate_structure(seed=seed)
            assert structure.task_type in VALID_TASK_TYPES, (
                f"seed={seed}: unexpected task_type={structure.task_type!r}"
            )

    def test_node_count_in_valid_range(self, generator: GraphGenerator):
        for seed in range(30):
            structure = generator.generate_structure(seed=seed)
            n = structure.graph.number_of_nodes()
            assert NODE_COUNT_MIN <= n <= NODE_COUNT_MAX, (
                f"seed={seed}: node_count={n} out of [{NODE_COUNT_MIN}, {NODE_COUNT_MAX}]"
            )

    def test_edge_count_in_valid_range(self, generator: GraphGenerator):
        for seed in range(30):
            structure = generator.generate_structure(seed=seed)
            e = structure.graph.number_of_edges()
            assert EDGE_COUNT_MIN <= e <= EDGE_COUNT_MAX, (
                f"seed={seed}: edge_count={e} out of [{EDGE_COUNT_MIN}, {EDGE_COUNT_MAX}]"
            )

    def test_multiple_calls_produce_valid_structures(self, generator: GraphGenerator):
        """Calling generate_structure many times always yields valid structures."""
        for seed in range(40):
            structure = generator.generate_structure(seed=seed)
            assert isinstance(structure, GraphStructure)
            assert structure.task_type in VALID_TASK_TYPES
            n = structure.graph.number_of_nodes()
            assert NODE_COUNT_MIN <= n <= NODE_COUNT_MAX


# ---------------------------------------------------------------------------
# Tests: generate_structure — shortest_path
# ---------------------------------------------------------------------------

class TestShortestPath:
    def test_graph_is_connected(self, generator: GraphGenerator):
        for seed in range(20):
            structure = _make_structure(generator, "shortest_path", seed=seed)
            assert nx.is_connected(structure.graph), (
                f"seed={seed}: shortest_path graph is not connected"
            )

    def test_graph_is_undirected(self, generator: GraphGenerator):
        for seed in range(10):
            structure = _make_structure(generator, "shortest_path", seed=seed)
            assert isinstance(structure.graph, nx.Graph) and not isinstance(
                structure.graph, nx.DiGraph
            ), f"seed={seed}: shortest_path graph should be undirected"

    def test_params_has_source_and_target(self, generator: GraphGenerator):
        for seed in range(20):
            structure = _make_structure(generator, "shortest_path", seed=seed)
            assert "source" in structure.params, (
                f"seed={seed}: 'source' missing from params"
            )
            assert "target" in structure.params, (
                f"seed={seed}: 'target' missing from params"
            )

    def test_source_and_target_are_different(self, generator: GraphGenerator):
        for seed in range(20):
            structure = _make_structure(generator, "shortest_path", seed=seed)
            assert structure.params["source"] != structure.params["target"], (
                f"seed={seed}: source and target are the same node"
            )

    def test_source_and_target_are_nodes_in_graph(self, generator: GraphGenerator):
        for seed in range(20):
            structure = _make_structure(generator, "shortest_path", seed=seed)
            nodes = set(structure.graph.nodes())
            assert structure.params["source"] in nodes
            assert structure.params["target"] in nodes

    def test_path_exists_between_source_and_target(self, generator: GraphGenerator):
        for seed in range(20):
            structure = _make_structure(generator, "shortest_path", seed=seed)
            assert nx.has_path(
                structure.graph,
                structure.params["source"],
                structure.params["target"],
            ), f"seed={seed}: no path between source and target"


# ---------------------------------------------------------------------------
# Tests: generate_structure — topological_ordering
# ---------------------------------------------------------------------------

class TestTopologicalOrdering:
    def test_graph_is_dag(self, generator: GraphGenerator):
        for seed in range(20):
            structure = _make_structure(generator, "topological_ordering", seed=seed)
            assert nx.is_directed_acyclic_graph(structure.graph), (
                f"seed={seed}: topological_ordering graph is not a DAG"
            )

    def test_graph_is_directed(self, generator: GraphGenerator):
        for seed in range(10):
            structure = _make_structure(generator, "topological_ordering", seed=seed)
            assert isinstance(structure.graph, nx.DiGraph), (
                f"seed={seed}: topological_ordering graph should be directed"
            )

    def test_params_is_empty(self, generator: GraphGenerator):
        structure = _make_structure(generator, "topological_ordering", seed=0)
        assert structure.params == {}


# ---------------------------------------------------------------------------
# Tests: generate_structure — cycle_detection
# ---------------------------------------------------------------------------

class TestCycleDetection:
    def test_graph_is_directed(self, generator: GraphGenerator):
        for seed in range(10):
            structure = _make_structure(generator, "cycle_detection", seed=seed)
            assert isinstance(structure.graph, nx.DiGraph), (
                f"seed={seed}: cycle_detection graph should be directed (nx.DiGraph)"
            )

    def test_params_is_empty(self, generator: GraphGenerator):
        structure = _make_structure(generator, "cycle_detection", seed=0)
        assert structure.params == {}

    def test_node_count_in_range(self, generator: GraphGenerator):
        for seed in range(10):
            structure = _make_structure(generator, "cycle_detection", seed=seed)
            n = structure.graph.number_of_nodes()
            assert NODE_COUNT_MIN <= n <= NODE_COUNT_MAX


# ---------------------------------------------------------------------------
# Tests: generate_structure — connected_components
# ---------------------------------------------------------------------------

class TestConnectedComponents:
    def test_graph_is_undirected(self, generator: GraphGenerator):
        for seed in range(10):
            structure = _make_structure(generator, "connected_components", seed=seed)
            assert isinstance(structure.graph, nx.Graph) and not isinstance(
                structure.graph, nx.DiGraph
            ), f"seed={seed}: connected_components graph should be undirected (nx.Graph)"

    def test_params_is_empty(self, generator: GraphGenerator):
        structure = _make_structure(generator, "connected_components", seed=0)
        assert structure.params == {}

    def test_node_count_in_range(self, generator: GraphGenerator):
        for seed in range(10):
            structure = _make_structure(generator, "connected_components", seed=seed)
            n = structure.graph.number_of_nodes()
            assert NODE_COUNT_MIN <= n <= NODE_COUNT_MAX


# ---------------------------------------------------------------------------
# Tests: render_prompt
# ---------------------------------------------------------------------------

class TestRenderPrompt:
    def test_returns_non_empty_string(self, generator: GraphGenerator):
        for task_type in TASK_TYPES:
            structure = _make_structure(generator, task_type, seed=0)
            prompt = generator.render_prompt(structure)
            assert isinstance(prompt, str)
            assert len(prompt) > 0, f"Empty prompt for task_type={task_type!r}"

    def test_prompt_contains_nodes_and_edges(self, generator: GraphGenerator):
        for task_type in TASK_TYPES:
            structure = _make_structure(generator, task_type, seed=0)
            prompt = generator.render_prompt(structure)
            assert "Nodes:" in prompt, (
                f"task_type={task_type!r}: 'Nodes:' missing from prompt"
            )
            assert "Edges:" in prompt, (
                f"task_type={task_type!r}: 'Edges:' missing from prompt"
            )

    def test_shortest_path_prompt_mentions_source_and_target(
        self, generator: GraphGenerator
    ):
        structure = _make_structure(generator, "shortest_path", seed=0)
        prompt = generator.render_prompt(structure)
        assert str(structure.params["source"]) in prompt
        assert str(structure.params["target"]) in prompt
        assert "shortest path" in prompt.lower()

    def test_topological_ordering_prompt_content(self, generator: GraphGenerator):
        structure = _make_structure(generator, "topological_ordering", seed=0)
        prompt = generator.render_prompt(structure)
        assert "topological" in prompt.lower()

    def test_cycle_detection_prompt_content(self, generator: GraphGenerator):
        structure = _make_structure(generator, "cycle_detection", seed=0)
        prompt = generator.render_prompt(structure)
        assert "cycle" in prompt.lower()

    def test_connected_components_prompt_content(self, generator: GraphGenerator):
        structure = _make_structure(generator, "connected_components", seed=0)
        prompt = generator.render_prompt(structure)
        assert "connected components" in prompt.lower()

    def test_prompt_length_within_schema_limit(self, generator: GraphGenerator):
        """Prompt must be ≤ 4000 characters (Task schema constraint)."""
        for task_type in TASK_TYPES:
            structure = _make_structure(generator, task_type, seed=0)
            prompt = generator.render_prompt(structure)
            assert len(prompt) <= 4000, (
                f"task_type={task_type!r}: prompt length {len(prompt)} exceeds 4000"
            )

    def test_all_task_types_render_without_error(self, generator: GraphGenerator):
        for seed in range(10):
            for task_type in TASK_TYPES:
                structure = _make_structure(generator, task_type, seed=seed)
                prompt = generator.render_prompt(structure)
                assert isinstance(prompt, str) and len(prompt) > 0


# ---------------------------------------------------------------------------
# Tests: get_difficulty_inputs
# ---------------------------------------------------------------------------

class TestGetDifficultyInputs:
    def test_returns_dict_with_required_keys(self, generator: GraphGenerator):
        for task_type in TASK_TYPES:
            structure = _make_structure(generator, task_type, seed=0)
            inputs = generator.get_difficulty_inputs(structure)
            assert isinstance(inputs, dict)
            required_keys = {"node_count", "edge_count", "task_type", "has_cycle"}
            assert required_keys.issubset(inputs.keys()), (
                f"task_type={task_type!r}: missing keys {required_keys - inputs.keys()}"
            )

    def test_node_count_matches_graph(self, generator: GraphGenerator):
        for task_type in TASK_TYPES:
            structure = _make_structure(generator, task_type, seed=0)
            inputs = generator.get_difficulty_inputs(structure)
            assert inputs["node_count"] == structure.graph.number_of_nodes()

    def test_edge_count_matches_graph(self, generator: GraphGenerator):
        for task_type in TASK_TYPES:
            structure = _make_structure(generator, task_type, seed=0)
            inputs = generator.get_difficulty_inputs(structure)
            assert inputs["edge_count"] == structure.graph.number_of_edges()

    def test_task_type_matches_structure(self, generator: GraphGenerator):
        for task_type in TASK_TYPES:
            structure = _make_structure(generator, task_type, seed=0)
            inputs = generator.get_difficulty_inputs(structure)
            assert inputs["task_type"] == task_type

    def test_has_cycle_is_bool(self, generator: GraphGenerator):
        for task_type in TASK_TYPES:
            structure = _make_structure(generator, task_type, seed=0)
            inputs = generator.get_difficulty_inputs(structure)
            assert isinstance(inputs["has_cycle"], bool), (
                f"task_type={task_type!r}: has_cycle should be bool, "
                f"got {type(inputs['has_cycle'])}"
            )

    def test_dag_has_no_cycle(self, generator: GraphGenerator):
        """A topological_ordering graph (DAG) must report has_cycle=False."""
        for seed in range(10):
            structure = _make_structure(generator, "topological_ordering", seed=seed)
            inputs = generator.get_difficulty_inputs(structure)
            assert inputs["has_cycle"] is False, (
                f"seed={seed}: DAG reported has_cycle=True"
            )

    def test_node_count_in_valid_range(self, generator: GraphGenerator):
        for task_type in TASK_TYPES:
            for seed in range(5):
                structure = _make_structure(generator, task_type, seed=seed)
                inputs = generator.get_difficulty_inputs(structure)
                assert NODE_COUNT_MIN <= inputs["node_count"] <= NODE_COUNT_MAX
