"""The project IRI check (generation-across-targets D-3, D-6; error matrix E-4 to E-8, E-18, E-20; test T4).

Each row writes small schemas under ``tmp_path`` and loads them as the targets' views: an IRI that
names two classes, a class and a slot, a slot and a value, or slots of two ranges is refused, once.
"""

from dataclasses import dataclass, field
from pathlib import Path

import pytest
import yaml

from rdf_persistence.schema.services.schema import load_schema
from rdf_persistence_generation.checks.project_iris import iri_index, project_iri_problems
from rdf_persistence_generation.generated.rp_generation import HardRule

pytestmark = pytest.mark.spec(
    "rp-generation",
    "One IRI names one element across a project's targets",
    "a module shared by two targets",
)

NS = "http://example.org/"
HINT = ": give each its own IRI, or import one module from the other"


def _plan_item(uri: str = "ex:PlanItem") -> dict:
    return {"classes": {"PlanItem": {"class_uri": uri}}}


@dataclass(frozen=True)
class Case:
    """Modules by relative file name (a partial schema each), the files that are targets, and the one line expected."""

    name: str
    modules: dict[str, dict]
    roots: tuple[str, ...]
    expected: str | None  # the message of the one problem; None when the check passes
    element: str = f"{NS}PlanItem"
    imports: dict[str, list[str]] = field(default_factory=dict)


def _slot(range_: str | None, uri: str = "ex:tag") -> dict:
    return {"slot_uri": uri, **({"range": range_} if range_ else {})}


CASES = (
    Case(
        "E-4 one class IRI in two targets",
        {"a.yaml": _plan_item(), "b.yaml": _plan_item()},
        ("a.yaml", "b.yaml"),
        f"names the class PlanItem of a.yaml; the class PlanItem of b.yaml{HINT}",
    ),
    Case(
        "E-4 the second imports the first: one entry",
        {"a.yaml": _plan_item(), "b.yaml": {}},
        ("b.yaml",),
        None,
        imports={"b.yaml": ["a"]},
    ),
    Case(
        "E-5 a module shared by two views counts once",
        {"a.yaml": _plan_item(), "b.yaml": {}, "c.yaml": {}},
        ("b.yaml", "c.yaml"),
        None,
        imports={"b.yaml": ["a"], "c.yaml": ["a"]},
    ),
    Case(
        "E-6 a slot and a value on one IRI",
        {
            "a.yaml": {
                "slots": {"open": _slot("string", "ex:Open")},
                "enums": {"State": {"permissible_values": {"Open": {"meaning": "ex:Open"}}}},
            }
        },
        ("a.yaml",),
        f"names the slot open of a.yaml; the value State.Open of a.yaml{HINT}",
        element=f"{NS}Open",
    ),
    Case(
        "E-7 two slots, one range, two names",
        {"a.yaml": {"slots": {"release_tag": _slot("string"), "tag": _slot("string")}}},
        ("a.yaml",),
        None,
        element=f"{NS}tag",
    ),
    Case(
        "two slots of two ranges",
        {"a.yaml": {"slots": {"release_tag": _slot("string"), "tag": _slot("integer")}}},
        ("a.yaml",),
        f"names the slot release_tag of a.yaml; the slot tag of a.yaml{HINT}",
        element=f"{NS}tag",
    ),
    Case(
        "a missing range is the defining module's default_range",
        {
            "a.yaml": {"slots": {"tag": _slot(None)}, "default_range": "integer"},
            "b.yaml": {"slots": {"tag": _slot("integer")}},
        },
        ("a.yaml", "b.yaml"),
        None,
        element=f"{NS}tag",
    ),
    Case(
        "E-8 a clash with a technical module passes",
        {"a.yaml": {**_plan_item(), "module_kind": "Technical"}, "b.yaml": _plan_item()},
        ("a.yaml", "b.yaml"),
        None,
    ),
    Case(
        "E-18 two classes on one IRI in one module",
        {
            "a.yaml": {
                "classes": {
                    "One": {"class_uri": "ex:PlanItem"},
                    "Two": {"class_uri": "ex:PlanItem"},
                }
            }
        },
        ("a.yaml",),
        f"names the class One of a.yaml; the class Two of a.yaml{HINT}",
    ),
    Case(
        "E-20 a module outside the base is named by its id",
        {"proj/a.yaml": _plan_item(), "tk/a.yaml": _plan_item()},
        ("proj/a.yaml", "tk/a.yaml"),
        f"names the class PlanItem of a.yaml; the class PlanItem of {NS}tk/a{HINT}",
    ),
    Case(
        "D-6 linkml:Any repeated is no clash",
        {
            "a.yaml": {"classes": {"Any": {"class_uri": "linkml:Any"}}},
            "b.yaml": {"classes": {"Any": {"class_uri": "linkml:Any"}}},
        },
        ("a.yaml", "b.yaml"),
        None,
        element="https://w3id.org/linkml/Any",
    ),
    Case(
        "two identifier slots of two ranges on one IRI pass",
        {
            "a.yaml": {"slots": {"tag": {**_slot("string"), "identifier": True}}},
            "b.yaml": {"slots": {"tag": {**_slot("integer"), "identifier": True}}},
        },
        ("a.yaml", "b.yaml"),
        None,
        element=f"{NS}tag",
    ),
    Case(
        "two enums whose values share one meaning pass",
        {
            "a.yaml": {"enums": {"One": {"permissible_values": {"Open": {"meaning": "ex:Open"}}}}},
            "b.yaml": {"enums": {"Two": {"permissible_values": {"Open": {"meaning": "ex:Open"}}}}},
        },
        ("a.yaml", "b.yaml"),
        None,
        element=f"{NS}Open",
    ),
    Case(
        "a missing range in two modules takes each one's default_range",
        {
            "a.yaml": {"slots": {"tag": _slot(None)}},
            "b.yaml": {"slots": {"tag": _slot(None)}, "default_range": "integer"},
        },
        ("a.yaml", "b.yaml"),
        f"names the slot tag of a.yaml; the slot tag of b.yaml{HINT}",
        element=f"{NS}tag",
    ),
)


def _write(folder: Path, relative: str, case: Case) -> Path:
    body = dict(case.modules[relative])
    stem = relative.removesuffix(".yaml")
    kind = body.pop("module_kind", None)
    default_range = body.pop("default_range", "string")
    schema = {
        "id": f"{NS}{stem}",
        "name": stem.replace("/", "_"),
        "prefixes": {"ex": NS, "linkml": "https://w3id.org/linkml/"},
        "default_prefix": "ex",
        "default_range": default_range,
        "imports": case.imports.get(relative, []),
        **({"annotations": {"module_kind": kind}} if kind else {}),
        **body,
    }
    path = folder / relative
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(yaml.safe_dump(schema))
    return path


def _views(tmp_path: Path, case: Case):
    paths = {name: _write(tmp_path, name, case) for name in case.modules}
    return [load_schema(paths[root]) for root in case.roots]


@pytest.mark.spec(
    "rp-generation",
    "One IRI names one element across a project's targets",
    "one class IRI in two value targets",
)
@pytest.mark.spec(
    "rp-generation",
    "One IRI names one element across a project's targets",
    "two classes on one IRI inside one target",
)
@pytest.mark.spec(
    "rp-generation",
    "One IRI names one element across a project's targets",
    "a module shared by two targets",
)
@pytest.mark.spec(
    "rp-generation",
    "One IRI names one element across a project's targets",
    "a slot in one target and an enum value in another",
)
@pytest.mark.spec(
    "rp-generation",
    "One IRI names one element across a project's targets",
    "one property under two names",
)
@pytest.mark.spec(
    "rp-generation",
    "One IRI names one element across a project's targets",
    "one property with two ranges",
)
@pytest.mark.spec(
    "rp-generation", "One IRI names one element across a project's targets", "technical modules"
)
@pytest.mark.parametrize("case", CASES, ids=lambda case: case.name)
def test_project_iri_check_refuses_a_clash_once_and_passes_the_rest(
    case: Case, tmp_path: Path
) -> None:
    base = tmp_path / "proj" if any(name.startswith("proj/") for name in case.modules) else tmp_path
    problems = project_iri_problems(_views(tmp_path, case), base)
    if case.expected is None:
        assert problems == [], f"{case.name}: no problem expected, got {problems}"
        return
    assert len(problems) == 1, f"{case.name}: one problem per IRI, got {problems}"
    problem = problems[0]
    assert problem.rule == HardRule.PROJECT_IRI.value, f"{case.name}: the rule is project_iri"
    assert problem.element == case.element, f"{case.name}: the problem names the IRI"
    assert problem.message == case.expected, f"{case.name}: the message reads as D-3 gives it"


def test_an_index_entry_names_its_fields(tmp_path: Path) -> None:
    (entry,) = iri_index(_views(tmp_path, CASES[2]))[f"{NS}PlanItem"]
    assert (entry.kind, entry.name, entry.slot_range) == ("class", "PlanItem", ""), (
        "a class entry reads by field name, with no slot range"
    )
    assert entry.file.endswith("a.yaml"), "the entry carries the file of its module"


def test_the_index_counts_a_module_of_two_closures_once(tmp_path: Path) -> None:
    case = CASES[2]
    index = iri_index(_views(tmp_path, case))
    assert len(index[f"{NS}PlanItem"]) == 1, (
        "one entry for the class, though two views reach its module"
    )
