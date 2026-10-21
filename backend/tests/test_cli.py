import json
from pathlib import Path

import pytest

from urjanetra.cli import main


def test_cli_version(capsys: pytest.CaptureFixture[str]) -> None:
    exit_code = main(["--version"])

    assert exit_code == 0
    assert capsys.readouterr().out.strip() == "urjanetra 0.1.0"


def test_cli_openapi(tmp_path: Path) -> None:
    out = tmp_path / "openapi.json"

    exit_code = main(["openapi", "--out", str(out)])

    schema = json.loads(out.read_text(encoding="utf-8"))
    assert exit_code == 0
    assert "/api/sim/seek" in schema["paths"]
    assert b"\r\n" not in out.read_bytes()
