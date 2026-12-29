"""Rule E10 of the extension check (#1324): no class the tenant's routes serve holds a comment in its body.

Each row writes a schema with a served ``Page``, whose slot ``note`` ranges over ``Remark``, a class
below the toolkit's ``Comment`` with no path, and changes the part the row is about.
"""

from pathlib import Path

import pytest
import yaml

from rdf_persistence.schema.services.schema import load_schema
from rdf_persistence_generation.checks.extension import extension_problems
from rdf_persistence_generation.generated.rp_generation import CheckProblem
from tests.toy import TOY_SCHEMA

REQUIREMENT = "A served class holds no comment in its body"
HELD = pytest.mark.spec("rp-generation", REQUIREMENT, "a served class that holds a comment")
ACCEPTED = pytest.mark.spec("rp-generation", REQUIREMENT, "a slot that refers to a comment")

OWNED = {"annotations": {"owned": True}}
IN_BODY = {"inlined": True, **OWNED}
IN_LIST = {"multivalued": True, "inlined_as_list": True, **OWNED}
ROOT = {"mixins": ["AggregateRoot"]}
PAGE = {**ROOT, "slots": ["note"], "annotations": {"rp_path": "pages"}}
REMARK = {"is_a": "Comment"}
EXTENSION = {
    "is_a": "Comment",
    "class_uri": "oa:Annotation",
    "annotations": {"rp_extends": "Comment"},
}


def _problems(
    folder: Path, note: dict, classes: dict | None = None, slots: dict | None = None
) -> list[CheckProblem]:
    """What the check says of the model with ``note`` as the slot's fields, ``classes`` and ``slots`` added or replaced."""
    named = {"Remark": REMARK, "Page": PAGE, **(classes or {})}
    ranged = {"note": {"range": "Remark", **note}, **(slots or {})}
    module = {
        "id": "https://example.org/ns/pages",
        "name": "pages",
        "prefixes": {
            "ex": "https://example.org/ns/pages#",
            "oa": "http://www.w3.org/ns/oa#",
            "linkml": "https://w3id.org/linkml/",
        },
        "default_prefix": "ex",
        "default_range": "string",
        "imports": ["linkml:types", "rdf_persistence/model/rp_discussion"],
        "classes": {name: {"class_uri": f"ex:{name}", **cls} for name, cls in named.items()},
        "slots": {name: {"slot_uri": f"ex:{name}", **slot} for name, slot in ranged.items()},
    }
    path = folder / "pages.yaml"
    path.write_text(yaml.safe_dump(module), encoding="utf-8")
    return list(extension_problems(load_schema(path)))


@HELD
@pytest.mark.parametrize(
    ("holder", "comment", "model"),
    [
        pytest.param("Page", "Remark", {"note": IN_BODY}, id="one-value"),
        pytest.param("Page", "Remark", {"note": IN_LIST}, id="a-list"),
        pytest.param("Page", "Remark", {"note": OWNED}, id="owned-and-not-marked-inlined"),
        pytest.param(
            "Page",
            "Remark",
            {"note": {"inlined": True, "annotations": {"owned": True, "internal": True}}},
            id="an-internal-slot",
        ),
        pytest.param(
            "Page", "Comment", {"note": {"range": "Comment", **IN_BODY}}, id="the-toolkits-comment"
        ),
        pytest.param(
            "Page", "Remark", {"note": IN_BODY, "classes": {"Remark": EXTENSION}}, id="an-extension"
        ),
        pytest.param(
            "Page",
            "Remark",
            {"note": IN_BODY, "classes": {"Remark": {"mixins": ["Comment"]}}},
            id="a-comment-by-a-mixin",
        ),
        pytest.param(
            "Page",
            "Remark",
            {
                "note": IN_BODY,
                "classes": {"Middle": REMARK, "Remark": {"is_a": "Middle"}},
            },
            id="a-comment-at-depth-two",
        ),
        pytest.param(
            "Page",
            "Remark",
            {
                "note": {"range": "Entry", **IN_BODY},
                "classes": {"Entry": {"abstract": True}, "Remark": {**REMARK, "mixins": ["Entry"]}},
            },
            id="a-range-whose-one-kind-is-a-comment",
        ),
        pytest.param(
            "Page",
            "Remark",
            {
                "note": {
                    "range": None,
                    "any_of": [{"range": "Page"}, {"range": "Remark"}],
                    **IN_BODY,
                }
            },
            id="a-union-of-ranges",
        ),
        pytest.param(
            "Page",
            "Remark",
            {
                "note": IN_BODY,
                "classes": {
                    "Base": {**ROOT, "abstract": True, "slots": ["note"]},
                    "Page": {"is_a": "Base", "annotations": {"rp_path": "pages"}},
                },
            },
            id="an-inherited-slot",
        ),
        pytest.param(
            "Page",
            "Remark",
            {"note": {}, "classes": {"Page": {**PAGE, "slot_usage": {"note": IN_BODY}}}},
            id="slot-usage-that-owns-it",
        ),
        pytest.param(
            "Page",
            "Remark",
            {
                "note": {"range": "Part", **IN_BODY},
                "classes": {
                    "Part": {},
                    "Page": {**PAGE, "slot_usage": {"note": {"range": "Remark"}}},
                },
            },
            id="slot-usage-that-narrows-the-range",
        ),
        pytest.param(
            "SubPage",
            "Remark",
            {
                "note": IN_BODY,
                "classes": {
                    "Page": {**PAGE, "slots": []},
                    "SubPage": {"is_a": "Page", "slots": ["note"]},
                },
            },
            id="a-pathless-kind-of-a-served-class",
        ),
        pytest.param(
            "Page",
            "Remark",
            {
                "note": IN_BODY,
                "classes": {
                    "Page": {"slots": ["note"], "annotations": {"graph": "meta"}},
                },
            },
            id="the-tenant-root",
        ),
        pytest.param(
            "Section",
            "Remark",
            {
                "note": IN_BODY,
                "classes": {
                    "Page": {**PAGE, "slots": ["part"]},
                    "Part": {"slots": ["part", "section"]},
                    "Section": {"slots": ["note"]},
                },
                "slots": {
                    "part": {"range": "Part", **IN_BODY},
                    "section": {"range": "Section", **IN_LIST},
                },
            },
            id="through-owned-classes-one-of-which-holds-itself",
        ),
    ],
)
def test_a_served_class_that_holds_a_comment_is_refused(
    tmp_path: Path, holder: str, comment: str, model: dict
) -> None:
    problems = _problems(tmp_path, **model)
    assert [(p.element, p.message.split()[0]) for p in problems] == [(holder, "E10")], problems
    for needed in ("slot note", comment, "Page", "audience", "refer to the comment"):
        assert needed in problems[0].message, f"{needed} is not named in {problems[0].message}"


@pytest.mark.spec("rp-generation", REQUIREMENT, "a comment class that holds a comment")
@pytest.mark.parametrize(
    ("holder", "comment", "classes", "inner"),
    [
        pytest.param("Remark", "Remark", {}, IN_BODY, id="the-extension-itself"),
        pytest.param("Remark", "Remark", {}, IN_LIST, id="a-list-of-the-extension"),
        pytest.param(
            "Remark", "Comment", {}, {"range": "Comment", **IN_BODY}, id="the-toolkits-comment"
        ),
        pytest.param(
            "Part",
            "Remark",
            {"Remark": {**EXTENSION, "slots": ["part"]}, "Part": {"slots": ["part", "inner"]}},
            IN_BODY,
            id="through-a-part",
        ),
    ],
)
def test_an_extension_of_comment_that_holds_a_comment_is_refused(
    tmp_path: Path, holder: str, comment: str, classes: dict, inner: dict
) -> None:
    problems = _problems(
        tmp_path,
        {},
        classes={"Remark": {**EXTENSION, "slots": ["inner"]}, **classes},
        slots={"inner": {"range": "Remark", **inner}, "part": {"range": "Part", **IN_BODY}}
        if "Part" in classes
        else {"inner": {"range": "Remark", **inner}},
    )
    assert [(p.element, p.message.split()[0]) for p in problems] == [(holder, "E10")], problems
    for needed in ("slot inner", comment, "Remark", "audience", "post it as a comment of its own"):
        assert needed in problems[0].message, f"{needed} is not named in {problems[0].message}"


@pytest.mark.spec("rp-generation", REQUIREMENT, "a comment class that holds a comment")
@pytest.mark.parametrize("part", ["Selector", "Anchor"])
def test_an_own_part_of_the_toolkits_comment_that_holds_a_comment_is_refused(
    tmp_path: Path, part: str
) -> None:
    problems = _problems(
        tmp_path,
        {},
        classes={"Part": {"is_a": part, "slots": ["inner"]}},
        slots={"inner": {"range": "Remark", **IN_BODY}},
    )
    assert [(p.element, p.message.split()[0]) for p in problems] == [("Part", "E10")], problems
    for needed in ("slot inner", "Remark", "body of Comment", "post it as a comment of its own"):
        assert needed in problems[0].message, f"{needed} is not named in {problems[0].message}"


@ACCEPTED
@pytest.mark.parametrize(
    "model",
    [
        pytest.param({"note": {}}, id="a-reference"),
        pytest.param({"note": {"multivalued": True, "inlined": False}}, id="a-list-of-references"),
        pytest.param({"note": {"range": "Comment"}}, id="a-reference-to-the-toolkits-comment"),
        pytest.param({"note": {"inlined": True}}, id="inlined-and-not-owned"),
        pytest.param(
            {
                "note": IN_BODY,
                "classes": {"Page": {**PAGE, "slots": ["part"]}, "Part": {"slots": ["note"]}},
                "slots": {"part": {"range": "Part", "inlined": True}},
            },
            id="a-part-reached-by-an-inlined-slot-that-is-not-owned",
        ),
        pytest.param(
            {
                "note": {},
                "classes": {"Remark": {**EXTENSION, "slots": ["answers"]}},
                "slots": {"answers": {"range": "Remark"}},
            },
            id="an-extension-that-refers-to-a-comment",
        ),
        pytest.param(
            {
                "note": {},
                "classes": {"Remark": {**REMARK, "slots": ["inner"]}},
                "slots": {"inner": {"range": "Remark", **IN_BODY}},
            },
            id="a-comment-class-no-route-serves",
        ),
        pytest.param(
            {"note": {"range": None, "any_of": [{"range": "Page"}, {"range": "Remark"}]}},
            id="a-reference-to-a-union-of-ranges",
        ),
        pytest.param(
            {
                "note": IN_BODY,
                "classes": {
                    "Page": {**PAGE, "annotations": {"rp_path": "pages", "database": "application"}}
                },
            },
            id="a-class-of-the-application-database",
        ),
        pytest.param(
            {"note": IN_BODY, "classes": {"Page": {**ROOT, "slots": ["note"]}}},
            id="a-holder-no-path-serves",
        ),
        pytest.param(
            {
                "note": {"range": "Comment", **IN_BODY},
                "classes": {"Comment": {}, "Remark": REMARK},
            },
            id="an-own-class-named-comment",
        ),
        pytest.param(
            {"note": {"range": "Part", **IN_BODY}, "classes": {"Part": {}}},
            id="a-part-that-is-no-comment",
        ),
    ],
)
def test_a_model_that_holds_no_comment_in_a_served_body_is_accepted(
    tmp_path: Path, model: dict
) -> None:
    problems = _problems(tmp_path, **model)
    assert not problems, problems


@ACCEPTED
def test_the_toy_library_is_accepted() -> None:
    problems = list(extension_problems(load_schema(TOY_SCHEMA)))
    assert not problems, problems
