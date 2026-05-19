"""Deterministic cracked-beam forward and inverse model.

The model is intentionally lightweight but physically interpretable: baseline
cantilever frequencies use Euler-Bernoulli roots with a Timoshenko shear/rotary
inertia correction; the crack is a massless rotational spring that adds modal
flexibility proportional to local curvature energy.  Static compliance includes
beam bending, shear, and crack rotation contributions.
"""

from __future__ import annotations

import csv
import json
import math
import re
from dataclasses import dataclass
from io import StringIO
from typing import Any


BETA = (1.875104, 4.694091, 7.854757, 10.995541)
DEFAULT_SPECIMEN = {
    "L_m": 1.0,
    "b_m": 0.03,
    "h_m": 0.008,
    "E_Pa": 69.0e9,
    "rho_kg_m3": 2700.0,
    "nu": 0.33,
    "kappa": 5.0 / 6.0,
    "tip_load_N": 20.0,
    "crack_loss_scale": 0.42,
}


@dataclass(frozen=True)
class BeamObservation:
    frequencies_hz: tuple[float, ...]
    loss_factors: tuple[float, ...]
    static_deflection_mm: float


def specimen_properties(specimen: dict[str, float] | None = None) -> dict[str, float]:
    s = dict(DEFAULT_SPECIMEN)
    if specimen:
        s.update({k: float(v) for k, v in specimen.items()})
    s["A_m2"] = s["b_m"] * s["h_m"]
    s["I_m4"] = s["b_m"] * s["h_m"] ** 3 / 12.0
    s["G_Pa"] = s["E_Pa"] / (2.0 * (1.0 + s["nu"]))
    s["r_g2_m2"] = s["I_m4"] / s["A_m2"]
    return s


def _mode_shape(beta: float, r: float) -> tuple[float, float]:
    sigma = (math.cosh(beta) + math.cos(beta)) / (math.sinh(beta) + math.sin(beta))
    bx = beta * r
    y = math.cosh(bx) - math.cos(bx) - sigma * (math.sinh(bx) - math.sin(bx))
    curv = beta**2 * (math.cosh(bx) + math.cos(bx) - sigma * (math.sinh(bx) + math.sin(bx)))
    return y, curv


def forward_model(x_c_m: float, k_theta: float, eta: float, specimen: dict[str, float] | None = None) -> BeamObservation:
    s = specimen_properties(specimen)
    L, E, I, A, rho = s["L_m"], s["E_Pa"], s["I_m4"], s["A_m2"], s["rho_kg_m3"]
    G, kappa, rg2 = s["G_Pa"], s["kappa"], s["r_g2_m2"]
    r = max(0.0, min(1.0, x_c_m / L))
    freqs: list[float] = []
    losses: list[float] = []
    for beta in BETA:
        f_eb = beta**2 / (2.0 * math.pi * L**2) * math.sqrt(E * I / (rho * A))
        shear = 1.0 + (E * I / (kappa * G * A * L**2) + rg2 / L**2) * beta**2
        f0 = f_eb / math.sqrt(shear)
        tip_y, _ = _mode_shape(beta, 1.0)
        _, curv = _mode_shape(beta, r)
        modal_crack = (E * I / (k_theta * L)) * (curv / max(abs(tip_y), 1e-12)) ** 2
        f = f0 / math.sqrt(1.0 + modal_crack)
        freqs.append(f)
        losses.append(eta * (1.0 + s["crack_loss_scale"] * modal_crack / (1.0 + modal_crack)))
    p = s["tip_load_N"]
    bending = p * L**3 / (3.0 * E * I)
    shear_def = p * L / (kappa * G * A)
    crack_def = p * (L - x_c_m) ** 2 / max(k_theta, 1e-12)
    return BeamObservation(tuple(freqs), tuple(losses), 1000.0 * (bending + shear_def + crack_def))


def objective(params: tuple[float, float, float], obs: BeamObservation, specimen: dict[str, float] | None = None) -> float:
    pred = forward_model(*params, specimen=specimen)
    parts = []
    parts += [((p - o) / o) ** 2 for p, o in zip(pred.frequencies_hz, obs.frequencies_hz)]
    parts += [((p - o) / o) ** 2 for p, o in zip(pred.loss_factors, obs.loss_factors)]
    parts.append(((pred.static_deflection_mm - obs.static_deflection_mm) / obs.static_deflection_mm) ** 2)
    return sum(parts)


def inverse_search(obs: BeamObservation, specimen: dict[str, float] | None = None) -> dict[str, float]:
    x_grid = [round(0.08 + i * 0.005, 3) for i in range(175)]
    logk_grid = [3.0 + i * 0.025 for i in range(161)]
    best = (math.inf, 0.0, 0.0, 0.0)
    for x in x_grid:
        for lk in logk_grid:
            k = 10.0**lk
            unit_loss = forward_model(x, k, 1.0, specimen).loss_factors
            ratios = [s / o for s, o in zip(unit_loss, obs.loss_factors)]
            eta = sum(ratios) / max(sum(r * r for r in ratios), 1e-18)
            eta = max(0.0, min(0.020, eta))
            j = objective((x, k, eta), obs, specimen)
            if j < best[0]:
                best = (j, x, k, eta)
    j, x, k, eta = best
    return {"x_c_m": x, "K_theta_Nm_per_rad": k, "eta": eta, "J_min": j}


def observation_from_assets(assets: dict[str, str]) -> tuple[BeamObservation, dict[str, float]]:
    reader = csv.DictReader(StringIO(assets["modal_test.csv"]))
    rows = sorted(reader, key=lambda r: int(r["mode"]))
    freqs = tuple(float(r["frequency_hz"]) for r in rows)
    losses = tuple(float(r["loss_factor"]) for r in rows)
    match = re.search(r"[-+]?[0-9]*\.?[0-9]+", assets["static_tip_deflection.txt"])
    if not match:
        raise ValueError("static_tip_deflection.txt does not contain a numeric deflection")
    specimen = json.loads(assets.get("specimen_metadata.json", "{}"))
    return BeamObservation(freqs, losses, float(match.group(0))), specimen


def rounded_answer(answer: dict[str, float]) -> dict[str, float]:
    return {
        "x_c_m": round(float(answer["x_c_m"]), 6),
        "K_theta_Nm_per_rad": round(float(answer["K_theta_Nm_per_rad"]), 6),
        "eta": round(float(answer["eta"]), 6),
        "J_min": round(float(answer["J_min"]), 12),
    }
