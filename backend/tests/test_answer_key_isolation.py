from pathlib import Path

import urjanetra

# Only sim/ writes the answer key and only eval/ reads it (DECISIONS.md D02). This guard has
# nothing to scan until those packages exist, and starts protecting them as they are added.
GUARDED_PACKAGES = ("analytics", "workflow", "runtime", "api")


def test_answer_key_isolation() -> None:
    package_root = Path(urjanetra.__file__).parent
    offenders = [
        str(path.relative_to(package_root))
        for name in GUARDED_PACKAGES
        for path in (package_root / name).rglob("*.py")
        if "truth_" in path.read_text(encoding="utf-8")
    ]

    assert package_root.joinpath("sim").is_dir()
    assert offenders == []
