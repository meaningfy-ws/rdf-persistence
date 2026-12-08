"""The react-layer story ledger gives every step a status and names tests that exist (react-layer 3.6)."""

import re
from pathlib import Path

import pytest

ROOT = Path(__file__).parents[3]
CHANGES = ROOT / "openspec" / "changes"
UI = ROOT / "tests" / "integration" / "ui"
STORIES = [f"S{n}" for n in range(1, 9)]
STATUSES = ("in the app", "elsewhere", "waits")
EPIC = re.compile(r"\bTC-\d|\bB\d+\b|\bDD-\d+")
NAMED = re.compile(r"`([^`]+?::[^`]+?)`")


def ledger_path() -> Path:
    """The ledger of the change, in `changes/` or, once archived, in `changes/archive/<date>-react-layer/`."""
    found = sorted(CHANGES.glob("react-layer/evidence/story-ledger.md")) or sorted(
        CHANGES.glob("archive/*-react-layer/evidence/story-ledger.md")
    )
    assert found, (
        f"no story-ledger.md under {CHANGES}/react-layer or {CHANGES}/archive/*-react-layer"
    )
    return found[-1]


def named_test_problem(name: str) -> str | None:
    """Why a named `<file>::<scenario or test>` does not resolve, or None."""
    file, _, title = name.partition("::")
    path = ROOT / file if "/" in file else UI / file
    if not path.is_file():
        return f"{name}: {path} does not exist"
    text = path.read_text(encoding="utf-8").lower()
    needles = (
        [f"scenario: {title}", f"scenario outline: {title}"]
        if path.suffix == ".feature"
        else [title]
    )
    found = any(n.lower() in text for n in needles)
    return None if found else f"{name}: {path.name} has no {needles[0]!r}"


def ledger_problems(text: str) -> list[str]:
    """Every defect of the ledger text: a story without a section, a step without a status or a proof."""
    problems = [f"{s} has no section" for s in STORIES if not re.search(rf"^## {s} ", text, re.M)]
    for row in (r for r in text.splitlines() if re.match(r"\| (?!Step\b|---)", r)):
        cells = [c.strip() for c in row.strip("|").split("|")]
        step, status, proof = cells[0], cells[1], cells[2]
        if not status.startswith(STATUSES):
            problems.append(f"{step!r}: status {status!r} is none of {STATUSES}")
        elif not status.startswith("waits"):
            names = NAMED.findall(proof)
            if not names and not EPIC.search(proof):
                problems.append(f"{step!r}: {status} but names no test and no EPIC")
            problems.extend(p for n in names if (p := named_test_problem(n)))
        elif not EPIC.search(proof) and "issue" not in proof:
            problems.append(f"{step!r}: waits but names no EPIC and no open issue")
    return problems


pytestmark = pytest.mark.spec(
    "rp-react-layer", "The layer is proved story by story on a real app", "the ledger is complete"
)


def test_every_step_of_the_ledger_has_a_status_and_a_proof_that_exists() -> None:
    problems = ledger_problems(ledger_path().read_text(encoding="utf-8"))
    assert not problems, "the ledger is incomplete:\n" + "\n".join(problems)


@pytest.mark.parametrize(
    ("row", "fragment"),
    [
        ("| Do it | unknown | `a.feature::x` | 0 |", "status 'unknown'"),
        ("| Do it | in the app | prose only | 0 |", "names no test and no EPIC"),
        ("| Do it | in the app | `s1_screens.feature::No such scenario` | 0 |", "has no"),
    ],
)
def test_a_bad_row_is_named(row: str, fragment: str) -> None:
    text = "\n".join(f"## {s} x" for s in STORIES) + "\n" + row
    assert any(fragment in p for p in ledger_problems(text)), f"{fragment!r} not reported"
