from pathlib import Path

import pytest
import yaml

from urjanetra.workflow.catalogue import CatalogueError, Touch, load_catalogue


def test_catalogue_loads() -> None:
    catalogue = load_catalogue()

    assert sorted(catalogue, key=lambda code: int(code[1:])) == [f"A{n}" for n in range(1, 13)]
    assert catalogue["A2"].level == "auto"
    assert catalogue["A8"].touches == frozenset({Touch.UTILITY_INTERLOCK})
    assert "safety_interlocks" in catalogue["A8"].checks


def test_catalogue_rejects_auto_furnace(tmp_path: Path) -> None:
    packaged = Path(__file__).parents[2] / "src/urjanetra/config/actions.yaml"
    document = yaml.safe_load(packaged.read_text(encoding="utf-8"))
    document["actions"]["A3"]["level"] = "auto"
    changed = tmp_path / "actions.yaml"
    changed.write_text(yaml.safe_dump(document), encoding="utf-8")

    with pytest.raises(CatalogueError, match="A3"):
        load_catalogue(changed)
