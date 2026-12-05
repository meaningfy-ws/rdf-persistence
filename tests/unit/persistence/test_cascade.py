"""``Cascade``: the part it notes, the root it names for a cascaded part the caller may not read, and
the error it veils (session-and-converter-structure PD-1). The behaviour through the session is
pinned by the cascade-request goldens and the dependent session tests."""

import asyncio
from types import SimpleNamespace

import pytest
from rdflib import RDF, URIRef

from rdf_persistence.core.domain.exceptions import Conflict, Forbidden, InvalidBody, NotFound
from rdf_persistence.persistence.services.cascade import Cascade, veiled
from tests.unit.persistence.dependent_helpers import (
    A1,
    A2,
    AUDIT,
    LINK,
    MAX_ROOTS,
    OF_AUDIT,
    R1,
    R2,
    RESULT,
)

pytestmark = pytest.mark.spec("rp-aggregate-store", "Deleting a whole deletes its dependent parts")

REGISTRY = URIRef("https://example.org/registry")


def cascade_of(*, may_read=None, levels=()) -> Cascade:
    """A cascade whose queries answer ``levels`` in turn, then nothing."""
    pending = list(levels)

    async def query(text):
        return pending.pop(0) if pending else []

    async def asked(text):
        return True

    return Cascade(
        [LINK],
        MAX_ROOTS,
        REGISTRY,
        may_read,
        graph_of=URIRef,
        query=query,
        asked=asked,
    )


def triples_of(iri: str, kind: URIRef, *, whole: str | None = None):
    triples = [(URIRef(iri), RDF.type, kind)]
    if whole is not None:
        triples.append((URIRef(iri), OF_AUDIT, URIRef(whole)))
    return triples


def cascaded(may_read) -> Cascade:
    """A cascade that reached R1 from the removed root A1."""
    row = SimpleNamespace(whole=A1, part=R1, type=str(RESULT), version="v1")

    async def remove_read(part, version, class_iri):
        return None

    cascade = cascade_of(may_read=may_read, levels=[[row]])
    asyncio.run(cascade.expand({A1}, lambda part: False, remove_read))
    return cascade


@pytest.mark.spec(
    "rp-aggregate-store", "Deleting a whole deletes its dependent parts", confidence="medium"
)
@pytest.mark.parametrize(
    ("kind", "whole", "expected_whole"),
    [
        pytest.param(RESULT, A1, A1, id="a part keeps its whole"),
        pytest.param(AUDIT, None, None, id="a whole is no part"),
    ],
)
def test_note_part(kind, whole, expected_whole):
    cascade = cascade_of()

    link = cascade.note_part(R1, triples_of(R1, kind, whole=whole))

    assert (link is not None) == (expected_whole is not None), "a part has a link, a whole has none"
    if expected_whole is not None:
        assert cascade.whole_of(R1) == expected_whole, "the whole the part points to is kept"


@pytest.mark.spec("rp-aggregate-store", "A dependent part is written only while its whole exists")
def test_note_part_without_pointer_is_refused():
    with pytest.raises(InvalidBody):
        cascade_of().note_part(R1, triples_of(R1, RESULT))


@pytest.mark.parametrize(
    ("may_read", "root", "expected"),
    [
        pytest.param(lambda iri: False, R1, A1, id="cascaded part the caller may not read"),
        pytest.param(lambda iri: True, R1, R1, id="cascaded part the caller may read"),
        pytest.param(None, R1, R1, id="no reader given"),
        pytest.param(lambda iri: False, R2, R2, id="not a cascaded part"),
    ],
)
def test_named(may_read, root, expected):
    assert cascaded(may_read).named(root) == expected, "the root named in a refusal"


@pytest.mark.parametrize(
    ("error", "kind"),
    [
        pytest.param(Conflict("a", iris=(R1,)), Conflict, id="conflict"),
        pytest.param(NotFound("a"), NotFound, id="not found"),
        pytest.param(Forbidden("a"), Forbidden, id="forbidden"),
        pytest.param(RuntimeError("a"), RuntimeError, id="runtime error"),
    ],
)
def test_veiled(error, kind):
    result = veiled(error, A2)

    assert type(result) is kind, "the kind of error is kept, so the status is the same"
    assert A2 in str(result), "the whole is named"
    assert R1 not in str(result), "the part is not named"
    if kind is Conflict:
        assert result.iris == (A2,), "a conflict names the whole only"
