"""Unit tests for BaseGenerator, BaseSolver, BaseVerifier abstract classes."""
import pytest
from dataclasses import dataclass
from typing import Any

from axiombench.generators.base import BaseGenerator, InternalStructure
from axiombench.solvers.base import BaseSolver
from axiombench.verifiers.base import BaseVerifier


# ---------------------------------------------------------------------------
# Concrete implementations used only in tests
# ---------------------------------------------------------------------------

@dataclass
class SimpleStructure(InternalStructure):
    value: int = 0


class ConcreteGenerator(BaseGenerator):
    def generate_structure(self, **params) -> InternalStructure:
        return SimpleStructure(value=params.get("value", 42))

    def render_prompt(self, structure: InternalStructure) -> str:
        return f"What is {structure.value}?"  # type: ignore[attr-defined]

    def get_difficulty_inputs(self, structure: InternalStructure) -> dict[str, Any]:
        return {"value": structure.value}  # type: ignore[attr-defined]


class ConcreteSolver(BaseSolver):
    def solve(self, structure: InternalStructure) -> Any:
        return structure.value  # type: ignore[attr-defined]


class ConcreteVerifier(BaseVerifier):
    def verify(self, structure: InternalStructure, solver_answer: Any) -> bool:
        return solver_answer == structure.value  # type: ignore[attr-defined]


# ---------------------------------------------------------------------------
# Tests: abstract classes cannot be instantiated directly
# ---------------------------------------------------------------------------

class TestAbstractInstantiation:
    def test_base_generator_cannot_be_instantiated(self):
        with pytest.raises(TypeError):
            BaseGenerator()  # type: ignore[abstract]

    def test_base_solver_cannot_be_instantiated(self):
        with pytest.raises(TypeError):
            BaseSolver()  # type: ignore[abstract]

    def test_base_verifier_cannot_be_instantiated(self):
        with pytest.raises(TypeError):
            BaseVerifier()  # type: ignore[abstract]


# ---------------------------------------------------------------------------
# Tests: concrete subclasses can be instantiated and used
# ---------------------------------------------------------------------------

class TestConcreteSubclasses:
    def test_concrete_generator_can_be_instantiated(self):
        gen = ConcreteGenerator()
        assert isinstance(gen, BaseGenerator)

    def test_concrete_solver_can_be_instantiated(self):
        solver = ConcreteSolver()
        assert isinstance(solver, BaseSolver)

    def test_concrete_verifier_can_be_instantiated(self):
        verifier = ConcreteVerifier()
        assert isinstance(verifier, BaseVerifier)

    def test_concrete_generator_generate_structure(self):
        gen = ConcreteGenerator()
        structure = gen.generate_structure(value=7)
        assert isinstance(structure, InternalStructure)
        assert structure.value == 7  # type: ignore[attr-defined]

    def test_concrete_generator_render_prompt(self):
        gen = ConcreteGenerator()
        structure = SimpleStructure(value=5)
        prompt = gen.render_prompt(structure)
        assert isinstance(prompt, str)
        assert len(prompt) > 0

    def test_concrete_generator_get_difficulty_inputs(self):
        gen = ConcreteGenerator()
        structure = SimpleStructure(value=3)
        inputs = gen.get_difficulty_inputs(structure)
        assert isinstance(inputs, dict)

    def test_concrete_solver_solve(self):
        solver = ConcreteSolver()
        structure = SimpleStructure(value=99)
        result = solver.solve(structure)
        assert result == 99

    def test_concrete_verifier_verify_correct_answer(self):
        verifier = ConcreteVerifier()
        structure = SimpleStructure(value=10)
        assert verifier.verify(structure, 10) is True

    def test_concrete_verifier_verify_wrong_answer(self):
        verifier = ConcreteVerifier()
        structure = SimpleStructure(value=10)
        assert verifier.verify(structure, 99) is False


# ---------------------------------------------------------------------------
# Tests: InternalStructure as a plain dataclass
# ---------------------------------------------------------------------------

class TestInternalStructure:
    def test_internal_structure_can_be_instantiated(self):
        s = InternalStructure()
        assert isinstance(s, InternalStructure)

    def test_internal_structure_is_a_dataclass(self):
        import dataclasses
        assert dataclasses.is_dataclass(InternalStructure)

    def test_subclass_of_internal_structure_can_be_instantiated(self):
        s = SimpleStructure(value=42)
        assert isinstance(s, InternalStructure)
        assert s.value == 42
