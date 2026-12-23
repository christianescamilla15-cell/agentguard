"""docs/reglas.md is this project's gate: which test holds each rule. Here the map answers to the code."""

from __future__ import annotations

import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def test_the_map_of_rules_cites_every_test_and_none_that_does_not_exist():
    cited = re.findall(r"`tests/(\w+\.py)::(\w+)`", (ROOT / "docs" / "reglas.md").read_text(encoding="utf-8"))
    written = {(file.name, name) for file in (ROOT / "tests").glob("test_*.py")
               for name in re.findall(r"^def (test_\w+)", file.read_text(encoding="utf-8"), re.MULTILINE)}
    assert set(cited) == written
