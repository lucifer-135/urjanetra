import json
from pathlib import Path

import pytest

from urjanetra.eval.evaluate import EvalResults, TargetResult, evaluate
from urjanetra.eval.report import write_report
from urjanetra.runtime.story import SeedReport

TARGET_IDS = ["R1", "R2", "R3", "R4", "R5", "R6", "R7"]


def sample_results() -> EvalResults:
    targets = [
        TargetResult(
            id=target_id,
            description=f"Ability {target_id}",
            value=1.0 / 3.0,
            unit="%",
            target="at most 10%",
            passed=target_id != "R4",
            details={"checked_days": 84.0},
        )
        for target_id in TARGET_IDS
    ]
    return EvalResults(seed=42, scenario="demo", code_version="0.1.0", targets=targets)


def test_report_files(tmp_path: Path) -> None:
    json_path, markdown_path = write_report(sample_results(), tmp_path)

    report = json.loads(json_path.read_text(encoding="utf-8"))
    markdown = markdown_path.read_text(encoding="utf-8")
    assert [target["id"] for target in report["targets"]] == TARGET_IDS
    assert all({"value", "target", "passed"} <= set(target) for target in report["targets"])
    assert report["seed"] == 42
    assert "seed 42" in markdown
    assert "assumed savings" in markdown
    assert "| R4 |" in markdown and "Not met" in markdown


def test_report_files_are_stable(tmp_path: Path) -> None:
    first = write_report(sample_results(), tmp_path / "first")
    second = write_report(sample_results(), tmp_path / "second")

    for one, other in zip(first, second, strict=True):
        assert one.read_bytes() == other.read_bytes()


@pytest.mark.slow
def test_report_has_all_targets(full_seed: SeedReport, tmp_path: Path) -> None:
    json_path, _ = write_report(evaluate(full_seed.story_path.parent), tmp_path)

    report = json.loads(json_path.read_text(encoding="utf-8"))
    assert [target["id"] for target in report["targets"]] == TARGET_IDS
    assert all({"value", "target", "passed"} <= set(target) for target in report["targets"])
    assert (report["seed"], report["scenario"]) == (42, "demo")


@pytest.mark.slow
def test_report_deterministic(full_seed: SeedReport, tmp_path: Path) -> None:
    data_dir = full_seed.story_path.parent
    first, _ = write_report(evaluate(data_dir), tmp_path / "first")
    second, _ = write_report(evaluate(data_dir), tmp_path / "second")

    assert first.read_bytes() == second.read_bytes()


@pytest.mark.slow
def test_targets_pass(full_seed: SeedReport) -> None:
    results = evaluate(full_seed.story_path.parent)

    failed = {t.id: (t.value, t.target, t.details) for t in results.targets if not t.passed}
    assert failed == {}
