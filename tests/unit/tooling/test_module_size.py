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
    "rdf_persistence/access/services/access.py": 476,  # +33 less readable_slots, enforcement-in-the-core DD-15, 1.4; +7 prohibited_targets, enforcement-followups #896; +7 grantable, #977
    "rdf_persistence/api/entrypoints/kit.py": 634,  # split-the-api-kit stage 2: the face of its parts (D-2); +11 write_all, +4 require_tenant_restorer, split-the-api-kit DD-23; +19 upload and content (D-9, task 5.2), less remove_with_files' docstring, which is the part's; +17 search, search DD-8 and DD-9; +26 authorise_related and its docstring (react-layer DD-12 B); +5 assignable, collaboration-for-clients D-2
    "rdf_persistence/api/entrypoints/problems.py": 410,
    "rdf_persistence/api/entrypoints/route_assembly.py": 303,  # +3 the assignable route mounted, collaboration-for-clients D-2
    "rdf_persistence/api/services/aggregates.py": 539,  # +1 robustness-at-run-time C1: the stored class is checked before a rule decodes it; +9 robustness-at-run-time 2.1: the session passed to the helpers and _planning_read (D-4, DD-13); +59 fine-grained-access 2.1: a replace is parsed, completed, then validated (D-5): _replace_triples, _completed, _validated and their documentation
    "rdf_persistence/api/services/documents.py": 310,
    "rdf_persistence/collaboration/services/aggregate_validators.py": 694,
    "rdf_persistence/collaboration/services/assignments.py": 378,  # +25 change_self, collaboration-for-clients D-1; +28 assignable_principals, collaboration-for-clients D-2
    "rdf_persistence/collaboration/services/collaboration.py": 367,  # was 337; +16 model-extension stage 1: anchor= and transaction= on comment (D-2, D-14); +14 take and drop, collaboration-for-clients D-1
    "rdf_persistence/collaboration/services/discussion.py": 462,  # +1 the audience refusal's docstring, #977; +17 comment decides with the caller's relations (react-layer DD-12 B, 95438fbd8); was 320; mint_iri to toolkit_writes, enforcement-in-the-core 2.4; +140 model-extension stage 1: anchor checks (D-2), joined transaction (D-14); a split is an open issue (D-17)
    "rdf_persistence/collaboration/services/reference_collections.py": 561,  # -26: rule_plan to collection_rules, DD-31; +17 fine-grained-access: the stored read for the cascade, the slot-rule reach
    "rdf_persistence/collaboration/services/workflows.py": 462,  # +8 react-layer stage 1
    "rdf_persistence/collaboration/services/write_guards.py": 461,  # -14: CollectionCheck to collection_check, DD-31; +5 fine-grained-access: the stored read
    "rdf_persistence/core/domain/sparql.py": 454,
    "rdf_persistence/iris/services/iris.py": 800,  # +15 account_of and the issuer and sub groups, collaboration-for-clients D-4
    # +1: the import of UnitOfWork from its own module (#862)
    "rdf_persistence/messaging/services/messagebus.py": 301,
    "rdf_persistence/migrations/services/migrations.py": 543,
    "rdf_persistence/persistence/services/listing.py": 331,  # was 579; split by concern (#862); was 353, typed_values moved out, any_of added: listing-queries D-5; was 334, D-8 nested_hops
    "rdf_persistence/persistence/services/mapper.py": 490,  # was 677; UnitOfWork to unit_of_work (#862); +46 model-extension stage 1: expanded, expand_iri (D-5, D-17)
    "rdf_persistence/persistence/services/transaction.py": 322,  # was 297, develop 299; +23 model-extension stage 1: collected_triples, removes, _require_open_of (D-14, D-17)
    "rdf_persistence/persistence/services/session.py": 681,  # was 626; to its count, enforcement-in-the-core DD-34; +27 fine-grained-access: stored_graph, the filtered get_graph and their documentation (DD-3), the KeyReads delegate; +28 fine-grained-access 2.1: completed (D-5, DD-16) and its documentation; +1 robustness-at-run-time 2.1: completed takes the caller's own read of the stored graph (DD-12)
    "rdf_persistence/schema/services/schema.py": 335,
    "rdf_persistence/schema/services/schema_structure.py": 702,
    "rdf_persistence/schema/services/vocabulary.py": 305,
    "rdf_persistence/tenancy/services/migration_runner.py": 338,
    "rdf_persistence/tenancy/services/tenancy.py": 1058,  # +1 UnitOfWork's import (#862); was 1072 (+23 robustness-at-run-time DD-7; +2 generator-boundary DD-5); store checks to store_wiring, enforcement-in-the-core 2.3, DD-29
    "rdf_persistence/tenancy/services/tenant_dump.py": 340,
    "rdf_persistence_generation/checks/boundary.py": 387,
    "rdf_persistence_generation/checks/hard.py": 678,
    "rdf_persistence_generation/extensions/asciidoc.py": 409,
    "rdf_persistence_generation/extensions/pydantic_split.py": 797,
    "rdf_persistence_generation/components.py": 348,  # +13 typed-ts-client stage 1 (DD-9: Any, required bookkeeping, abstract components); +21 react-layer DD-13 (a toolkit-written root shows its tracking); +6 #933 (the write form leaves out the toolkit-filled slots)
    "rdf_persistence_generation/extensions/typescript.py": 638,  # +30 react-layer stage 1; +13 typed-ts-client stage 1 (the client file, the one-value literal); +1 #933 (the write form leaves out the toolkit-filled slots)
    "rdf_persistence_generation/lock.py": 321,
    "rdf_persistence_generation/steps.py": 338,  # +2 react-layer stage 1; +17 generator-boundary stage 2: the policy step; +2 typed-ts-client stage 1 (the client file)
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
