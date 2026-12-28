"""What the attacks on the GraphQL mutations share: each act over GraphQL and over the HTTP API."""

from types import SimpleNamespace
from typing import Any

import httpx
import pytest

from rdf_persistence.access.domain.generated.rp_access import Action, Grant
from tests.scene import Scene
from tests.toy import graph_of
from tests.toy_service import ADA, DUNE_BODY, TENANT_BODY, principal_of
from tests.unit.api.graphql_kit import named_kit
from tests.unit.api.graphql_writes import made, post, same_problem, settings, version_of

WRITES = "GraphQL writes aggregates as the HTTP API does"
REFUSALS = "A refused mutation carries the HTTP API's problem"
REFUSED = pytest.mark.spec("rp-graphql-surface", REFUSALS, "a refusal is the HTTP API's refusal")
HERBERT = {"label": "Herbert", "description": "Writes."}
AGENT = "mcp-agent"  # REST makes a principal IRI of an ``act`` subject
RETITLED = {**DUNE_BODY, "label": "Retitled"}
# what a create over GraphQL takes: DUNE_BODY's parts name their ``type``, which an input refuses
NEW = {"label": "Retitled", "description": "Written."}
ACTS = {
    "create": "mutation($i: BookInput!) { createBook(input: $i) { id } }",
    "update": "mutation($id: ID!, $v: String!) {"
    ' updateBook(id: $id, version: $v, set: {label: "Retitled"}) { id label } }',
    "move": "mutation($id: ID!, $v: String!) {"
    ' moveBook(id: $id, version: $v, to: "in_review") { id } }',
    "delete": "mutation($id: ID!, $v: String!) { deleteBook(id: $id, version: $v) { id } }",
}


ALIASED = {
    "update": 'updateBook(id: $id, version: $v, set: {label: "Retitled"}) { id }',
    "move": 'moveBook(id: $id, version: $v, to: "in_review") { id }',
    "delete": "deleteBook(id: $id, version: $v) { id }",
}
CREATES = [f'a{n}: createAuthor(input: {{label: "n{n}"}}) {{ id }}' for n in range(11)]
SPELLINGS = {
    "fields": "mutation {{ {} }}",
    "a fragment": "mutation {{ ...F }} fragment F on Mutation {{ {} }}",
    "an inline fragment": "mutation {{ ... on Mutation {{ {} }} }}",
}
# texts that look like SPARQL, or are no IRI
HOSTILE = [
    '" } ; DROP ALL ; INSERT DATA { <urn:a> <urn:b> "',
    "urn:x> } ; DROP ALL ; { <urn:y",
    "",
    "lib:",
    "http://[",
    "a\nb",
    "\x00",
]


def kit_of(classes: str, served: str, *, writes: bool = True) -> Any:
    """A stand-in kit that serves ``served`` of ``classes``, for models the toy does not have."""
    kit: Any = named_kit(classes)
    kit.documents.aggregates = {served: kit.view.get_class(served)}
    kit.documents.served_class = lambda _: kit.view.get_class(served)
    kit.toolkit = settings(writes=writes, deletes=writes)
    kit.workflows = SimpleNamespace(for_class=lambda _: None)
    kit.declined_moves = ()
    return kit


def variables_of(act: str, iri: str, version: str) -> dict[str, Any]:
    return {"i": NEW} if act == "create" else {"id": iri, "v": version}


async def over_rest(
    scene: Scene, act: str, iri: str, version: str, headers: dict[str, str] | None = None
) -> httpx.Response:
    """The HTTP API's ``act`` on the book at ``iri``, under the scene's tenant path."""
    headers = {**(headers or scene.headers(ADA)), "If-Match": f'"{version}"'}
    books = f"{scene.tenant}/books"
    url = f"{books}/{iri.rsplit('/', 1)[1]}"
    if act == "create":
        return await scene.http.post(books, json=NEW, headers=headers)
    if act == "update":
        return await scene.http.put(url, json=RETITLED, headers=headers)
    if act == "move":
        body = {"target_state": "in_review"}
        return await scene.http.post(f"{url}/transitions", json=body, headers=headers)
    return await scene.http.delete(url, headers=headers)


async def stored_text(scene: Scene) -> str:
    """Every quad stored, sorted: what a refused write must leave as it was."""
    store, text = scene.service.store, ""
    for database in await store.list_datasets():
        exported = await store.export_quads(database)
        text += exported if isinstance(exported, str) else exported.decode()
    return "\n".join(sorted(text.splitlines()))


async def refused_as_rest(
    scene: Scene, act: str, iri: str, version: str, headers: dict[str, str] | None = None
) -> None:
    """``act`` is refused over both with one problem, and nothing is written."""
    before = await stored_text(scene)
    answer = await post(scene, ACTS[act], headers=headers, **variables_of(act, iri, version))
    refused = await over_rest(scene, act, iri, version, headers)
    assert refused.status_code >= 400, f"the HTTP API refuses: {refused.text}"
    assert list(answer["data"].values()) == [None], answer
    same_problem(answer, refused)
    assert await stored_text(scene) == before, "nothing written"


def agent_headers(scene: Scene, who: str) -> dict[str, str]:
    token = scene.service.signer.issue(sub=who, extra={"act": {"sub": AGENT}})
    return {"Authorization": f"Bearer {token}"}


async def current(scene: Scene, iri: str) -> str:
    """The book's version as ada reads it."""
    return await version_of(scene, "books", iri)


async def one_book_caller(scene: Scene) -> str:
    """Give mia ``modify`` on a second book and nothing else; that book's IRI."""
    own = await made(scene, "books", {**DUNE_BODY, "label": "Own"})
    held = (await scene.http.get(f"{scene.tenant}/grants", headers=scene.headers(ADA))).json()
    grant = Grant(assignee=principal_of("mia"), target=graph_of(own), action=Action.MODIFY)
    held["grants"].append(grant.model_dump(mode="json", exclude_none=True))
    put = await scene.http.put(
        f"{scene.tenant}/grants",
        json=held,
        headers=scene.headers(ADA, **{"If-Match": scene.access_etag}),
    )
    assert put.status_code == 200, put.text
    return own


async def second_tenant(scene: Scene, owner: str) -> dict[str, str]:
    """Another tenant made by ``owner``, with a book: its IRI, the book's IRI, version and chapter."""
    headers = scene.headers(owner)
    tenant = await scene.http.post("/libraries", json=TENANT_BODY, headers=headers)
    assert tenant.status_code == 201, tenant.text
    url = tenant.headers["location"]
    body = {**DUNE_BODY, "label": "Theirs", "chapters": [{"number": 7}]}
    book = await scene.http.post(f"{url}/books", json=body, headers=headers)
    assert book.status_code == 201, book.text
    return {
        "tenant": tenant.json()["id"],
        "book": book.json()["id"],
        "version": book.headers["etag"].strip('"'),
        "chapter": book.json()["chapters"][0]["id"],
    }
