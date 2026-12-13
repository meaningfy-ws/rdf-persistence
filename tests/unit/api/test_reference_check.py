"""A reference in a write body names a stored aggregate of its class, checked at the write (#932).

The tenant of ``ada`` holds a book; ``written_by`` ranges over the author class, ``lends`` over the
abstract lending item, which the magazine derives from, and ``sequel_of`` over the book class.
"""

import json
import re
from typing import Any

import httpx
import pytest
from rdflib import RDF, URIRef

from rdf_persistence.api.services.reference_check import (
    require_batch_references,
    require_references,
)
from rdf_persistence.core.domain.exceptions import Conflict, InvalidBody
from rdf_persistence.persistence.services.generated.rows.rp_persistence_rows import (
    Reference,
    ReferenceSlot,
)
from rdf_persistence.testkit import FakeStore, fake_session
from tests.scene import Scene, ban_reading, problem_of
from tests.toy import TENANT, book_iri, dune, toy_mapper
from tests.toy_service import DUNE_BODY
from tests.unit.persistence.dependent_helpers import (
    A1,
    AUDIT,
    R1,
    RESULT,
    iri,
    is_stored,
    new_store,
    opened,
    result,
)

SPEC = "A reference in a write body names a stored aggregate of its class"


@pytest.fixture
async def scene(service, client: httpx.AsyncClient) -> Scene:
    return await Scene.set_up(service, client)


async def stored(scene: Scene, rp_path: str, **body: Any) -> str:
    made = await scene.http.post(
        f"{scene.tenant}/{rp_path}",
        json={"label": "L", "description": "D", **body},
        headers=scene.headers("ada"),
    )
    assert made.status_code == 201, made.text
    return str(made.json()["id"])


def missing(scene: Scene, type_name: str) -> str:
    """An IRI the policy mints for the tenant that no aggregate holds."""
    return str(scene.service.kit.iris.mint_aggregate(scene.tenant_iri, type_name, f"{type_name}s"))


async def a_book_naming(scene: Scene, **slots: str) -> httpx.Response:
    return await scene.http.post(
        f"{scene.tenant}/books", json={**DUNE_BODY, **slots}, headers=scene.headers("ada")
    )


async def total(scene: Scene, rp_path: str) -> int:
    listed = await scene.http.get(f"{scene.tenant}/{rp_path}", headers=scene.headers("ada"))
    return int(listed.json()["total"])


@pytest.mark.spec("rp-service-api", SPEC, "a reference to a stored aggregate of the slot's class")
async def test_a_book_naming_a_stored_author_is_created(scene: Scene) -> None:
    made = await a_book_naming(scene, written_by=await stored(scene, "authors"))

    assert made.status_code == 201, made.text


@pytest.mark.spec("rp-service-api", SPEC, "a reference to a stored aggregate of a derived class")
async def test_a_loan_naming_a_magazine_is_created_for_a_slot_over_the_abstract_item(
    scene: Scene,
) -> None:
    made = await scene.http.post(
        f"{scene.tenant}/loans",
        json={"label": "Loan", "description": "D", "lends": await stored(scene, "magazines")},
        headers=scene.headers("ada"),
    )

    assert made.status_code == 201, made.text


async def refused_for(scene: Scene, case: str) -> httpx.Response:
    """The create of a book whose ``written_by`` is what ``case`` names."""
    if case == "missing":
        return await a_book_naming(scene, written_by=missing(scene, "author"))
    if case == "other class":
        return await a_book_naming(scene, written_by=scene.book_iri)
    author = await stored(scene, "authors")
    await ban_reading(scene, author)
    return await a_book_naming(scene, written_by=author)


@pytest.mark.spec("rp-service-api", SPEC, "a reference to no stored aggregate")
@pytest.mark.spec("rp-service-api", SPEC, "a reference to an aggregate of another class")
@pytest.mark.spec("rp-service-api", SPEC, "a reference to an aggregate the caller may not read")
@pytest.mark.parametrize("case", ["missing", "other class", "unreadable"])
async def test_a_reference_that_names_no_readable_author_is_refused_and_nothing_is_stored(
    scene: Scene, case: str
) -> None:
    refused = await refused_for(scene, case)

    problem = problem_of(refused)
    assert refused.status_code == 422, refused.text
    assert problem.type.endswith("invalid-body"), "the problem is an invalid body"
    assert "written_by" in (problem.detail or ""), "the detail names the slot"
    assert await total(scene, "books") == 1, "only the scene's book is stored"


@pytest.mark.spec("rp-service-api", SPEC, "a reference to an aggregate of another class")
@pytest.mark.spec("rp-service-api", SPEC, "a reference to an aggregate the caller may not read")
async def test_missing_other_class_and_unreadable_answer_alike(scene: Scene) -> None:
    answers = [
        problem_of(await refused_for(scene, case))
        for case in ("missing", "other class", "unreadable")
    ]

    assert {a.status for a in answers} == {422}, "one status"
    assert len({a.type for a in answers}) == 1, "one problem type"
    # the IRI a request names is its own, so it is the one thing that may differ (and tells nothing)
    texts = {re.sub(r"https?://\S+", "<iri>", a.detail or "") for a in answers}
    assert len(texts) == 1, f"one detail, which tells no cause: {texts}"


@pytest.mark.spec("rp-service-api", SPEC, "the check on every write route")
async def test_a_replace_naming_no_stored_author_is_refused_and_keeps_the_book(
    scene: Scene,
) -> None:
    headers = scene.headers(
        "ada", **{"If-Match": scene.book_etag, "Content-Type": "application/json"}
    )

    refused = await scene.http.put(
        scene.book,
        content=json.dumps({**DUNE_BODY, "written_by": missing(scene, "author")}),
        headers=headers,
    )

    assert refused.status_code == 422, refused.text
    assert "written_by" in (problem_of(refused).detail or ""), "the detail names the slot"
    kept = await scene.http.get(scene.book, headers=scene.headers("ada"))
    assert kept.headers["etag"] == scene.book_etag, "the book is as it was"


async def batch(scene: Scene, *operations: dict[str, Any]) -> httpx.Response:
    return await scene.http.post(
        f"{scene.tenant}/rp-transactions",
        json={"operations": list(operations)},
        headers=scene.headers("ada"),
    )


def posting(rp_path: str, **body: Any) -> dict[str, Any]:
    return {
        "method": "POST",
        "rp_path": rp_path,
        "body": {"label": "L", "description": "D", **body},
    }


@pytest.mark.spec("rp-service-api", SPEC, "the check on every write route")
async def test_a_transaction_naming_no_stored_author_is_refused_and_stores_nothing(
    scene: Scene,
) -> None:
    refused = await batch(
        scene, posting("authors"), posting("books", written_by=missing(scene, "author"))
    )

    assert refused.status_code == 422, refused.text
    assert refused.headers.get("Operation-Index") == "1", "the refusal names the second operation"
    assert await total(scene, "authors") == 0, "the author of the first operation is not stored"


@pytest.mark.spec("rp-service-api", SPEC, "a transaction names an aggregate it removes")
async def test_a_transaction_that_deletes_the_author_a_book_names_is_refused(scene: Scene) -> None:
    author = await stored(scene, "authors")
    path = f"{scene.tenant}/authors/{author.rsplit('/', 1)[1]}"
    etag = (await scene.http.get(path, headers=scene.headers("ada"))).headers["etag"]
    delete = {"method": "DELETE", "rp_path": "authors", "id": author.rsplit("/", 1)[1]}

    refused = await batch(
        scene, {**delete, "if_match": etag}, posting("books", written_by=author, **DUNE_BODY)
    )

    assert refused.status_code == 422, refused.text
    assert "written_by" in (problem_of(refused).detail or ""), "the detail names the slot"
    assert await total(scene, "authors") == 1, "the author is not deleted"


@pytest.mark.spec("rp-service-api", SPEC, "a reference to a stored aggregate of the slot's class")
async def test_a_body_of_three_references_reads_the_store_as_often_as_a_body_of_one(
    scene: Scene,
) -> None:
    author = await stored(scene, "authors")
    shelf = await stored(scene, "shelves", member_class="Book")
    store = scene.service.store

    async def queries_of(**slots: str) -> int:
        before = len(store.sent("query"))  # type: ignore[attr-defined]
        assert (await a_book_naming(scene, **slots)).status_code == 201
        return len(store.sent("query")) - before  # type: ignore[attr-defined]

    one = await queries_of(written_by=author)
    three = await queries_of(written_by=author, shelf=shelf, sequel_of=scene.book_iri)

    assert three == one, "the three references were checked by the one read of the one"


# -- the rule below the routes ------------------------------------------------------------------


def slot_of(key: str, class_name: str) -> ReferenceSlot:
    own = toy_mapper().view.get_uri(class_name, expand=True)
    return ReferenceSlot(key=key, range_name=class_name, accepted=[own], tenant_root=False)


def reference(key: str, value: str, slot: ReferenceSlot) -> Reference:
    return Reference(key=key, value=value, slot=slot)


SEQUEL_OF = slot_of("sequel_of", "Book")
OF_LIBRARY = ReferenceSlot(key="of", range_name="Library", accepted=[], tenant_root=True)


@pytest.mark.spec("rp-service-api", SPEC, "the access record's IRI in a slot over the tenant root")
@pytest.mark.parametrize(
    ("value", "accepted"),
    [(TENANT, True), (f"{TENANT}/access", False)],
    ids=["the tenant root", "the access record"],
)
async def test_a_slot_over_the_tenant_root_accepts_the_root_only_and_reads_nothing(
    value: str, accepted: bool
) -> None:
    store = FakeStore()
    async with fake_session(store, tenant_iri=TENANT) as session, session.transaction() as t:
        queries = len(store.sent("query"))
        named = [reference("of", value, OF_LIBRARY)]

        if accepted:
            await require_references(t, TENANT, named)
        else:
            with pytest.raises(InvalidBody, match="of"):
                await require_references(t, TENANT, named)

        assert len(store.sent("query")) == queries, "the store was not read"


@pytest.mark.spec("rp-service-api", SPEC, "a commit names an aggregate it writes")
@pytest.mark.parametrize("target_first", [True, False], ids=["target first", "target last"])
async def test_a_commit_names_an_aggregate_it_writes_in_either_order(target_first: bool) -> None:
    target, naming = book_iri(1), book_iri(2)
    writes = [target, naming] if target_first else [naming, target]
    async with fake_session(tenant_iri=TENANT) as session, session.transaction() as t:
        for iri in writes:
            await t.add_graph(iri, toy_mapper().to_triples(dune(iri)))

        await require_references(t, TENANT, [reference("sequel_of", target, SEQUEL_OF)])


@pytest.mark.spec("rp-service-api", SPEC, "a transaction names an aggregate it removes")
async def test_a_commit_that_removes_the_aggregate_it_names_is_refused() -> None:
    target = book_iri(1)
    async with fake_session(tenant_iri=TENANT) as session:
        await session.add_graph(target, toy_mapper().to_triples(dune(target)))
        _, _, version = await session.get_graph(target)
        async with session.transaction() as t:
            await t.remove(target, version)

            with pytest.raises(InvalidBody, match="sequel_of"):
                await require_references(t, TENANT, [reference("sequel_of", target, SEQUEL_OF)])


@pytest.mark.spec("rp-service-api", SPEC, "a target removed by a concurrent commit")
async def test_a_delete_between_the_check_and_the_commit_refuses_the_commit() -> None:
    target, naming = book_iri(1), book_iri(2)
    store = FakeStore()
    async with (
        fake_session(store, tenant_iri=TENANT) as first,
        fake_session(store, tenant_iri=TENANT) as second,
    ):
        await first.add_graph(target, toy_mapper().to_triples(dune(target)))
        _, _, version = await first.get_graph(target)
        updates = 0

        with pytest.raises(Conflict, match=target):
            async with first.transaction() as t:
                await t.add_graph(naming, toy_mapper().to_triples(dune(naming)))
                await require_references(t, TENANT, [reference("sequel_of", target, SEQUEL_OF)])
                async with second.transaction() as other:  # the other request deletes the target
                    await other.remove(target, version)
                updates = len(store.sent("update"))

        sent = store.sent("update")
        assert len(sent) == updates + 1, "the commit is one request, with the guard in it"
        assert target in sent[-1], "the guard on the target is in the commit's update"
        assert not await second.heads([naming]), "nothing of the refused commit is stored"


@pytest.mark.spec("rp-service-api", SPEC, "a target removed by a concurrent commit")
async def test_a_delete_of_the_whole_a_part_names_between_check_and_commit_is_a_conflict() -> None:
    store = await new_store()
    slot = ReferenceSlot(
        key="of_audit", range_name="Audit", accepted=[str(AUDIT)], tenant_root=False
    )
    async with opened(store) as first, opened(store) as second:
        version = await first.add_graph(A1, [(URIRef(A1), RDF.type, AUDIT)])

        async def other_deletes() -> None:
            await second.remove(A1, version)

        with pytest.raises(Conflict, match=A1):
            async with first.transaction() as t:
                await t.add_graph(R1, result(R1, A1))
                await require_references(t, TENANT, [reference("of_audit", A1, slot)])
                store.before_update = other_deletes


RESULT_SLOT = ReferenceSlot(
    key="result", range_name="Result", accepted=[str(RESULT)], tenant_root=False
)


async def remove_a_whole_then(session: Any, numbers: list[int]) -> tuple[str, list[str]]:
    """Store the audit ``A1`` and its result ``R1``: the version of ``A1``, and the IRIs of the
    audits numbered ``numbers`` for a commit that removes ``A1`` (its result goes with it) to add."""
    version = await session.add_graph(A1, [(URIRef(A1), RDF.type, AUDIT)])
    await session.add_graph(R1, result(R1, A1))
    return version, [iri("audits", n) for n in numbers]


@pytest.mark.spec("rp-service-api", SPEC, "a transaction names an aggregate it removes")
async def test_a_target_only_the_cascade_of_the_commit_removes_is_refused_at_the_commit() -> None:
    store = await new_store()
    async with opened(store) as session:
        version, (naming,) = await remove_a_whole_then(session, [2])

        with pytest.raises(InvalidBody, match="result"):
            async with session.transaction() as t:
                await t.remove(A1, version)
                await t.add_graph(naming, [(URIRef(naming), RDF.type, AUDIT)])
                await require_references(t, TENANT, [reference("result", R1, RESULT_SLOT)])

        assert await is_stored(session, A1), "nothing of the refused commit was applied"


@pytest.mark.spec("rp-service-api", SPEC, "a transaction names an aggregate it removes")
async def test_the_refusal_at_the_commit_names_the_write_of_the_batch_that_names_the_target() -> (
    None
):
    store = await new_store()
    seen: list[int | None] = []
    async with opened(store) as session:
        version, (first, second) = await remove_a_whole_then(session, [2, 3])

        with pytest.raises(InvalidBody, match="result"):
            async with session.transaction() as t:
                await t.remove(A1, version)
                await t.add_graph(first, [(URIRef(first), RDF.type, AUDIT)])
                await t.add_graph(second, [(URIRef(second), RDF.type, AUDIT)])
                writes = [(0, []), (1, [reference("result", R1, RESULT_SLOT)])]
                await require_batch_references(t, TENANT, writes, seen.append)
                seen.append(None)

        assert seen[-1] == 1, "the index of the write that names the target is the last one set"


@pytest.mark.spec("rp-service-api", SPEC, "the check on every write route")
async def test_a_stale_replace_naming_no_stored_author_answers_409_not_422(scene: Scene) -> None:
    put = {"Content-Type": "application/json"}
    fresh = await scene.http.put(
        scene.book,
        content=json.dumps(DUNE_BODY),
        headers=scene.headers("ada", **{"If-Match": scene.book_etag, **put}),
    )
    assert fresh.status_code == 200, fresh.text
    body = {**DUNE_BODY, "written_by": missing(scene, "author")}

    stale = await scene.http.put(
        scene.book,
        content=json.dumps(body),
        headers=scene.headers("ada", **{"If-Match": scene.book_etag, **put}),
    )

    assert stale.status_code == 409, stale.text


@pytest.mark.spec("rp-service-api", SPEC, "the check on every write route")
async def test_a_stale_replace_in_a_transaction_naming_no_stored_author_answers_409(
    scene: Scene,
) -> None:
    put = {
        "method": "PUT",
        "rp_path": "books",
        "id": scene.book.rsplit("/", 1)[1],
        "body": {**DUNE_BODY, "written_by": missing(scene, "author")},
    }

    stale = await batch(scene, {**put, "if_match": '"not-the-version"'})

    assert stale.status_code == 409, stale.text


@pytest.mark.spec("rp-service-api", SPEC, "the check on every write route")
async def test_the_first_unmet_reference_is_named_whatever_the_order_given() -> None:
    other = slot_of("a_slot", "Book")
    refs = [reference("z_slot", book_iri(1), SEQUEL_OF), reference("a_slot", book_iri(2), other)]
    async with fake_session(tenant_iri=TENANT) as session, session.transaction() as t:
        with pytest.raises(InvalidBody, match="a_slot"):
            await require_references(t, TENANT, refs)
