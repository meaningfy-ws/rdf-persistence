"""S5: every module below ``uml/`` is at most 300 lines, but those in ``OVERSIZED`` (PD-5).

``OVERSIZED`` starts as the seven modules of the module map and loses each one at its split.
"""

from pathlib import Path

import pytest

import rdf_persistence_generation.uml as uml_package

UML_DIR = Path(uml_package.__file__).parent
LIMIT = 300
OVERSIZED = frozenset(
    {
        "qea.py",
        "aggregates.py",
        "convert.py",
        "workflows.py",
        "classes.py",
        "conventions.py",
        "links.py",
    }
)


def _line_count(path: Path) -> int:
    return len(path.read_text(encoding="utf-8").splitlines())


def _too_long(root: Path, allowed: frozenset[str]) -> list[str]:
    """The modules below ``root`` over the limit and not allowed, by path relative to ``root``."""
    return sorted(
        name
        for path in root.rglob("*.py")
        if (name := path.relative_to(root).as_posix()) not in allowed and _line_count(path) > LIMIT
    )


@pytest.mark.parametrize(("lines", "flagged"), [(LIMIT + 1, ["x.py"]), (LIMIT, [])])
def test_the_rule_flags_a_module_over_the_limit_and_only_that(
    tmp_path: Path, lines: int, flagged: list[str]
) -> None:
    (tmp_path / "x.py").write_text("\n" * lines, encoding="utf-8")
    assert _too_long(tmp_path, frozenset()) == flagged, f"{lines} lines should give {flagged}"


def test_every_module_is_short_but_the_oversized_ones() -> None:
    assert not _too_long(UML_DIR, OVERSIZED), f"over {LIMIT} lines, split or list them"


def test_every_oversized_module_still_exists_and_is_still_over_the_limit() -> None:
    stale = sorted(
        name
        for name in OVERSIZED
        if not (UML_DIR / name).is_file() or _line_count(UML_DIR / name) <= LIMIT
    )
    assert not stale, f"drop from OVERSIZED, they are gone or short now: {stale}"
