"""PD-3: a role definition drawn as an Object, one table row for each case of the error matrix.

Each row builds a ``UmlModel`` with Objects typed by the drawn ``rp:RoleDefinition``, converts it and checks
the one problem it gives, naming the object, or the report line a valid entry gets. Entries are the
library's ``RoleDefinition`` records, sorted by role and level; they reach only the root schema's ``rp_policy``.
"""

import pytest
from linkml_runtime.dumpers import yaml_dumper

from rdf_persistence.access.domain.generated.rp_access import RoleDefinition
from rdf_persistence_generation.generated.rp_generation import UmlObject, UmlPackage, UmlRule
from rdf_persistence_generation.uml.adapters.toolkit import load_toolkit
from rdf_persistence_generation.uml.services.context import Context
from rdf_persistence_generation.uml.services.roles import role_entries
from tests.generator.uml_model import (
    BOOK,
    EXTERNAL_PKG,
    klass,
    model,
    object_,
    run,
    settings,
)

from .uml_role_rows import (
    READER,
    ROLE_DEFINITION,
    ROLE_ROWS,
    Check,
    RoleRow,
    _given,
    _problem,
    _uml,
    _valid,
)

_POLICY = "Role definitions drawn in UML convert to the schema's policy"
pytestmark = pytest.mark.spec("rp-uml-import", _POLICY)


_ANOTHER_CLASS = (
    "a domain class as classifier is no rule"  # the row of "an object of another class"
)


@pytest.mark.parametrize(
    "row", [pytest.param(r, id=r.case) for r in ROLE_ROWS if r.case != _ANOTHER_CLASS]
)
def test_a_role_object_row(row: RoleRow) -> None:
    row.check(run(_uml(*row.objects)))


@pytest.mark.spec("rp-uml-import", _POLICY, "an object of another class")
def test_an_object_classified_by_a_domain_class_is_refused() -> None:
    (row,) = [r for r in ROLE_ROWS if r.case == _ANOTHER_CLASS]
    row.check(run(_uml(*row.objects)))


OUTSIDE_ROLE_DEFINITION = 31  # the same drawn toolkit class, outside the subtree
_EXTERNAL = (UmlPackage(package_id=EXTERNAL_PKG, name="external"),)


def _realising(drawn: UmlObject, *targets: int) -> UmlObject:
    """The Object as the reader gives it when it has Realisation connectors to ``targets`` (PD-11)."""
    return drawn.model_copy(update={"realised_ids": list(targets)})


def _in_outside_model(*objects: UmlObject):
    return model(
        klass(BOOK, "lib:Book"),
        klass(ROLE_DEFINITION, "rp:RoleDefinition"),
        objects=objects,
        outside=(klass(OUTSIDE_ROLE_DEFINITION, "rp:RoleDefinition", EXTERNAL_PKG),),
        outside_packages=_EXTERNAL,
    )


def _named(name: str, *fragments: str) -> Check:
    return _problem(UmlRule.ROLE_DEFINITION, name, *fragments)


REALISATION_ROWS = [
    pytest.param(
        _uml(_realising(_given(*READER, name="reader at tenant"), ROLE_DEFINITION)),
        _valid,
        id="agreeing_with_the_classifier",
    ),
    pytest.param(
        _in_outside_model(
            _realising(
                _given(*READER, name="reader at tenant", classifier=None), OUTSIDE_ROLE_DEFINITION
            )
        ),
        _valid,
        id="no_classifier_takes_a_target_outside_the_subtree",
    ),
    pytest.param(
        _uml(_realising(_given(*READER, classifier=None), ROLE_DEFINITION, BOOK)),
        _named("the reader", "Book", "RoleDefinition"),
        id="two_targets_and_no_classifier",
    ),
    pytest.param(
        _uml(_realising(_given(*READER), ROLE_DEFINITION, BOOK)),
        _named("the reader", "Book", "RoleDefinition"),
        id="two_targets_one_the_classifier",
    ),
    pytest.param(
        _uml(_realising(_given(*READER, classifier=BOOK), BOOK)),
        _problem(UmlRule.NO_RULE, "the reader", "Object of Book"),
        id="an_object_of_a_domain_class_is_still_refused",
    ),
    pytest.param(
        _uml(_realising(_given(*READER, classifier=None), BOOK)),
        _problem(UmlRule.NO_RULE, "the reader", "Object of Book"),
        id="a_target_that_is_a_domain_class_is_refused",
    ),
]


@pytest.mark.parametrize(("uml", "check"), REALISATION_ROWS)
def test_a_realisation_row(uml, check: Check) -> None:
    check(run(uml))


@pytest.mark.spec("rp-uml-import", _POLICY, "a Realisation in place of the classifier")
def test_a_realisation_in_place_of_the_classifier_is_read_as_a_role_definition() -> None:
    drawn = _given(*READER, name="reader at tenant", classifier=None)
    _valid(run(_uml(_realising(drawn, ROLE_DEFINITION))))


@pytest.mark.spec("rp-uml-import", _POLICY, "a Realisation that disagrees with the classifier")
def test_a_realisation_that_disagrees_with_the_classifier_is_refused() -> None:
    _named("the reader", "realises Book", "classifier is RoleDefinition")(
        run(_uml(_realising(_given(*READER), BOOK)))
    )


def _policy(converted) -> object:
    """The root schema's ``rp_policy`` value; the root is the first schema."""
    return converted.annotation_value("rp_policy")


@pytest.mark.spec(
    "rp-uml-import",
    "Role definitions drawn in UML convert to the schema's policy",
    "a role object that realises its class",
)
def test_an_agreeing_realisation_leaves_the_policy_unchanged() -> None:
    drawn = _given(*READER, name="reader at tenant")
    plain = run(_uml(drawn))
    realised = run(_uml(_realising(drawn, ROLE_DEFINITION)))
    assert _policy(realised) == _policy(plain), (
        "the policy is the one written without the Realisation"
    )


@pytest.mark.spec(
    "rp-uml-import", "Role definitions drawn in UML convert to the schema's policy", "three roles"
)
def test_a_role_object_changes_only_the_root_annotations() -> None:
    plain = run(model(klass(BOOK, "lib:Book"), klass(ROLE_DEFINITION, "rp:RoleDefinition")))
    drawn = run(_uml(_given(*READER)))
    assert drawn.problems == [], drawn.problem_texts()
    modules = lambda c: {n: yaml_dumper.dumps(s) for n, s in list(c.schemas.items())[1:]}  # noqa: E731
    assert modules(drawn) == modules(plain), "the modules are the same"
    assert list(next(iter(drawn.schemas.values())).annotations) == ["rp_policy"], "only the policy"
    assert _policy(drawn) == {
        "roles": [{"role": "reader", "level": "tenant", "actions": ["read", "annotate"]}]
    }, "the one role, as the policy step dumps it"


def test_the_entries_are_role_definitions_sorted_by_role_then_level() -> None:
    ctx = Context(settings(), load_toolkit(), {})
    ctx.classified.drawn_toolkit[ROLE_DEFINITION] = "RoleDefinition"
    uml = _uml(
        object_(
            1, "c", ROLE_DEFINITION, ("role", "writer"), ("level", "system"), ("actions", "modify")
        ),
        object_(
            2, "b", ROLE_DEFINITION, ("role", "reader"), ("level", "tenant"), ("actions", "read")
        ),
        object_(
            3, "a", ROLE_DEFINITION, ("role", "reader"), ("level", "aggregate"), ("actions", "read")
        ),
    )
    entries = role_entries(ctx, uml)
    assert ctx.findings.problems() == []
    assert all(isinstance(entry, RoleDefinition) for entry in entries)
    assert [(e.role, e.level) for e in entries] == [
        ("reader", "aggregate"),
        ("reader", "tenant"),
        ("writer", "system"),
    ], "sorted by role, then level, not by drawing order"
