"""Kills the mutation survivors of `persistence/services/toolkit_writes.py` (assurance-retrofit 5.5)."""

from contextlib import nullcontext
from types import SimpleNamespace

import pytest
from linkml_runtime.linkml_model.meta import ClassDefinition

from rdf_persistence.persistence.services.toolkit_writes import mint_iri, trusted

pytestmark = pytest.mark.spec(
    "rp-aggregate-store", "Several aggregates of one tenant commit atomically"
)


def test_the_trusted_block_is_the_guards_own_for_the_verb():
    session = SimpleNamespace(guard=SimpleNamespace(trusted=lambda verb: nullcontext(verb)))
    with trusted(session, "comment") as entered:
        assert entered == "comment"


def test_a_session_with_no_guard_has_no_trusted_block():
    with trusted(SimpleNamespace(guard=None), "comment") as entered:
        assert entered is None


def test_a_minted_iri_is_asked_for_the_tenant_type_and_path_of_the_class():
    iris = SimpleNamespace(mint_aggregate=lambda *asked: "/".join(asked))
    cls = ClassDefinition(name="BookNote", annotations={"rp_path": "notes"})
    assert mint_iri(cls, iris, "acme") == "acme/book-note/notes"


def test_a_class_with_no_path_gets_no_iri():
    with pytest.raises(LookupError, match="^the class BookNote has no rp_path$"):
        mint_iri(ClassDefinition(name="BookNote"), SimpleNamespace(), "acme")
