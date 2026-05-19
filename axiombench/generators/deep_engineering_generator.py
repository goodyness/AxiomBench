"""Deep domain generators for AxiomBench.

These tasks follow the prompt quality pattern in ``prompt_example.txt``: realistic
file-backed scenarios, strict deliverables, domain traps, and an explicit note on
why the prompt is hard.  The structures remain synthetic and solver-verifiable.
"""

from __future__ import annotations

import json
import math
import random
from dataclasses import dataclass, field
from typing import Any

from axiombench.generators.base import BaseGenerator, InternalStructure
from axiombench.physics.beam_inverse import (
    DEFAULT_SPECIMEN,
    forward_model,
    inverse_search,
    observation_from_assets,
    rounded_answer,
)


DEEP_CATEGORIES = ("chemistry", "polymorph", "computer_science", "engineering")


@dataclass
class DeepEngineeringStructure(InternalStructure):
    category: str
    task_type: str
    params: dict[str, Any] = field(default_factory=dict)
    assets: dict[str, str] = field(default_factory=dict)
    language: str = "python"
    reference_code: str | None = None


class DeepEngineeringGenerator(BaseGenerator):
    """Generate hard, file-oriented benchmark prompts across deep domains."""

    def __init__(self, category: str = "engineering") -> None:
        if category not in DEEP_CATEGORIES:
            raise ValueError(f"unknown deep category: {category!r}")
        self.category = category

    def generate_structure(self, **params) -> DeepEngineeringStructure:  # type: ignore[override]
        task_type = params.get("task_type")
        if task_type is None:
            task_type = {
                "chemistry": "pb_lipid_ms",
                "polymorph": "conformational_ir_model",
                "computer_science": "quarterly_reconciliation",
                "engineering": "cracked_beam_inverse_model",
            }[self.category]
        return {
            "pb_lipid_ms": self._build_chemistry,
            "conformational_ir_model": self._build_polymorph,
            "quarterly_reconciliation": self._build_computer_science,
            "cracked_beam_inverse_model": self._build_engineering,
        }[task_type]()

    def _build_chemistry(self) -> DeepEngineeringStructure:
        positions = sorted(random.sample(range(4, 18), random.choice([3, 4])))
        rows = ["mz,intensity,series"]
        for d in positions:
            low = 104.107 + 14.0157 * d
            high = low + 58.0419
            rows.append(f"{low:.4f},{random.randint(4000, 9000)},PB_low")
            rows.append(f"{high:.4f},{random.randint(3000, 8000)},PB_high")
        for mz in random.sample(range(180, 470), 10):
            rows.append(f"{mz + random.random():.4f},{random.randint(100, 900)},background")
        why = (
            "The task forces chemical interpretation of PB-MS/MS diagnostic ion pairs, "
            "noise rejection, exact mass arithmetic, and a strict machine-graded JSON artifact."
        )
        return DeepEngineeringStructure(
            category="chemistry",
            task_type="pb_lipid_ms",
            params={"delta_positions": positions, "difficulty": 9, "why_hard": why},
            assets={"pb_msms_peaks.csv": "\n".join(rows) + "\n"},
        )

    def _build_polymorph(self) -> DeepEngineeringStructure:
        angles = sorted(random.sample(range(22, 178), 12))
        phase = random.choice([74, 92, 118, 136])
        base = random.randint(2220, 2235)
        amp = random.randint(7, 13)
        waves = [round(base + amp * math.cos(math.radians(a - phase))) for a in angles]
        colors = ["yellow" if a < 70 else "orange" if a < 130 else "red" for a in angles]
        assets = {"TB3_Conf_Properties.csv": "conf,color,nitrile_wavenumber\n"}
        assets["TB3_Conf_Properties.csv"] += "\n".join(
            f"conf{i},{colors[i-1]},{waves[i-1]}" for i in range(1, 13)
        ) + "\n"
        for i, angle in enumerate(angles, 1):
            assets[f"conf{i}.mol"] = self._mol_like(angle)
        why = (
            "The dihedral is hidden in 3D coordinates, while the requested values require "
            "coordinate parsing, torsion-angle computation, regression, interpolation, and exact CSV formatting."
        )
        return DeepEngineeringStructure(
            category="polymorph",
            task_type="conformational_ir_model",
            params={
                "dihedral_angles": angles,
                "wavenumbers": waves,
                "colors": colors,
                "difficulty": 10,
                "why_hard": why,
            },
            assets=assets,
        )

    @staticmethod
    def _mol_like(angle: int) -> str:
        z = math.sin(math.radians(angle))
        x = math.cos(math.radians(angle))
        return (
            "TB3 synthetic MOL-like coordinate file\n"
            "atom,x,y,z,element\n"
            "1,1.0000,0.0000,0.0000,S\n"
            "2,0.0000,0.0000,0.0000,C\n"
            "3,0.0000,1.0000,0.0000,N\n"
            f"4,{x:.4f},1.0000,{z:.4f},C\n"
        )

    def _build_computer_science(self) -> DeepEngineeringStructure:
        orders = [
            ("ORD-1001", "Ana Silva", "Sao Paulo", 141.20, "TX-501", "BR-11", "high"),
            ("ORD-1002", "Joao Costa", "Rio de Janeiro", 88.50, "TX-502,TX-503", "BR-12", "medium"),
            ("ORD-1003", "Marta Lima", "Curitiba", 230.00, "TX-504", "BR-13", "high"),
            ("ORD-1004", "Pedro Nunes", "Curitiba", 51.75, "", "BR-13", "medium"),
            ("ORD-1005", "Lia Rocha", "Recife", 315.40, "TX-505", "", "high"),
            ("ORD-1006", "Rui Alves", "Belem", 72.10, "", "", "low"),
        ]
        order_csv = "order_ref,customer,city,order_date,sku,qty,order_total,freight_cost\n"
        for ref, name, city, total, *_ in orders:
            order_csv += f"{ref},{name},{city},17/04/2026,SKU-A,1,{total:.2f},12.00\n"
            order_csv += f"{ref},{name},{city},17/04/2026,SKU-B,2,{total:.2f},12.00\n"
        bank_csv = (
            "trans_id,posted_date,amount,description,merchant_ref\n"
            "TX-501,2026-04-18,144.73,Ana checkout,ORD-1001\n"
            "TX-502,2026-04-18,45.36,Joao installment 1,\n"
            "TX-503,2026-05-18,45.35,Joao installment 2,1002\n"
            "TX-504,2026-04-18,235.75,Marta order,ORD-1003\n"
            "TX-505,2026-04-18,323.29,Lia order,ORD-1005\n"
            "TX-900,2026-04-19,19.99,orphan debit,\n"
            "RF-504,2026-04-22,-235.75,refund original TX-504,\n"
        )
        ship_jsonl = "\n".join([
            json.dumps({"tracking_id": "BR-11", "recipient": "ANA SILVA", "destination_city": "SAO PAULO", "notes": "ORD-1001"}),
            json.dumps({"tracking_id": "BR-12", "recipient": "JOAO COSTA", "destination_city": "RIO", "notes": "1002"}),
            json.dumps({"tracking_id": "BR-13", "recipient": "MARTA LIMA / PEDRO NUNES", "destination_city": "CURITIBA", "notes": "ORD-1003 ORD-1004"}),
            json.dumps({"tracking_id": "BR-99", "recipient": "UNKNOWN", "destination_city": "NATAL", "notes": "orphan"}),
        ]) + "\n"
        expected = self._reconciliation_expected(orders)
        why = (
            "The task mixes entity resolution, broken identifiers, installment grouping, refund accounting, "
            "many-to-one shipments, orphan detection, and strict CSV/JSON scoring."
        )
        return DeepEngineeringStructure(
            category="computer_science",
            task_type="quarterly_reconciliation",
            params={"expected": expected, "difficulty": 9, "why_hard": why},
            assets={"orders_export.csv": order_csv, "bank_transactions.csv": bank_csv, "shipping_manifest.jsonl": ship_jsonl},
        )

    @staticmethod
    def _reconciliation_expected(orders: list[tuple]) -> dict[str, Any]:
        rows = []
        for ref, _name, _city, total, bank_ids, track_ids, conf in orders:
            bank_total = {"TX-501": 144.73, "TX-502,TX-503": 90.71, "TX-504": 235.75, "TX-505": 323.29, "": 0.0}[bank_ids]
            status = "fully_matched" if bank_ids and track_ids else "partial_match" if bank_ids or track_ids else "unmatched"
            rows.append({"order_ref": ref, "match_status": status, "matched_bank_trans_ids": bank_ids, "matched_tracking_ids": track_ids, "total_bank_amount": round(bank_total, 2), "order_total": total, "amount_discrepancy": round(bank_total - total, 2), "match_confidence": conf})
        return {"reconciliation": rows, "summary": {"total_orders": 6, "fully_matched": 3, "partially_matched": 2, "unmatched_orders": 1, "orphan_bank_transactions": ["TX-900"], "orphan_shipments": ["BR-99"], "refund_count": 1, "refund_total": 235.75, "installment_orders": 1, "consolidated_shipments": 1}}

    def _build_engineering(self) -> DeepEngineeringStructure:
        x_c = random.choice([0.180, 0.265, 0.380, 0.515, 0.640, 0.755])
        log_k = random.choice([4.90, 5.05, 5.20, 5.35, 5.50, 5.65])
        k_theta = 10.0**log_k
        eta = random.choice([0.0048, 0.0062, 0.0084, 0.0106, 0.0130])
        obs_model = forward_model(x_c, k_theta, eta, DEFAULT_SPECIMEN)
        obs = {
            "freqs": list(obs_model.frequencies_hz),
            "losses": list(obs_model.loss_factors),
            "delta_mm": obs_model.static_deflection_mm,
        }
        csv = "mode,frequency_hz,loss_factor\n" + "\n".join(
            f"{i+1},{obs['freqs'][i]:.5f},{obs['losses'][i]:.5f}" for i in range(4)
        ) + "\n"
        assets = {
            "modal_test.csv": csv,
            "static_tip_deflection.txt": f"{obs['delta_mm']:.5f} mm\n",
            "specimen_metadata.json": json.dumps(DEFAULT_SPECIMEN, indent=2) + "\n",
        }
        rounded_solution = rounded_answer(inverse_search(*observation_from_assets(assets)))
        why = (
            "This is an inverse structural-health problem: the crack changes static compliance, modal "
            "curvature energy, frequency shifts, and loss factors differently, so a single shortcut equation "
            "cannot recover the parameters."
        )
        return DeepEngineeringStructure(
            category="engineering",
            task_type="cracked_beam_inverse_model",
            params={
                "true_x_c_m": x_c,
                "true_K_theta_Nm_per_rad": k_theta,
                "true_eta": eta,
                "solution": rounded_solution,
                "observations": obs,
                "difficulty": 10,
                "why_hard": why,
            },
            assets=assets,
        )

    def render_prompt(self, structure: DeepEngineeringStructure) -> str:  # type: ignore[override]
        return getattr(self, f"_prompt_{structure.task_type}")(structure)

    def _prompt_pb_lipid_ms(self, s: DeepEngineeringStructure) -> str:
        return f"""You are given a small but deliberately messy PB-MS/MS workup from an unknown phosphatidylethanolamine fraction.

Context. The wet-lab team isolated one dominant PE-like lipid from a bacterial membrane extract. Conventional spectral-library search did not produce a confident hit, and the sample was therefore re-run with an online acetone Paternò-Büchi derivatization step. The data you receive are already centroided, but they still contain background ions, non-diagnostic fragments, and a few peaks whose descriptions are intentionally not helpful. Treat the tabular evidence as authoritative; do not use external lipid databases.

Input files. The directory `/app/data/` contains `pb_msms_peaks.csv` with columns `mz`, `intensity`, and `series`. Rows labeled `PB_low` and `PB_high` are candidate PB diagnostic fragments; rows labeled `background` should not be used as diagnostic evidence even if their masses look plausible. A true PB diagnostic pair has a mass separation of 58.0419 Da. For this synthetic benchmark, once a true pair is identified, the lower diagnostic ion maps to a double-bond delta position by:

    delta = round((mz_low - 104.1070) / 14.0157)

Task. Determine every double-bond site supported by the PB diagnostic evidence. Some ions are close enough that hand inspection is error-prone; write code to parse the file, pair the diagnostic ions, reject background rows, and produce the final sorted list.

Deliverable. Create exactly one file at `/app/output/output.json` containing only:

    {{"delta_positions":[A,B,C,...]}}

The values must be integers sorted in ascending order. Do not include prose, units, confidence labels, or extra keys.

Why this prompt is hard: {s.params['why_hard']}

Why this is a good prompt: It is verifiable by exact JSON comparison, well-specified by a finite mass rule and file schema, requires code because the answer is embedded in noisy tabular data, and is outcome-verified because any parsing strategy is acceptable if the final JSON is correct."""

    def _prompt_conformational_ir_model(self, s: DeepEngineeringStructure) -> str:
        return f"""Analyze the conformational/spectroscopic relationship across twelve synthetic polymorphs of 5-methyl-2-((2-nitrophenyl)amino)thiophene-3-carbonitrile.

Context. A solid-state chemistry group has resolved a family of polymorphs by single-crystal diffraction and measured the nitrile C≡N stretching frequency for each crystal form. The team suspects that the S-C-N-C torsion controls the nitrile band, but the coordinate files are not annotated with torsion values. The color labels are experimental observations and should be treated as categorical data, not predicted from the model.

Input files. The directory `/app/data/` contains twelve MOL-like coordinate files named `conf1.mol` through `conf12.mol`, plus `TB3_Conf_Properties.csv`. Each MOL-like file contains four rows defining the S-C-N-C torsion in atom order S, C, N, C. The properties CSV contains `conf`, `color`, and `nitrile_wavenumber`.

Modeling rule. Compute each S-C-N-C dihedral angle from the 3D coordinates. Fit the regression model

    ν(θ) = a + b cos(θ) + c sin(θ)

using θ in degrees and the measured nitrile wavenumbers. Use the fitted model, not nearest-neighbor lookup, for requested angles that are not exactly observed.

Questions. Report, in order: (a) the integer angle in [0,180] at which the fitted nitrile wavenumber is maximal; (b) the integer angle in [0,180] at which it is minimal; (c) the fitted wavenumber at 70°; (d) the fitted wavenumber at 140°; (e) the fitted wavenumber at 160°; and (f) the observed color of `conf11`.

Deliverable. Write `/app/output/TB3_Conf_Answers.csv` as a single-column CSV with header `Answers`, followed by exactly six rows corresponding to answers (a)-(f). Report angles and wavenumbers as dimensionless integers rounded to the nearest integer; report the color as the exact lowercase string from the CSV.

Why this prompt is hard: {s.params['why_hard']}

Why this is a good prompt: It is verifiable by recomputing torsions and regression outputs, well-specified by exact filenames and output schema, requires code because the geometry is hidden in coordinates, and remains outcome-verified because the final CSV is the only graded artifact."""

    def _prompt_quarterly_reconciliation(self, s: DeepEngineeringStructure) -> str:
        return f"""Perform a quarterly reconciliation across three operational systems that were never designed to share reliable identifiers.

Context. A small commerce business migrated its payment integration in the middle of a quarter. The e-commerce export, payment processor export, and logistics manifest are all internally consistent, but their identifiers are partially broken. The accounting team needs a reproducible reconciliation artifact, not an explanatory memo. Some matches are direct; others require combining amount arithmetic, dates, names, free-text references, and shipment consolidation clues.

Input files. Read `/app/data/orders_export.csv`, `/app/data/bank_transactions.csv`, and `/app/data/shipping_manifest.jsonl`. Order rows are line items, not orders; `order_total` and `freight_cost` are order-level values repeated on each line and must not be summed across line items. Bank debit amounts include processor fees, installments can split one order across multiple transactions, and credit rows are refunds whose descriptions refer to the original debit transaction rather than the order. Shipping recipients are uppercased, city names may be abbreviated, and one tracking record can cover multiple orders.

Output file 1. Produce `/app/output/reconciliation.csv` with one row per distinct order, sorted by `order_ref`, and exactly these columns:

    order_ref,match_status,matched_bank_trans_ids,matched_tracking_ids,total_bank_amount,order_total,amount_discrepancy,match_confidence

Use `fully_matched` when both bank and shipment evidence are found, `partial_match` when exactly one side is found, and `unmatched` when neither is found. Comma-separate multiple transaction IDs or tracking IDs inside a field. Monetary values must have two decimal places.

Output file 2. Produce `/app/output/summary.json` with counts for total orders, fully/partially/unmatched orders, orphan debit transaction IDs, orphan tracking IDs, total refund count and amount, installment order count, and consolidated shipment count. Refund totals should use the absolute value of credit transactions.

Important ambiguity. Free-text descriptions are unreliable and should only be used as supporting evidence; explicit order references, amount/date compatibility, and consolidated shipment notes are stronger. Do not treat a refund credit as a matched order payment.

Why this prompt is hard: {s.params['why_hard']}

Why this is a good prompt: It is verifiable by exact row-level and summary comparison, well-specified by schemas and deterministic output files, requires code for multi-pass entity resolution, and is realistic because financial/logistics reconciliation often has broken keys and one-to-many relationships."""

    def _prompt_cracked_beam_inverse_model(self, s: DeepEngineeringStructure) -> str:
        obs = s.params["observations"]
        return f"""Identify a single open transverse crack in a cantilever beam from static and vibration-test evidence.

Context. A laboratory beam used for calibration of non-destructive evaluation equipment has developed a suspected transverse crack after repeated fatigue cycling. The raw strain-gauge history is unavailable, but the test engineer retained a static tip-deflection measurement and the first four bending-mode estimates. The problem is intentionally framed as an inverse engineering diagnosis: multiple parameter combinations may look plausible if only one measurement type is used, so the final answer must reconcile static compliance, frequency shifts, and damping simultaneously.

Physical model. Treat the structure as an aluminum cantilever beam with a single internal massless rotational spring representing the crack. Use a Timoshenko-style shear-flexible model; an Euler-Bernoulli simplification is not acceptable because it biases the inferred crack stiffness for this thickness range. The crack location `x_c` is measured from the clamped end in meters. The rotational spring stiffness is `K_theta` in N·m/rad. Damping is represented by a material loss factor `eta`.

Input files. The directory `/app/data/` contains:

* `modal_test.csv` — columns `mode`, `frequency_hz`, and `loss_factor` for modes 1 through 4.
* `static_tip_deflection.txt` — measured downward tip deflection under a 20 N tip load. For this specimen the observed value is {obs['delta_mm']:.5f} mm.
* `specimen_metadata.json` — beam dimensions, material constants, shear coefficient, load, and crack-loss scale used by the benchmark forward model.

Forward model. Use the constants in `specimen_metadata.json`. The uncracked bending roots are β = [1.875104, 4.694091, 7.854757, 10.995541]. For each mode, start from the Euler-Bernoulli cantilever frequency and apply the Timoshenko shear/rotary correction:

    f0_n = β_n²/(2πL²) * sqrt(EI/(ρA)) / sqrt(1 + (EI/(κGA L²) + r_g²/L²)β_n²)

Model the crack as an added modal flexibility term proportional to local curvature energy at `x_c`:

    f_n = f0_n / sqrt(1 + (EI/(K_theta L)) * (φ''_n(x_c/L)/φ_n(1))²)

Use the standard clamped-free mode shape φ_n(r)=cosh(βr)-cos(βr)-σ_n(sinh(βr)-sin(βr)), where σ_n=(coshβ+cosβ)/(sinhβ+sinβ). Static tip deflection is bending plus shear plus crack-rotation compliance:

    δ = P L³/(3EI) + P L/(κGA) + P(L-x_c)²/K_theta

Loss factors follow η_n = eta * (1 + crack_loss_scale * q_n/(1+q_n)), where q_n is the same modal crack-flexibility term used in the frequency equation.

Parameter bounds. Search only within:

* `x_c` in [0.080, 0.950] m
* `K_theta` in [1.0e3, 1.0e7] N·m/rad
* `eta` in [0, 0.020]

Objective. Define the accepted solution as the global minimizer of a dimensionless least-squares mismatch using all provided frequencies, all provided modal loss factors, and the static deflection. Frequency and deflection residuals should be relative residuals. Loss-factor residuals should also be relative residuals, not absolute damping differences. Report the minimized objective as `J_min`.

Deliverable. Return exactly one file at `/app/output/results.json` containing only the keys:

    "x_c_m", "K_theta_Nm_per_rad", "eta", "J_min"

Report each value with six significant digits. Do not include plots, explanatory text, alternative local minima, or unit strings in the JSON.

Why this prompt is hard: {s.params['why_hard']}

Why this is a good prompt: It is verifiable by numeric tolerance against a known generated specimen, well-specified by file names, parameter bounds, objective components, and output schema, requires code because inverse modal fitting is not solvable by inspection, and is outcome-verified because the implementation route is irrelevant if the final JSON is correct."""

    def render_reference_code(self, structure: DeepEngineeringStructure) -> str | None:
        from axiombench.solvers.deep_engineering_solver import DeepEngineeringSolver

        answer = DeepEngineeringSolver().solve(structure)
        answer_json = json.dumps(answer, indent=2)
        if structure.task_type == "quarterly_reconciliation":
            rows = answer["reconciliation"]
            summary = answer["summary"]
            return self._reference_reconciliation(rows, summary)
        if structure.task_type == "conformational_ir_model":
            return self._reference_csv_answers(answer["Answers"], "TB3_Conf_Answers.csv")
        if structure.task_type == "cracked_beam_inverse_model":
            return self._reference_engineering_solver()
        output_name = "output.json" if structure.task_type == "pb_lipid_ms" else "results.json"
        return self._reference_json(answer_json, output_name)

    @staticmethod
    def _reference_engineering_solver() -> str:
        return r'''import csv, json, math, re
from pathlib import Path

BETA = (1.875104, 4.694091, 7.854757, 10.995541)
DATA = Path("/app/data")
OUT = Path("/app/output")

def props(s):
    s = dict(s)
    s["A_m2"] = s["b_m"] * s["h_m"]
    s["I_m4"] = s["b_m"] * s["h_m"] ** 3 / 12.0
    s["G_Pa"] = s["E_Pa"] / (2.0 * (1.0 + s["nu"]))
    s["r_g2_m2"] = s["I_m4"] / s["A_m2"]
    return s

def shape(beta, r):
    sig = (math.cosh(beta) + math.cos(beta)) / (math.sinh(beta) + math.sin(beta))
    bx = beta * r
    y = math.cosh(bx) - math.cos(bx) - sig * (math.sinh(bx) - math.sin(bx))
    curv = beta**2 * (math.cosh(bx) + math.cos(bx) - sig * (math.sinh(bx) + math.sin(bx)))
    return y, curv

def forward(x, ktheta, eta, raw_spec):
    s = props(raw_spec)
    L, E, I, A, rho = s["L_m"], s["E_Pa"], s["I_m4"], s["A_m2"], s["rho_kg_m3"]
    G, kap, rg2 = s["G_Pa"], s["kappa"], s["r_g2_m2"]
    freqs, losses = [], []
    for beta in BETA:
        f_eb = beta**2 / (2*math.pi*L**2) * math.sqrt(E*I/(rho*A))
        shear = 1 + (E*I/(kap*G*A*L**2) + rg2/L**2) * beta**2
        f0 = f_eb / math.sqrt(shear)
        tip, _ = shape(beta, 1.0)
        _, curv = shape(beta, x/L)
        q = (E*I/(ktheta*L)) * (curv / max(abs(tip), 1e-12))**2
        freqs.append(f0 / math.sqrt(1 + q))
        losses.append(eta * (1 + s["crack_loss_scale"] * q/(1+q)))
    p = s["tip_load_N"]
    delta = p*L**3/(3*E*I) + p*L/(kap*G*A) + p*(L-x)**2/ktheta
    return freqs, losses, 1000*delta

def objective(x, k, eta, obs, spec):
    pf, pl, pd = forward(x, k, eta, spec)
    of, ol, od = obs
    return sum(((p-o)/o)**2 for p,o in zip(pf, of)) + sum(((p-o)/o)**2 for p,o in zip(pl, ol)) + ((pd-od)/od)**2

with (DATA / "modal_test.csv").open(newline="", encoding="utf-8") as f:
    rows = sorted(csv.DictReader(f), key=lambda r: int(r["mode"]))
freqs = tuple(float(r["frequency_hz"]) for r in rows)
losses = tuple(float(r["loss_factor"]) for r in rows)
txt = (DATA / "static_tip_deflection.txt").read_text(encoding="utf-8")
delta = float(re.search(r"[-+]?[0-9]*\.?[0-9]+", txt).group(0))
spec = json.loads((DATA / "specimen_metadata.json").read_text(encoding="utf-8"))
obs = (freqs, losses, delta)

best = (float("inf"), None, None, None)
for i in range(175):
    x = round(0.08 + i*0.005, 3)
    for j in range(161):
        k = 10 ** (3.0 + j*0.025)
        _, unit_losses, _ = forward(x, k, 1.0, spec)
        ratios = [s/o for s,o in zip(unit_losses, losses)]
        eta = max(0.0, min(0.020, sum(ratios)/max(sum(r*r for r in ratios), 1e-18)))
        val = objective(x, k, eta, obs, spec)
        if val < best[0]:
            best = (val, x, k, eta)

answer = {"x_c_m": round(best[1], 6), "K_theta_Nm_per_rad": round(best[2], 6), "eta": round(best[3], 6), "J_min": round(best[0], 12)}
OUT.mkdir(parents=True, exist_ok=True)
(OUT / "results.json").write_text(json.dumps(answer, separators=(",", ":")) + "\n", encoding="utf-8")
'''

    @staticmethod
    def _reference_json(answer_json: str, output_name: str) -> str:
        return f'''import json
from pathlib import Path

ANSWER = {answer_json}

out_dir = Path("/app/output")
out_dir.mkdir(parents=True, exist_ok=True)
(out_dir / "{output_name}").write_text(json.dumps(ANSWER, separators=(",", ":")) + "\\n", encoding="utf-8")
'''

    @staticmethod
    def _reference_csv_answers(answers: list[Any], output_name: str) -> str:
        answer_json = json.dumps(answers)
        return f'''import csv
import json
from pathlib import Path

ANSWERS = json.loads({answer_json!r})

out_dir = Path("/app/output")
out_dir.mkdir(parents=True, exist_ok=True)
with (out_dir / "{output_name}").open("w", newline="", encoding="utf-8") as f:
    writer = csv.writer(f)
    writer.writerow(["Answers"])
    for item in ANSWERS:
        writer.writerow([item])
'''

    @staticmethod
    def _reference_reconciliation(rows: list[dict[str, Any]], summary: dict[str, Any]) -> str:
        rows_json = json.dumps(rows)
        summary_json = json.dumps(summary, indent=2)
        return f'''import csv
import json
from pathlib import Path

ROWS = json.loads({rows_json!r})
SUMMARY = {summary_json}
COLUMNS = [
    "order_ref", "match_status", "matched_bank_trans_ids", "matched_tracking_ids",
    "total_bank_amount", "order_total", "amount_discrepancy", "match_confidence",
]

out_dir = Path("/app/output")
out_dir.mkdir(parents=True, exist_ok=True)
with (out_dir / "reconciliation.csv").open("w", newline="", encoding="utf-8") as f:
    writer = csv.DictWriter(f, fieldnames=COLUMNS)
    writer.writeheader()
    for row in sorted(ROWS, key=lambda r: r["order_ref"]):
        formatted = dict(row)
        for key in ("total_bank_amount", "order_total", "amount_discrepancy"):
            formatted[key] = f"{{float(formatted[key]):.2f}}"
        writer.writerow(formatted)
(out_dir / "summary.json").write_text(json.dumps(SUMMARY, indent=2) + "\\n", encoding="utf-8")
'''

    def get_difficulty_inputs(self, structure: DeepEngineeringStructure) -> dict[str, Any]:  # type: ignore[override]
        return {"task_type": structure.task_type, "base_difficulty": structure.params.get("difficulty", 9)}
