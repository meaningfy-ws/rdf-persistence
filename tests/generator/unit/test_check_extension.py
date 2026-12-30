"""The extension check (model-extension D-7, rules E1 to E9) and the project IRI exemption (TC-3.2-1 to 11).

Each row writes a small schema under ``tmp_path`` that imports the toolkit's discussion module and
declares a class extending ``Comment``; the check reads it as a view.
"""

from collections.abc import Callable
from pathlib import Path

import pytest
import yaml

from rdf_persistence.schema.services.schema import load_schema
from rdf_persistence_generation.checks.extension import extension_problems
from rdf_persistence_generation.checks.project_iris import project_iri_problems

PREFIXES = {
    "ex": "https://example.org/ns/rev#",
    "oa": "http://www.w3.org/ns/oa#",
    "linkml": "https://w3id.org/linkml/",
}
IMPORTS = ["linkml:types", "rdf_persistence/model/rp_discussion"]


def _extension(**fields: object) -> dict:
    """Worked example 3's ``ReviewComment``, with ``fields`` replacing or adding its keys."""
    return {
        "title": "Review comment",
        "description": "A comment with a severity.",
        "is_a": "Comment",
        "class_uri": "oa:Annotation",
        "annotations": {"rp_extends": "Comment"},
        "slots": ["severity"],
        **fields,
    }


def _module(
    name: str, classes: dict, slots: dict | None = None, imports: list | None = None
) -> dict:
    return {
        "id": f"https://example.org/ns/{name}",
        "name": name,
        "title": name,
        "description": f"The {name} module.",
        "prefixes": PREFIXES,
        "default_prefix": "ex",
        "default_range": "string",
        "imports": imports or IMPORTS,
        "classes": classes,
        "slots": slots
        if slots is not None
        else {"severity": {"slot_uri": "ex:severity", "description": "How bad."}},
    }


def _view(tmp_path: Path, *modules: dict):
    """The modules written to ``tmp_path`` (the last is the root, importing the others); the root's view."""
    for module in modules:
        (tmp_path / f"{module['name']}.yaml").write_text(yaml.safe_dump(module), encoding="utf-8")
    return load_schema(tmp_path / f"{modules[-1]['name']}.yaml")


def _valid() -> dict:
    return _module("rev", {"ReviewComment": _extension()})


def _with_class(**fields: object) -> Callable[[], dict]:
    return lambda: _module("rev", {"ReviewComment": _extension(**fields)})


def _own_slot_required() -> dict:
    module = _valid()
    module["slots"]["severity"]["required"] = True
    return module


def _own_slot_reuses_iri() -> dict:
    module = _module("rev", {"ReviewComment": _extension(slots=["note"])})
    module["slots"] = {"note": {"slot_uri": "oa:bodyValue", "description": "A note."}}
    return module


def _three_defects_of_e5() -> dict:
    module = _own_slot_required()
    cls = module["classes"]["ReviewComment"]
    cls["slot_usage"] = {"body_value": {"description": "Narrowed."}}
    cls["annotations"]["rp_path"] = "x"
    return module


def _a_mixin_and_abstract() -> dict:
    return _module("rev", {"ReviewComment": _extension(mixins=["Described"], abstract=True)})


def _ghost() -> dict:
    module = _valid()
    module["classes"]["ReviewComment"]["annotations"]["rp_extends"] = "Ghost"
    return module


def _not_extensible() -> dict:
    module = _valid()
    cls = module["classes"]["ReviewComment"]
    cls.update(is_a="Activity", class_uri="prov:Activity")
    cls["annotations"]["rp_extends"] = "Activity"
    return module


def _remark(name: str = "Remark", **fields: object) -> Callable[[], dict]:
    """A comment class ``name`` of its own IRI and path beside a served ``Page`` and a pathless ``Middle``."""
    middle = {"is_a": "Comment", "class_uri": "ex:Middle"}
    page = {
        "class_uri": "ex:Page",
        "mixins": ["AggregateRoot"],
        "annotations": {"rp_path": "pages"},
    }
    remark = {
        "is_a": "Comment",
        "class_uri": "ex:Remark",
        "annotations": {"rp_path": "remarks"},
        **fields,
    }
    return lambda: _module("rev", {"Middle": middle, "Page": page, name: remark})


@pytest.mark.spec(
    "rp-generation", "A declared extension of a toolkit class is checked", "a valid extension"
)
def test_tc_3_2_1_a_valid_extension_has_no_problem(tmp_path: Path) -> None:
    problems = list(extension_problems(_view(tmp_path, _valid())))
    assert not problems, f"worked example 3 passes E1 to E8: {problems}"


@pytest.mark.spec(
    "rp-generation",
    "A declared extension of a toolkit class is checked",
    "an extension the generator refuses",
)
@pytest.mark.parametrize(
    ("build", "elements_and_rules"),
    [
        pytest.param(_ghost, [("ReviewComment", "E1")], id="TC-3.2-2-E1"),
        pytest.param(_not_extensible, [("ReviewComment", "E2")], id="TC-3.2-3-E2"),
        pytest.param(_with_class(is_a="Described"), [("ReviewComment", "E3")], id="TC-3.2-4-E3"),
        pytest.param(
            _with_class(class_uri="ex:ReviewComment"), [("ReviewComment", "E4")], id="TC-3.2-5-E4"
        ),
        pytest.param(_three_defects_of_e5, [("ReviewComment", "E5")] * 3, id="TC-3.2-6-E5"),
        pytest.param(_a_mixin_and_abstract, [("ReviewComment", "E5")] * 2, id="TC-3.2-6-E5-shape"),
        pytest.param(_own_slot_reuses_iri, [("ReviewComment", "E6")], id="TC-3.2-7-E6"),
        pytest.param(
            _with_class(annotations={}),
            [("ReviewComment", "E8")],
            id="TC-3.2-9-E8",
        ),
        pytest.param(_remark(), [("Remark", "E9")], id="E9-own-path"),
        pytest.param(
            _remark(annotations={"rp_path": "remarks", "database": "application"}),
            [],
            id="own-path-in-the-application-database-is-accepted",
        ),
        pytest.param(
            _remark("Anchor"),
            [("Anchor", "E9"), ("Comment", "E10")],
            id="E9-name-of-a-toolkit-class",
        ),
        pytest.param(_remark(is_a="Middle"), [("Remark", "E9")], id="E9-own-path-at-depth-two"),
        pytest.param(
            _remark(is_a="Page", mixins=["Comment"], annotations={}),
            [("Remark", "E9")],
            id="E9-path-of-a-served-ancestor",
        ),
        pytest.param(_remark(annotations={}), [], id="own-iri-and-no-path-is-accepted"),
        pytest.param(
            _remark("Comment", is_a="Page"),
            [],
            id="own-class-named-comment-and-one-below-it-are-accepted",
        ),
    ],
)
def test_an_extension_that_breaks_a_rule_is_refused_naming_class_and_rule(
    tmp_path: Path, build: Callable[[], dict], elements_and_rules: list[tuple[str, str]]
) -> None:
    problems = list(extension_problems(_view(tmp_path, build())))
    found = [(p.element, p.message.split()[0]) for p in problems]
    assert found == elements_and_rules, f"one problem each, naming class and rule: {problems}"


@pytest.mark.spec(
    "rp-generation",
    "A declared extension of a toolkit class is checked",
    "an extension the generator refuses",
)
def test_tc_3_2_8_a_second_extension_in_another_module_is_e7_naming_both(tmp_path: Path) -> None:
    first = _module("first", {"ReviewComment": _extension()})
    second = _module(
        "second",
        {"OtherComment": _extension(class_uri="oa:Annotation", slots=[])},
        slots={},
        imports=[*IMPORTS, "first"],
    )
    problems = list(extension_problems(_view(tmp_path, first, second)))
    assert [p.message.split()[0] for p in problems] == ["E7"], f"one E7: {problems}"
    both = {problems[0].element, *problems[0].message.split()}
    assert {"OtherComment", "ReviewComment"} <= both, "the problem names both extensions"


def _project(tmp_path: Path, *extra: str):
    classes = {"ReviewComment": _extension()}
    classes.update(
        {name: {"title": name, "description": name, "class_uri": "oa:Annotation"} for name in extra}
    )
    return _view(tmp_path, _module("rev", classes))


@pytest.mark.spec(
    "rp-generation",
    "One IRI names one element across a project's targets",
    "a module shared by two targets",
)
def test_tc_3_2_10_a_toolkit_class_and_its_extension_on_one_iri_are_no_clash(
    tmp_path: Path,
) -> None:
    problems = project_iri_problems([_project(tmp_path)], tmp_path)
    assert not problems, f"the declared pair is exempt: {problems}"


@pytest.mark.spec(
    "rp-generation",
    "One IRI names one element across a project's targets",
    "a module shared by two targets",
)
def test_tc_3_2_11_a_third_class_on_the_iri_still_clashes_naming_the_three(tmp_path: Path) -> None:
    problems = project_iri_problems([_project(tmp_path, "Stray")], tmp_path)
    assert len(problems) == 1, f"one clash: {problems}"
    for name in ("Comment", "ReviewComment", "Stray"):
        assert name in problems[0].message, f"the clash names {name}"
