"""Independent verifiers for deep engineering-style tasks."""

from __future__ import annotations

import math
from typing import Any

import sympy

from axiombench.generators.base import InternalStructure
from axiombench.generators.deep_engineering_generator import DeepEngineeringStructure
from axiombench.physics.beam_inverse import inverse_search, observation_from_assets, objective, rounded_answer
from axiombench.verifiers.base import BaseVerifier


class DeepEngineeringVerifier(BaseVerifier):
    def verify(self, structure: InternalStructure, solver_answer: Any) -> bool:
        if not isinstance(structure, DeepEngineeringStructure):
            return False
        try:
            if structure.task_type == "cracked_beam_inverse_model":
                return self._verify_engineering(structure, solver_answer)
            if structure.task_type == "pb_lipid_ms":
                expected = {"delta_positions": self._delta_positions_from_peaks(structure)}
                return solver_answer == expected
            if structure.task_type == "conformational_ir_model":
                expected = {"Answers": self._polymorph_answers(structure)}
                return solver_answer == expected
            if structure.task_type == "quarterly_reconciliation":
                expected = structure.params["expected"]
                return solver_answer == expected
            return False
        except Exception:
            return False

    @staticmethod
    def _delta_positions_from_peaks(structure: DeepEngineeringStructure) -> list[int]:
        rows = structure.assets["pb_msms_peaks.csv"].strip().splitlines()[1:]
        positions = []
        for row in rows:
            mz_s, _intensity, series = row.split(",")
            if series == "PB_low":
                positions.append(round((float(mz_s) - 104.1070) / 14.0157))
        return sorted(positions)

    @staticmethod
    def _fit_coefficients(angles: list[int], waves: list[int]) -> tuple[float, float, float]:
        x_rows = [[1.0, math.cos(math.radians(a)), math.sin(math.radians(a))] for a in angles]
        x = sympy.Matrix(x_rows)
        y = sympy.Matrix([float(v) for v in waves])
        coeffs = (x.T * x).LUsolve(x.T * y)
        return tuple(float(c) for c in coeffs)  # type: ignore[return-value]

    @classmethod
    def _polymorph_answers(cls, structure: DeepEngineeringStructure) -> list[int | str]:
        angles = list(structure.params["dihedral_angles"])
        waves = list(structure.params["wavenumbers"])
        a, b, c = cls._fit_coefficients(angles, waves)

        def pred(theta: int) -> float:
            return a + b * math.cos(math.radians(theta)) + c * math.sin(math.radians(theta))

        grid = list(range(181))
        return [
            max(grid, key=pred),
            min(grid, key=pred),
            round(pred(70)),
            round(pred(140)),
            round(pred(160)),
            structure.params["colors"][10],
        ]

    @staticmethod
    def _verify_engineering(structure: DeepEngineeringStructure, solver_answer: Any) -> bool:
        if not isinstance(solver_answer, dict):
            return False
        observation, specimen = observation_from_assets(structure.assets)
        expected = rounded_answer(inverse_search(observation, specimen))
        if not DeepEngineeringVerifier._close_dict(solver_answer, expected):
            return False
        params = (
            float(solver_answer["x_c_m"]),
            float(solver_answer["K_theta_Nm_per_rad"]),
            float(solver_answer["eta"]),
        )
        claimed_j = float(solver_answer["J_min"])
        actual_j = objective(params, observation, specimen)
        return abs(actual_j - claimed_j) <= max(5e-8, abs(expected["J_min"]) * 0.05)

    @staticmethod
    def _close_dict(actual: Any, expected: dict[str, float]) -> bool:
        if not isinstance(actual, dict):
            return False
        for key, exp in expected.items():
            if key not in actual:
                return False
            if abs(float(actual[key]) - float(exp)) > max(5e-7, abs(float(exp)) * 5e-6):
                return False
        return True