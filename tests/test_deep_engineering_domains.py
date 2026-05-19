import json
import zipfile

from axiombench.export.task_folder_exporter import TaskFolderExporter
from axiombench.generators.deep_engineering_generator import DeepEngineeringGenerator
from axiombench.schema import GoldenResponse, Task, Verification
from axiombench.solvers.deep_engineering_solver import DeepEngineeringSolver
from axiombench.verifiers.deep_engineering_verifier import DeepEngineeringVerifier


def test_deep_domains_generate_solve_verify_and_explain_hardness():
    solver = DeepEngineeringSolver()
    verifier = DeepEngineeringVerifier()

    for category in ("chemistry", "polymorph", "computer_science", "engineering"):
        generator = DeepEngineeringGenerator(category)
        structure = generator.generate_structure()
        answer = solver.solve(structure)
        prompt = generator.render_prompt(structure)

        assert structure.category == category
        assert verifier.verify(structure, answer)
        assert "Why this prompt is hard" in prompt
        assert "Why this is a good prompt" in prompt
        assert "Deliverable" in prompt or "Output file" in prompt
        assert structure.params["why_hard"] in prompt
        assert structure.assets
        assert generator.render_reference_code(structure)
        assert len(prompt) <= 12000


def test_deep_engineering_task_folder_contains_packaged_resources(tmp_path):
    generator = DeepEngineeringGenerator("engineering")
    structure = generator.generate_structure()
    answer = DeepEngineeringSolver().solve(structure)
    prompt = generator.render_prompt(structure)
    reference_code = generator.render_reference_code(structure)

    task = Task(
        id="deep-export-test",
        category="engineering",
        difficulty=10,
        prompt=prompt,
        reference_code=reference_code,
        language="python",
        assets=structure.assets,
        golden_response=GoldenResponse(answer=str(answer), reasoning=["Computed by solver."]),
        verification=Verification(method="solver_verification", metadata={}),
    )

    folder = TaskFolderExporter(datasets_dir=str(tmp_path)).export(
        task, structure=structure, solver_answer=answer
    )

    for filename in (
        "prompt.txt",
        "resources.zip",
        "sources.txt",
        "golden_response.txt",
        "golden_response.json",
        "details.txt",
        "dataset.json",
        "solution.py",
        "specimen_metadata.json",
    ):
        assert (folder / filename).exists(), filename
    assert (folder / "expected_outputs" / "results.json").exists()
    assert json.loads((folder / "golden_response.json").read_text()) == answer
    assert json.loads((folder / "expected_outputs" / "results.json").read_text()) == answer

    with zipfile.ZipFile(folder / "resources.zip") as zf:
        names = set(zf.namelist())
        assert "resources_manifest.json" in names
        assert "sources.txt" in names
        assert set(structure.assets).issubset(names)
        manifest = json.loads(zf.read("resources_manifest.json"))
        assert manifest["expected_location"] == "/app/data/"


def test_engineering_verifier_uses_assets_not_hidden_params():
    generator = DeepEngineeringGenerator("engineering")
    structure = generator.generate_structure()
    answer = DeepEngineeringSolver().solve(structure)

    structure.params["true_x_c_m"] = 0.93
    structure.params["true_K_theta_Nm_per_rad"] = 1234.0
    structure.params["true_eta"] = 0.019

    assert DeepEngineeringVerifier().verify(structure, answer)


def test_task_folder_export_without_solver_answer_still_writes_expected_outputs(tmp_path):
    generator = DeepEngineeringGenerator("engineering")
    structure = generator.generate_structure()
    answer = DeepEngineeringSolver().solve(structure)
    task = Task(
        id="deep-export-no-solver-answer",
        category="engineering",
        difficulty=10,
        prompt=generator.render_prompt(structure),
        reference_code=generator.render_reference_code(structure),
        language="python",
        assets=structure.assets,
        golden_response=GoldenResponse(answer=str(answer), reasoning=["Computed by solver."]),
        verification=Verification(method="solver_verification", metadata={}),
    )

    folder = TaskFolderExporter(datasets_dir=str(tmp_path)).export(task)

    assert json.loads((folder / "golden_response.json").read_text()) == answer
    assert json.loads((folder / "expected_outputs" / "results.json").read_text()) == answer