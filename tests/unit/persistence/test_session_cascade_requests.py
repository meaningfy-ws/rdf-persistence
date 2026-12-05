"""Characterisation of the requests a commit sends (session-and-converter-structure PD-10, DEC-11).

Seven commits of the dependent-aggregates machinery, each run on the fake store with a fixed clock;
the ``update`` and ``query`` texts the commit sent, in order, with each UUID replaced by ``<uuid-n>``
in order of first appearance, are compared with a golden under ``fixtures/cascade_requests``. The
goldens record today's behaviour: a later move of code (guards, cascade, diagnosis) changes none of
them. The request text is SPARQL, not RDF data, so it is compared as text. A golden is rewritten
only when ``RP_REFRESH_GOLDEN`` is set.
"""

import os
import re
from collections.abc import Awaitable, Callable
from pathlib import Path

import pytest
from rdflib import RDF, RDFS, Literal, URIRef

from rdf_persistence.core.domain.exceptions import Conflict, InUse, NotFound
from rdf_persistence.core.domain.generated.rp_core import DependenceLink
from rdf_persistence.files.domain.generated.rp_files import RdfFormat
from rdf_persistence.schema.services import vocabulary as v
from tests.toy import author_iri
from tests.unit.persistence import dependent_helpers as dep
from tests.unit.persistence import referrer_helpers as ref
from tests.unit.persistence.dependent_helpers import (
    A1,
    LIB,
    LINK,
    O1,
    OTHER,
    R1,
    R2,
    audit,
    iri,
    new_store,
    opened,
    result,
)
from tests.unit.persistence.referrer_helpers import StubRefusal

pytestmark = pytest.mark.spec(
    "rp-aggregate-store", "Deleting a whole deletes its dependent parts", confidence="medium"
)

FIXTURES = Path(__file__).parent / "fixtures" / "cascade_requests"
REFRESH_VARIABLE = "RP_REFRESH_GOLDEN"
UUID = re.compile(r"[0-9a-fA-F]{8}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{12}")

FINDING, OF_RESULT, CITES = (
    URIRef(LIB + name) for name in ("Finding", "of_result", "cites_finding")
)
LINK_F = DependenceLink(
    part_classes=[str(FINDING)], pointer=str(OF_RESULT), whole_classes=[str(dep.RESULT)]
)
LINKS = (LINK, LINK_F)
F1 = iri("findings", 1)
C1 = iri("comments", 1)
LOADED = b"<https://example.org/a> <https://example.org/b> <https://example.org/c> ."


def finding(root: str, *wholes: str) -> list:
    triples = [(URIRef(root), RDF.type, FINDING)]
    return triples + [(URIRef(root), OF_RESULT, URIRef(w)) for w in wholes]


class Recorder:
    """Where the commit under test starts: what the store was sent before it."""

    def __init__(self, store: dep.RacingStore) -> None:
        self.store = store
        self.start = (0, 0)

    def begin(self) -> None:
        self.start = (len(self.store.sent("update")), len(self.store.sent("query")))

    def text(self) -> str:
        updates = self.store.sent("update")[self.start[0] :]
        queries = self.store.sent("query")[self.start[1] :]
        parts = [f"## update {n}\n{sent}" for n, sent in enumerate(updates, 1)]
        parts += [f"## query {n}\n{sent}" for n, sent in enumerate(queries, 1)]
        return "\n".join(parts)


def normalised(text: str) -> str:
    numbers: dict[str, int] = {}

    def replace(match: re.Match[str]) -> str:
        found = match.group(0).lower()
        return f"<uuid-{numbers.setdefault(found, len(numbers) + 1)}>"

    return UUID.sub(replace, text)


Case = Callable[[Recorder], Awaitable[None]]


async def whole_removed(rec: Recorder) -> None:
    async with opened(rec.store, links=LINKS) as session:
        a1 = await session.add_graph(A1, audit(A1))
        loaded = await session.load_graph(R1, LOADED, rdf_format=RdfFormat.TURTLE)
        await session.add_graph(R1, result(R1, A1), [loaded])
        await session.add_graph(R2, result(R2, A1))
        await session.add_graph(F1, finding(F1, R1))
        rec.begin()
        await session.remove(A1, a1)


async def part_added(rec: Recorder) -> None:
    async with opened(rec.store) as session:
        await session.add_graph(A1, audit(A1))
        rec.begin()
        await session.add_graph(R1, result(R1, A1))


async def part_replaced(rec: Recorder) -> None:
    async with opened(rec.store) as session:
        await session.add_graph(A1, audit(A1))
        r1 = await session.add_graph(R1, result(R1, A1))
        rec.begin()  # the pointer stays: a part keeps its whole
        await session.replace_graph(
            R1, [*result(R1, A1), (URIRef(R1), RDFS.label, Literal("x"))], r1
        )


async def late_part(rec: Recorder) -> None:
    async with opened(rec.store) as session, opened(rec.store, "ben") as other:
        a1 = await session.add_graph(A1, audit(A1))

        async def add_part() -> None:
            await other.add_graph(R2, result(R2, A1))

        rec.store.before_update = add_part
        rec.begin()
        with pytest.raises(Conflict):
            async with session.transaction() as transaction:
                await transaction.remove(A1, a1)


async def gone_whole(rec: Recorder) -> None:
    async with opened(rec.store) as session, opened(rec.store, "ben") as other:
        await session.add_graph(A1, audit(A1))
        old = await session.add_graph(O1, audit(O1, OTHER))
        _, _, a1_version = await other.get_graph(A1)

        async def overtake() -> None:
            await other.remove(A1, a1_version)
            await other.replace_graph(O1, audit(O1, OTHER), old)

        rec.begin()
        with pytest.raises(NotFound):
            async with session.transaction() as transaction:
                await transaction.replace_graph(O1, audit(O1, OTHER), old)
                await transaction.add_graph(R1, result(R1, A1))
                rec.store.before_update = overtake


async def veiled_in_use(rec: Recorder) -> None:
    outside = iri("audits", 9)
    async with opened(
        rec.store,
        links=LINKS,
        removals=StubRefusal(refusing=frozenset({FINDING})),
        may_read=lambda root: root != F1,
    ) as session:
        a1 = await session.add_graph(A1, audit(A1))
        await session.add_graph(R1, result(R1, A1))
        await session.add_graph(F1, finding(F1, R1))
        await session.add_graph(outside, audit(outside))
        _, _, held = await session.get_graph(outside)
        cites = [(URIRef(outside), CITES, URIRef(F1))]
        await session.replace_graph(outside, [*audit(outside), *cites], held)
        rec.begin()
        with pytest.raises(InUse):
            async with session.transaction() as transaction:
                await transaction.remove(A1, a1)


async def remove_with_dependent(rec: Recorder) -> None:
    author = author_iri(1)
    comment = [
        (URIRef(C1), RDF.type, v.ANNOTATION),
        (URIRef(C1), v.HAS_TARGET, URIRef(author)),
    ]
    async with ref.opened(
        rec.store, StubRefusal(), dependent_records=((v.ANNOTATION, v.HAS_TARGET),)
    ) as s:
        version = await s.add_graph(author, ref.author(author))
        await s.add_graph(C1, comment)
        rec.begin()
        await s.remove(author, version)


CASES: dict[str, Case] = {
    "whole_removed": whole_removed,
    "part_added": part_added,
    "part_replaced": part_replaced,
    "late_part": late_part,
    "gone_whole": gone_whole,
    "veiled_in_use": veiled_in_use,
    "remove_with_dependent": remove_with_dependent,
}


@pytest.mark.parametrize("case", CASES)
async def test_the_commit_sends_the_requests_the_golden_records(case):
    recorder = Recorder(await new_store())
    await CASES[case](recorder)
    text = normalised(recorder.text()) + "\n"
    golden = FIXTURES / f"{case}.txt"
    if os.environ.get(REFRESH_VARIABLE):
        golden.parent.mkdir(parents=True, exist_ok=True)
        golden.write_text(text)
    assert golden.read_text() == text, f"the requests of {case} differ from {golden.name}"
