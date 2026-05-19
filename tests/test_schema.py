"""Unit tests for AxiomBench Pydantic schema models.

Covers: Requirements 1.1, 1.2
"""

import pytest
from pydantic import ValidationError

from axiombench.schema import GoldenResponse, Task, Verification


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def make_valid_task(**overrides) -> dict:
    """Return a dict of valid Task kwargs, with optional field overrides."""
    base = {
        "id": "task-001",
        "category": "logic",
        "difficulty": 5,
        "prompt": "What is the correct seating arrangement?",
        "golden_response": GoldenResponse(
            answer="Alice, Bob, Carol",
            reasoning=["Step 1: Apply constraint A.", "Step 2: Apply constraint B."],
        ),
        "verification": Verification(method="permutation_enumeration"),
    }
    base.update(overrides)
    return base


# ---------------------------------------------------------------------------
# Valid construction
# ---------------------------------------------------------------------------

class TestValidTaskConstruction:
    def test_valid_task_succeeds(self):
        task = Task(**make_valid_task())
        assert task.id == "task-001"
        assert task.category == "logic"
        assert task.difficulty == 5

    def test_all_valid_categories(self):
        for cat in (
            "logic", "math", "coding", "constraint", "graph",
            "chemistry", "polymorph", "computer_science", "engineering",
        ):
            task = Task(**make_valid_task(category=cat))
            assert task.category == cat

    def test_difficulty_boundary_values(self):
        for diff in (1, 50, 100):
            task = Task(**make_valid_task(difficulty=diff))
            assert task.difficulty == diff

    def test_golden_response_with_numeric_answer(self):
        gr = GoldenResponse(answer=42, reasoning=["The answer is 42."])
        task = Task(**make_valid_task(golden_response=gr))
        assert task.golden_response.answer == 42

    def test_golden_response_with_float_answer(self):
        gr = GoldenResponse(answer=3.14, reasoning=["Pi approximation."])
        task = Task(**make_valid_task(golden_response=gr))
        assert task.golden_response.answer == 3.14

    def test_verification_with_metadata(self):
        v = Verification(method="brute_force", metadata={"key": "value", "count": 3})
        task = Task(**make_valid_task(verification=v))
        assert task.verification.metadata == {"key": "value", "count": 3}

    def test_verification_without_metadata_defaults_to_none(self):
        v = Verification(method="brute_force")
        assert v.metadata is None


# ---------------------------------------------------------------------------
# Task field validation errors
# ---------------------------------------------------------------------------

class TestTaskValidationErrors:
    def test_empty_id_raises(self):
        with pytest.raises(ValidationError) as exc_info:
            Task(**make_valid_task(id=""))
        assert "id" in str(exc_info.value)

    def test_invalid_category_raises(self):
        with pytest.raises(ValidationError) as exc_info:
            Task(**make_valid_task(category="unknown"))
        assert "category" in str(exc_info.value)

    def test_difficulty_below_range_raises(self):
        with pytest.raises(ValidationError) as exc_info:
            Task(**make_valid_task(difficulty=0))
        assert "difficulty" in str(exc_info.value)

    def test_difficulty_above_range_raises(self):
        with pytest.raises(ValidationError) as exc_info:
            Task(**make_valid_task(difficulty=101))
        assert "difficulty" in str(exc_info.value)

    def test_prompt_too_long_raises(self):
        long_prompt = "x" * 12001
        with pytest.raises(ValidationError) as exc_info:
            Task(**make_valid_task(prompt=long_prompt))
        assert "prompt" in str(exc_info.value)

    def test_prompt_exactly_12000_chars_is_valid(self):
        prompt = "x" * 12000
        task = Task(**make_valid_task(prompt=prompt))
        assert len(task.prompt) == 12000

    def test_empty_prompt_raises(self):
        with pytest.raises(ValidationError):
            Task(**make_valid_task(prompt=""))


# ---------------------------------------------------------------------------
# GoldenResponse validation errors
# ---------------------------------------------------------------------------

class TestGoldenResponseValidationErrors:
    def test_empty_reasoning_list_raises(self):
        with pytest.raises(ValidationError) as exc_info:
            GoldenResponse(answer="yes", reasoning=[])
        assert "reasoning" in str(exc_info.value)

    def test_empty_string_in_reasoning_raises(self):
        with pytest.raises(ValidationError) as exc_info:
            GoldenResponse(answer="yes", reasoning=["Valid step.", ""])
        assert "reasoning" in str(exc_info.value)

    def test_whitespace_only_string_in_reasoning_raises(self):
        with pytest.raises(ValidationError) as exc_info:
            GoldenResponse(answer="yes", reasoning=["Valid step.", "   "])
        assert "reasoning" in str(exc_info.value)

    def test_reasoning_with_51_items_raises(self):
        with pytest.raises(ValidationError) as exc_info:
            GoldenResponse(answer="yes", reasoning=[f"Step {i}." for i in range(51)])
        assert "reasoning" in str(exc_info.value)

    def test_reasoning_with_exactly_50_items_is_valid(self):
        gr = GoldenResponse(answer="yes", reasoning=[f"Step {i}." for i in range(50)])
        assert len(gr.reasoning) == 50

    def test_reasoning_with_1_item_is_valid(self):
        gr = GoldenResponse(answer="yes", reasoning=["Only step."])
        assert len(gr.reasoning) == 1


# ---------------------------------------------------------------------------
# Verification validation errors
# ---------------------------------------------------------------------------

class TestVerificationValidationErrors:
    def test_empty_method_raises(self):
        with pytest.raises(ValidationError) as exc_info:
            Verification(method="")
        assert "method" in str(exc_info.value)


# ---------------------------------------------------------------------------
# Task immutability (frozen=True)
# ---------------------------------------------------------------------------

class TestTaskImmutability:
    def test_assigning_field_raises(self):
        task = Task(**make_valid_task())
        with pytest.raises(Exception):
            task.id = "new-id"  # type: ignore[misc]

    def test_assigning_difficulty_raises(self):
        task = Task(**make_valid_task())
        with pytest.raises(Exception):
            task.difficulty = 99  # type: ignore[misc]
