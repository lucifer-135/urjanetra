"""Writes the evaluation as results.json and a readable results.md."""

import json
from dataclasses import asdict
from pathlib import Path

from urjanetra.eval.evaluate import EvalResults

JSON_FILE = "results.json"
MARKDOWN_FILE = "results.md"
# Enough digits for every target; fewer keeps the committed files readable.
DECIMALS = 4
METHOD = (
    (
        "- The story is the simulated plant Demo Foundry A over 112 days (16 weeks): baseline "
        "learning in weeks 1–4, improvements in weeks 5–16."
    ),
    (
        "- The counterfactual is the same plant with the same seed, no scripted events and no "
        "decisions. True avoided energy is the counterfactual's energy minus the story's."
    ),
    "- The simulator's answer key (true losses and events) is read only by the evaluation.",
    "- Every value is a simulation result. None of it is measured at a real plant.",
)
NOTES = (
    (
        "- R3 compares the warning with the day the worn bearing reaches the alarm level if it "
        "is not repaired (the scenario's alarm day). The counterfactual run has no events, so "
        "this day stands in for it."
    ),
    (
        "- R4 is measured over the planned days together: furnace energy in peak hours divided "
        "by furnace energy on every day that ran on an approved melting plan. The highest single "
        "day is listed in the details."
    ),
    (
        "- R7 follows from the assumed savings in the simulator's calibration, so it is a "
        "simulation result, not proof of savings at a real plant. A production date is verified "
        "at 06:00 the next day, so the last story day (112) is not verified and weeks 13–16 "
        "have 27 verified days."
    ),
)


def write_report(results: EvalResults, out_dir: Path) -> tuple[Path, Path]:
    """Write results.json and results.md to `out_dir`; the same results give the same bytes."""
    out_dir.mkdir(parents=True, exist_ok=True)
    json_path, markdown_path = out_dir / JSON_FILE, out_dir / MARKDOWN_FILE
    report = _rounded(asdict(results))
    text = json.dumps(report, indent=2, sort_keys=True, ensure_ascii=False) + "\n"
    # LF line endings on every platform, so the committed files do not change with the OS.
    json_path.write_text(text, encoding="utf-8", newline="\n")
    markdown_path.write_text(_markdown(results), encoding="utf-8", newline="\n")
    return json_path, markdown_path


def _markdown(results: EvalResults) -> str:
    met = sum(target.passed for target in results.targets)
    summary = (
        f"Measured by `urjanetra eval` on the simulated story (scenario {results.scenario}, "
        f"seed {results.seed}, code version {results.code_version}). "
        f"{met} of {len(results.targets)} targets are met."
    )
    lines = [
        "# UrjaNetra results: targets R1–R7",
        "",
        summary,
        "",
        "## Method",
        "",
        *METHOD,
        "",
        "## Results",
        "",
        "| ID | Ability tested | Value | Target | Result |",
        "|---|---|---|---|---|",
    ]
    for target in results.targets:
        result = "Met" if target.passed else "Not met"
        lines.append(
            f"| {target.id} | {target.description} | {target.value:.2f} {target.unit} | "
            f"{target.target} | {result} |"
        )
    lines += ["", "## Details", ""]
    for target in results.targets:
        lines.append(f"**{target.id} {target.description}**")
        lines.append("")
        lines += [f"- {name}: {value:.2f}" for name, value in sorted(target.details.items())]
        lines.append("")
    lines += ["## Notes", "", *NOTES, ""]
    return "\n".join(lines)


def _rounded(value: object) -> object:
    if isinstance(value, float):
        return round(value, DECIMALS)
    if isinstance(value, dict):
        return {key: _rounded(item) for key, item in value.items()}
    if isinstance(value, list):
        return [_rounded(item) for item in value]
    return value
