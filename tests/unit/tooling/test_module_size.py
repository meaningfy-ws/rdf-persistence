"""The size guard: a module holds at most 300 lines, unless listed with a ceiling or exempt (DEC-2 to DEC-4).

Reads both packages by path and imports neither. ``CEILINGS`` holds the modules over the limit, each
at the lines it had when the guard came; a listed module may not grow, and leaves the list when it
is split to 300 or fewer. A module of a ``generated`` package is not counted.
"""

from collections.abc import Mapping
from pathlib import Path
from typing import Final

import pytest

pytestmark = pytest.mark.spec("rp-developer-checks", "A module holds at most 300 lines")

REPO = Path(__file__).resolve().parents[3]
PACKAGES: Final = (
    "rdf_persistence",
    "rdf_persistence_generation",
    "test-control/rdf_persistence_test_control",
)
LIMIT: Final = 300

CEILINGS: Final[Mapping[str, int]] = {
    "rdf_persistence/schema/services/schema_families.py": 309,  # +14 model-extension 3.2: extension_of and its documentation, the one reading of a declared extension (D-9, D-20)
    "rdf_persistence/persistence/services/cascade.py": 334,  # +34 delete-with-referenced 1.4: the swept parts, their targets and the kept ones (D-3 to D-5)
    "rdf_persistence/api/entrypoints/kit.py": 659,  # +1 mcp-surface stage 3: the MCP write tools' wiring; split-the-api-kit stage 2: the face of its parts (D-2); +11 write_all, +4 require_tenant_restorer, split-the-api-kit DD-23; +19 upload and content (D-9, task 5.2), less remove_with_files' docstring, which is the part's; +17 search, search DD-8 and DD-9; +26 authorise_related and its docstring (react-layer DD-12 B); +5 assignable, collaboration-for-clients D-2; +24 change_document, file-routes-per-class D-13
    "rdf_persistence/api/entrypoints/kit_wiring.py": 312,  # +4 gated-sparql-graphql 1.5: the sparql part and its two imports; +2split-the-themes 4.2: the rule types and the validators come from two modules; +5 file-routes-per-class 2.6 after the merge of develop's sessions= block: the files= keyword of the two validator registries, formatted over three lines each; +1 split-the-themes 3.1: the Iris import goes one line per part
    "rdf_persistence/api/entrypoints/problems.py": 410,
    "rdf_persistence/api/entrypoints/route_assembly.py": 304,  # +2 gated-sparql-graphql 2.5: the graphql route's import and its call; +2gated-sparql-graphql 1.6: the sparql route's import and its call
    "rdf_persistence/api/services/aggregates.py": 563,  # +33 the references of a body checked inside the write's transaction, #932; +1 robustness-at-run-time C1: the stored class is checked before a rule decodes it; +9 robustness-at-run-time 2.1: the session passed to the helpers and _planning_read (D-4, DD-13); +59 fine-grained-access 2.1: a replace is parsed, completed, then validated (D-5): _replace_triples, _completed, _validated and their documentation
    "rdf_persistence/api/services/documents.py": 315,  # +5 references_in and its generated import, #932
    "rdf_persistence/collaboration/services/collaboration.py": 338,  # model-extension 2.2 (one line more after merging develop): Collaboration.history, its checks and its documentation (D-6, D-20); the body is in aggregate_activities.py; +3 model-extension 3.4: Collaboration.comment's fields and the models Discussion takes (D-9, O-1 a); +9 listing-query-cost 1.6: Collaboration.member_source
    "rdf_persistence/persistence/services/session.py": 713,  # +15 listing-query-cost 1.4: head_graph, the delegate and its documentation (D-3); the query is in head_reads.py; +13 model-extension 2.1: Session.history, the delegate and its documentation (D-6, D-20); was 626; to its count, enforcement-in-the-core DD-34; +27 fine-grained-access: stored_graph, the filtered get_graph and their documentation (DD-3), the KeyReads delegate; +28 fine-grained-access 2.1: completed (D-5, DD-16) and its documentation; +1 robustness-at-run-time 2.1: completed takes the caller's own read of the stored graph (DD-12)
}
EXEMPT: Final[Mapping[str, str]] = {
    "rdf_persistence/__init__.py": "the table of the library's public names, one line each (DEC-4)",
}


def counted(root: Path) -> dict[str, int]:
    """Lines of every module of both packages under ``root``, by POSIX path, skipping ``generated``."""
    return {
        path.relative_to(root).as_posix(): len(path.read_text(encoding="utf-8").splitlines())
        for package in PACKAGES
        for path in sorted((root / package).rglob("*.py"))
        if "generated" not in path.relative_to(root).parts
    }


def size_problems(
    lines: Mapping[str, int], ceilings: Mapping[str, int], exempt: Mapping[str, str]
) -> list[str]:
    """One sentence per breach, sorted: over the limit, over a ceiling, stale, or gone."""
    problems = []
    for name, count in lines.items():
        if name in exempt:
            continue
        if name not in ceilings:
            if count > LIMIT:
                problems.append(f"{name}: {count} lines, over {LIMIT}: split it by concern")
        elif count <= LIMIT:
            problems.append(f"{name}: {count} lines, at or under {LIMIT}: drop it from CEILINGS")
        elif count > ceilings[name]:
            problems.append(
                f"{name}: {count} lines, over its ceiling {ceilings[name]}: split it, or raise the ceiling in this diff"
            )
    problems += [f"{name}: gone: drop it from CEILINGS" for name in ceilings if name not in lines]
    problems += [f"{name}: gone: drop it from EXEMPT" for name in exempt if name not in lines]
    return sorted(problems)


def _write(root: Path, name: str, lines: int) -> None:
    path = root / name
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("\n" * lines, encoding="utf-8")


@pytest.mark.spec(
    "rp-developer-checks", "A module holds at most 300 lines", "a new module over the limit"
)
@pytest.mark.spec(
    "rp-developer-checks", "A module holds at most 300 lines", "a module at the limit"
)
@pytest.mark.spec(
    "rp-developer-checks",
    "A module holds at most 300 lines",
    "a module of the test-control distribution over the limit",
)
@pytest.mark.parametrize(
    ("package", "lines", "problems"),
    [
        ("test-control/rdf_persistence_test_control", 300, []),
        (
            "test-control/rdf_persistence_test_control",
            301,
            [
                "test-control/rdf_persistence_test_control/big.py: 301 lines, over 300: split it by concern"
            ],
        ),
        ("rdf_persistence", 300, []),
        (
            "rdf_persistence",
            301,
            ["rdf_persistence/big.py: 301 lines, over 300: split it by concern"],
        ),
        ("rdf_persistence_generation", 300, []),
        (
            "rdf_persistence_generation",
            301,
            ["rdf_persistence_generation/big.py: 301 lines, over 300: split it by concern"],
        ),
    ],
)
def test_g1_a_module_not_listed_is_flagged_over_300_and_not_at_300(
    tmp_path: Path, package: str, lines: int, problems: list[str]
) -> None:
    _write(tmp_path, f"{package}/big.py", lines)
    assert size_problems(counted(tmp_path), {}, {}) == problems, f"{lines} lines in {package}"


@pytest.mark.spec(
    "rp-developer-checks",
    "A module holds at most 300 lines",
    "a listed module grows past its ceiling",
)
@pytest.mark.spec(
    "rp-developer-checks", "A module holds at most 300 lines", "a listed module that was split"
)
@pytest.mark.parametrize(
    ("lines", "problems"),
    [
        (2188, []),
        (
            2189,
            [
                "rdf_persistence/s.py: 2189 lines, over its ceiling 2188: split it, or raise the ceiling in this diff"
            ],
        ),
        (300, ["rdf_persistence/s.py: 300 lines, at or under 300: drop it from CEILINGS"]),
    ],
)
def test_g2_a_listed_module_is_flagged_over_its_ceiling_and_not_at_it(
    tmp_path: Path, lines: int, problems: list[str]
) -> None:
    _write(tmp_path, "rdf_persistence/s.py", lines)
    assert size_problems(counted(tmp_path), {"rdf_persistence/s.py": 2188}, {}) == problems, (
        f"{lines} lines"
    )


@pytest.mark.spec(
    "rp-developer-checks", "A module holds at most 300 lines", "a listed module that was split"
)
@pytest.mark.parametrize(
    ("ceilings", "exempt", "problems"),
    [
        (
            {"rdf_persistence/gone.py": 400},
            {},
            ["rdf_persistence/gone.py: gone: drop it from CEILINGS"],
        ),
        (
            {},
            {"rdf_persistence/gone.py": "why"},
            ["rdf_persistence/gone.py: gone: drop it from EXEMPT"],
        ),
        ({"rdf_persistence/here.py": 400}, {}, []),
    ],
)
def test_g3_a_listed_or_exempt_path_that_is_gone_is_flagged_stale(
    tmp_path: Path, ceilings: dict[str, int], exempt: dict[str, str], problems: list[str]
) -> None:
    _write(tmp_path, "rdf_persistence/here.py", 400)
    listed = {"rdf_persistence/here.py": 400, **ceilings}
    assert size_problems(counted(tmp_path), listed, exempt) == problems, "the stale entry is named"


def test_g4_the_real_tree_has_no_size_problem() -> None:
    lines = counted(REPO)
    assert not size_problems(lines, CEILINGS, EXEMPT), "fix each, measured lines: " + str(
        {p: lines.get(p) for p in sorted(CEILINGS)}
    )


@pytest.mark.spec(
    "rp-package-boundaries",
    "A split of the generator leaves its generated files unchanged",
    "the size guard after the last stage",
)
def test_g6_no_generator_module_is_listed_in_the_ceilings() -> None:
    listed = [path for path in CEILINGS if path.startswith("rdf_persistence_generation/")]
    assert not listed, "every generator module is at most 300 lines: " + str(listed)


@pytest.mark.spec("rp-developer-checks", "A module holds at most 300 lines", "a generated module")
@pytest.mark.spec("rp-developer-checks", "A module holds at most 300 lines", "an exempt module")
def test_g5_a_generated_module_is_not_counted_and_the_exempt_one_is_not_named(
    tmp_path: Path,
) -> None:
    _write(tmp_path, "rdf_persistence/core/domain/generated/rp_core.py", 1135)
    _write(tmp_path, "rdf_persistence/__init__.py", 514)
    found = counted(tmp_path)
    assert "rdf_persistence/core/domain/generated/rp_core.py" not in found, "generated is skipped"
    assert size_problems(found, {}, {"rdf_persistence/__init__.py": "table"}) == [], "exempt passes"
