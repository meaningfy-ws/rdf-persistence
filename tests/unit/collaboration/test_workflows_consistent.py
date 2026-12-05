"""``Workflows.require_consistent`` checks given workflows against a view and rules, reading no file (kit-api-gaps PD-4)."""

import shutil
from pathlib import Path

import pytest

from rdf_persistence import AccessRules, load_role_definitions, service_view
from rdf_persistence.collaboration.services.workflows import Workflows, load_workflow
from rdf_persistence.core.domain.exceptions import InvalidWorkflow
from rdf_persistence.schema.services.schema import load_schema
from tests.toy import REVIEW_WORKFLOW, ROLES, TOY_SCHEMA
from tests.unit.collaboration.collaboration_data import copy_schema, edit

pytestmark = pytest.mark.spec("rp-workflow", "A service takes workflows already loaded")

PARTIAL = TOY_SCHEMA.parent / "partial.yaml"
RULES = AccessRules(load_role_definitions(ROLES))
REVIEW = load_workflow(REVIEW_WORKFLOW)
OTHER = REVIEW.model_copy(update={"workflow_name": "other", "id": "https://ex.org/other"})


def schema_copy(tmp_path: Path, old: str, new: str):
    """A view of a copy of the toy schema with ``old`` replaced by ``new`` in its books module."""
    folder = copy_schema(tmp_path)
    edit(folder, "books.yaml", old, new)
    return load_schema(folder / "library.yaml")


@pytest.mark.spec("rp-workflow", "A service takes workflows already loaded", confidence="medium")
def test_workflows_consistent_with_a_service_view_of_the_same_file_pass():
    given = Workflows([REVIEW], load_schema(TOY_SCHEMA), RULES)
    given.require_consistent(service_view(TOY_SCHEMA), RULES)  # no raise


@pytest.mark.spec("rp-workflow", "A service takes workflows already loaded", confidence="medium")
def test_it_reads_no_file(tmp_path):
    copy = tmp_path / "review.workflow.yaml"
    shutil.copy(REVIEW_WORKFLOW, copy)
    given = Workflows.from_files([copy], load_schema(TOY_SCHEMA), RULES)
    copy.unlink()
    given.require_consistent(service_view(TOY_SCHEMA), RULES)  # no raise, though the file is gone


@pytest.mark.spec(
    "rp-workflow",
    "A service takes workflows already loaded",
    "a Workflows with a role the service lacks",
)
def test_a_role_the_given_rules_lack_is_refused():
    given = Workflows([REVIEW], load_schema(TOY_SCHEMA), RULES)
    without = AccessRules([d for d in load_role_definitions(ROLES) if d.role != "librarian"])
    with pytest.raises(InvalidWorkflow, match="librarian"):
        given.require_consistent(service_view(TOY_SCHEMA), without)


def test_a_class_mapped_to_another_workflow_is_refused(tmp_path):
    given = Workflows([REVIEW, OTHER], load_schema(TOY_SCHEMA), RULES)
    view = schema_copy(tmp_path, "      workflow: review\n", "      workflow: other\n")
    with pytest.raises(InvalidWorkflow, match="Book") as refused:
        given.require_consistent(view, RULES)
    assert "review" in str(refused.value), "the workflow the given ones map it to"
    assert "other" in str(refused.value), "the workflow the schema maps it to"


def test_a_class_only_in_the_given_workflows_is_refused():
    given = Workflows([REVIEW], load_schema(TOY_SCHEMA), RULES)
    with pytest.raises(InvalidWorkflow, match="Book") as refused:
        given.require_consistent(load_schema(PARTIAL), RULES)
    assert "none" in str(refused.value), "the schema maps it to no workflow"
    assert "review" in str(refused.value), "the given workflows map it to review"


@pytest.mark.spec(
    "rp-workflow", "A service takes workflows already loaded", "a Workflows over another schema"
)
def test_a_class_only_in_the_schema_is_refused():
    given = Workflows([REVIEW], load_schema(PARTIAL), RULES)
    with pytest.raises(InvalidWorkflow, match="Book") as refused:
        given.require_consistent(load_schema(TOY_SCHEMA), RULES)
    assert "none" in str(refused.value), "the given workflows map it to none"
    assert "review" in str(refused.value), "the schema maps it to review"


def test_a_class_iri_following_another_workflow_is_refused(tmp_path):
    """The class names agree; only the class IRI of Book differs, and ``keep_state`` reads the IRI map."""
    given = Workflows([REVIEW], load_schema(TOY_SCHEMA), RULES)
    view = schema_copy(tmp_path, "class_uri: bibo:Book\n", "class_uri: lib:BookElsewhere\n")
    assert given.for_class("Book") is not None, "the class name is mapped in both"
    with pytest.raises(InvalidWorkflow, match="BookElsewhere|bibo/Book") as refused:
        given.require_consistent(view, RULES)
    assert "class IRI" in str(refused.value), "the IRI map found it, not the class map"
    assert "none" in str(refused.value), "one side has no workflow under that IRI"
