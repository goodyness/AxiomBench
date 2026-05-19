"""Unit tests for the AxiomBench CLI (main.py).

Covers:
- Invalid --category exits with code 1
- --count below 1 exits with code 1
- --count above 10000 exits with code 1
- --difficulty min > max exits with code 1
- --difficulty value out of [1,10] exits with code 1
- Missing required args exits with code 1
- distribute_count distributes evenly
- distribute_count rounds up for first count % 5 generators
"""

from __future__ import annotations

import pytest

from axiombench.main import (
    build_parser,
    distribute_count,
    validate_args,
)


# ---------------------------------------------------------------------------
# distribute_count
# ---------------------------------------------------------------------------

class TestDistributeCount:
    def test_even_distribution(self):
        result = distribute_count(10, 5)
        assert result == [2, 2, 2, 2, 2]
        assert sum(result) == 10

    def test_remainder_rounds_up_first_generators(self):
        result = distribute_count(11, 5)
        assert result == [3, 2, 2, 2, 2]
        assert sum(result) == 11

    def test_remainder_3(self):
        result = distribute_count(13, 5)
        assert result == [3, 3, 3, 2, 2]
        assert sum(result) == 13

    def test_count_1(self):
        result = distribute_count(1, 5)
        assert result == [1, 0, 0, 0, 0]
        assert sum(result) == 1

    def test_count_5(self):
        result = distribute_count(5, 5)
        assert result == [1, 1, 1, 1, 1]
        assert sum(result) == 5

    def test_count_100(self):
        result = distribute_count(100, 5)
        assert result == [20, 20, 20, 20, 20]
        assert sum(result) == 100

    def test_sum_always_equals_total(self):
        for total in range(1, 30):
            result = distribute_count(total, 5)
            assert sum(result) == total

    def test_first_generators_get_more_or_equal(self):
        """First generators should never get fewer tasks than later ones."""
        for total in range(1, 30):
            result = distribute_count(total, 5)
            for i in range(len(result) - 1):
                assert result[i] >= result[i + 1]


# ---------------------------------------------------------------------------
# validate_args — count validation
# ---------------------------------------------------------------------------

class TestValidateArgsCount:
    def _make_args(self, count, category="logic", difficulty=None):
        parser = build_parser()
        argv = ["--category", category, "--count", str(count)]
        if difficulty is not None:
            argv += ["--difficulty", str(difficulty[0]), str(difficulty[1])]
        return parser.parse_args(argv)

    def test_count_1_is_valid(self):
        args = self._make_args(1)
        assert validate_args(args) is None

    def test_count_10000_is_valid(self):
        args = self._make_args(10000)
        assert validate_args(args) is None

    def test_count_0_is_invalid(self):
        args = self._make_args(0)
        error = validate_args(args)
        assert error is not None
        assert "count" in error.lower()

    def test_count_10001_is_invalid(self):
        args = self._make_args(10001)
        error = validate_args(args)
        assert error is not None
        assert "count" in error.lower()

    def test_count_negative_is_invalid(self):
        args = self._make_args(-1)
        error = validate_args(args)
        assert error is not None


# ---------------------------------------------------------------------------
# validate_args — difficulty validation
# ---------------------------------------------------------------------------

class TestValidateArgsDifficulty:
    def _make_args(self, d_min, d_max, category="logic", count=5):
        parser = build_parser()
        argv = [
            "--category", category,
            "--count", str(count),
            "--difficulty", str(d_min), str(d_max),
        ]
        return parser.parse_args(argv)

    def test_valid_difficulty_range(self):
        args = self._make_args(1, 10)
        assert validate_args(args) is None

    def test_valid_difficulty_same_min_max(self):
        args = self._make_args(5, 5)
        assert validate_args(args) is None

    def test_difficulty_min_greater_than_max_is_invalid(self):
        args = self._make_args(7, 3)
        error = validate_args(args)
        assert error is not None
        assert "min" in error.lower() or "max" in error.lower()

    def test_difficulty_min_below_1_is_invalid(self):
        args = self._make_args(0, 5)
        error = validate_args(args)
        assert error is not None

    def test_difficulty_max_above_10_is_invalid(self):
        args = self._make_args(1, 11)
        error = validate_args(args)
        assert error is not None

    def test_no_difficulty_is_valid(self):
        parser = build_parser()
        args = parser.parse_args(["--category", "logic", "--count", "5"])
        assert validate_args(args) is None
        assert args.difficulty is None


# ---------------------------------------------------------------------------
# build_parser — argument parsing
# ---------------------------------------------------------------------------

class TestBuildParser:
    def test_valid_category_logic(self):
        parser = build_parser()
        args = parser.parse_args(["--category", "logic", "--count", "5"])
        assert args.category == "logic"

    def test_valid_category_all(self):
        parser = build_parser()
        args = parser.parse_args(["--category", "all", "--count", "10"])
        assert args.category == "all"

    def test_invalid_category_raises_system_exit(self):
        parser = build_parser()
        with pytest.raises(SystemExit):
            parser.parse_args(["--category", "invalid_cat", "--count", "5"])

    def test_missing_category_raises_system_exit(self):
        parser = build_parser()
        with pytest.raises(SystemExit):
            parser.parse_args(["--count", "5"])

    def test_missing_count_raises_system_exit(self):
        parser = build_parser()
        with pytest.raises(SystemExit):
            parser.parse_args(["--category", "logic"])

    def test_verbose_flag_defaults_to_false(self):
        parser = build_parser()
        args = parser.parse_args(["--category", "logic", "--count", "5"])
        assert args.verbose is False

    def test_verbose_flag_set_to_true(self):
        parser = build_parser()
        args = parser.parse_args(["--category", "logic", "--count", "5", "--verbose"])
        assert args.verbose is True

    def test_difficulty_parsed_as_two_ints(self):
        parser = build_parser()
        args = parser.parse_args(
            ["--category", "logic", "--count", "5", "--difficulty", "3", "7"]
        )
        assert args.difficulty == [3, 7]

    def test_all_valid_categories_accepted(self):
        parser = build_parser()
        for cat in (
            "logic", "math", "coding", "constraint", "graph",
            "chemistry", "polymorph", "computer_science", "engineering", "all",
        ):
            args = parser.parse_args(["--category", cat, "--count", "1"])
            assert args.category == cat
