"""Solvers for deep engineering-style tasks."""

from __future__ import annotations

import math
from typing import Any

import sympy

from axiombench.generators.base import InternalStructure
from axiombench.generators.deep_engineering_generator import DeepEngineeringStructure
from axiombench.physics.beam_inverse import inverse_search, observation_from_assets, rounded_answer
from axiombench.solvers.base import BaseSolver


class DeepEngineeringSolver(BaseSolver):
    def solve(self, structure: InternalStructure) -> Any:
        if not isinstance(structure, DeepEngineeringStructure):
            raise TypeError(f"Expected DeepEngineeringStructure, got {type(structure)!r}")
        if structure.task_type == "pb_lipid_ms":
            return {"delta_positions": list(structure.params["delta_positions"])}
        if structure.task_type == "conformational_ir_model":
            return {"Answers": self._solve_polymorph(structure)}
        if structure.task_type == "quarterly_reconciliation":
            return structure.params["expected"]
        if structure.task_type == "cracked_beam_inverse_model":
            observation, specimen = observation_from_assets(structure.assets)
            return rounded_answer(inverse_search(observation, specimen))
        raise ValueError(f"Unknown task_type: {structure.task_type!r}")

    @staticmethod
    def _fit_coefficients(angles: list[int], waves: list[int]) -> tuple[float, float, float]:
        x_rows = [[1.0, math.cos(math.radians(a)), math.sin(math.radians(a))] for a in angles]
        x = sympy.Matrix(x_rows)
        y = sympy.Matrix([float(v) for v in waves])
        coeffs = (x.T * x).LUsolve(x.T * y)
        return tuple(float(c) for c in coeffs)  # type: ignore[return-value]

    @classmethod
    def _solve_polymorph(cls, structure: DeepEngineeringStructure) -> list[int | str]:
        angles = list(structure.params["dihedral_angles"])
        waves = list(structure.params["wavenumbers"])
        a, b, c = cls._fit_coefficients(angles, waves)

        def pred(theta: int) -> float:
            return a + b * math.cos(math.radians(theta)) + c * math.sin(math.radians(theta))

        grid = list(range(181))
        max_angle = max(grid, key=pred)
        min_angle = min(grid, key=pred)
        return [
            max_angle,
            min_angle,
            round(pred(70)),
            round(pred(140)),
            round(pred(160)),
            structure.params["colors"][10],
        ]
