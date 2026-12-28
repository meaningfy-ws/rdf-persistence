"""What each write of ``graphql_parity.feature`` leaves (graphql-read-write D-18, INV-2, INV-4).

``tests.parity_world`` holds the steps and builds the two tenants of a row, ``tests.parity_write_cases``
the writes; this module sends one to each surface and reads what it left: the statements added and
removed in the tenant's database, with each IRI, version and time mapped, the kinds of activity, and
the answer or the problem.
"""

import json
import re
from collections import Counter
from dataclasses import dataclass
from typing import Any

from rdflib import BNode, Graph, Literal, URIRef
from rdflib.namespace import RDF, XSD

from rdf_persistence.api.entrypoints.graphql_schema import build_schema
from rdf_persistence.core.domain.media import PROBLEM_JSON
from rdf_persistence.schema.services import vocabulary as v
from tests.parity_write_cases import Write, text_of
from tests.toy_service import ADA

_ID = re.compile(r"[0-9a-f]{8}(?:-[0-9a-f]{4}){3}-[0-9a-f]{12}")
_MINTED = "00000000-0000-4000-8000-"  # the parity world's counter; any other UUID is a version
_SHAPE = URIRef("urn:parity:shape")


@dataclass
class Left:
    """What a surface answered to a write, and what the write left in its tenant."""

    answer: dict[str, Any] | None
    problem: dict[str, Any] | None
    added: Graph
    removed: Graph
    activities: list[tuple[str, ...]]  # the classes of each new activity


async def _statements(world: Any, library: Any) -> set[tuple[Any, ...]]:
    """Every statement of the tenant's database, but the relay's own marks, which come when they come."""
    # by its whole name: each parity world on a server mints the same tenant ids, under its own prefix
    dataset = world.service.kit.tenancy.database_of(library.scene.tenant_iri)
    rows = await world.service.store.query(
        dataset, "SELECT ?g ?s ?p ?o WHERE { GRAPH ?g { ?s ?p ?o } }"
    )
    found = {tuple(row) for row in rows if row[2] not in v.RELAY_PLUMBING}
    assert not any(isinstance(term, BNode) for row in found for term in row), "no blank node"
    return found


def _named(world: Any, text: str) -> str:
    """``text`` with each UUID as its aggregate's name, or ``*``: what a write minted has no name."""
    return _ID.sub(lambda m: world.names.get(m[0], "*"), text)


def _as_graph(world: Any, rows: set[tuple[Any, ...]]) -> Graph:
    """The statements as one graph, each a node of its four terms, with what the write minted blank.

    A blank node keeps the shape of its IRI, so two graphs are isomorphic only if the writes left the
    same structure, whatever order each minted its parts in. Versions and times are masked.
    """
    graph = Graph()

    def said(term: Any) -> Any:
        if isinstance(term, Literal):
            if term.datatype == XSD.dateTime:
                return Literal("a time")
            return Literal(_named(world, str(term)), lang=term.language, datatype=term.datatype)
        shape = URIRef(_named(world, str(term)))
        if not any(u.startswith(_MINTED) and u not in world.names for u in _ID.findall(str(term))):
            return shape
        node = BNode(_ID.sub(lambda m: m[0].replace("-", ""), str(term)).rsplit("//", 1)[-1])
        graph.add((node, _SHAPE, shape))
        return node

    for row in rows:
        quad = BNode()
        for place, term in zip("gspo", row, strict=True):
            graph.add((quad, URIRef(f"urn:parity:{place}"), said(term)))
    return graph


def lines(graph: Graph) -> Counter[str]:
    """The statements of ``_as_graph`` as text, a blank node by its shape: what a failure shows."""

    def text(node: Any, place: str) -> str:
        term = graph.value(node, URIRef(f"urn:parity:{place}"))
        return (graph.value(term, _SHAPE) or term).n3()

    quads = set(graph.subjects(URIRef("urn:parity:g")))
    return Counter(" ".join(text(quad, place) for place in "gspo") for quad in quads)


def _answered(world: Any, value: dict[str, Any]) -> dict[str, Any]:
    found = json.loads(_named(world, json.dumps(value)))
    return found | {key: "a time" for key in ("created", "modified") if found.get(key)}


def _url(library: Any, write: Write, iri: str) -> str:
    base = f"{library.scene.tenant}/{write.collection}"
    return f"{base}/{iri.rsplit('/', 1)[1]}" if iri else base


async def _prepare(world: Any, library: Any, write: Write) -> tuple[str, str]:
    """Do the write's setup as ada; the target's IRI and the version the write sends."""
    if not write.target:
        return "", ""
    scene, iri = library.scene, library.iris[write.target]
    url = _url(library, write, iri)

    async def version() -> str:
        answer = await world.http.get(url, headers=scene.headers(ADA))
        assert answer.status_code == 200, answer.text
        return answer.headers["etag"].strip('"')

    read = await version()
    if write.setup:
        headers = scene.headers(ADA, **{"If-Match": f'"{read}"'})
        if write.setup == "outdated":
            done = await world.http.put(url, json=text_of("Changed"), headers=headers)
        else:
            body = {"target_state": write.setup}
            done = await world.http.post(f"{url}/transitions", json=body, headers=headers)
        assert done.is_success, done.text
        if write.setup != "outdated":
            read = await version()
    return iri, read


async def _rest(
    world: Any, library: Any, who: str, write: Write, iri: str, version: str
) -> tuple[dict[str, Any] | None, dict[str, Any] | None]:
    """The write over the HTTP API: its document, or its problem."""
    scene = library.scene
    url = _url(library, write, iri)
    headers = scene.headers(who, **({"If-Match": f'"{version}"'} if version else {}))
    body = None if write.body is None else json.loads(world.filled(library, json.dumps(write.body)))
    if body is not None and write.served:
        body["type"] = write.kind
    if write.verb == "move":
        move = {"target_state": write.to} | ({"comment": write.comment} if write.comment else {})
        answer = await world.http.post(f"{url}/transitions", json=move, headers=headers)
    else:
        method = {"create": "POST", "update": "PUT", "delete": "DELETE"}[write.verb]
        answer = await world.http.request(method, url, json=body, headers=headers)
    if not answer.is_success:
        assert answer.headers["content-type"] == PROBLEM_JSON, answer.text
        problem = answer.json()  # whole: a problem may carry members of its own
        problem.pop("instance", None)
        return None, problem
    if write.verb == "delete":
        return None, None
    if write.verb == "move":  # the route answers the transition, so the book is read back
        answer = await world.http.get(url, headers=scene.headers(ADA))
    return answer.json(), None


def _as_input(value: Any) -> Any:
    """A REST value as the input types take it: a typed part under its class in a ``@oneOf``."""
    if isinstance(value, list):
        return [_as_input(item) for item in value]
    if not isinstance(value, dict):
        return value
    fields = {key: _as_input(item) for key, item in value.items() if key != "type"}
    kind = value.get("type")
    return {kind[0].lower() + kind[1:]: fields} if kind else fields


def _mutation(world: Any, write: Write, iri: str, version: str, selection: str) -> dict[str, Any]:
    """The GraphQL request of the write; an update names every slot of its patch type."""
    declared = ["$id: ID!", "$version: String!"] if iri else []
    variables: dict[str, Any] = {"id": iri, "version": version} if iri else {}
    if write.verb == "create":
        declared.append(f"$input: {write.kind}Input!")
        variables["input"] = _as_input(write.body)
    elif write.verb == "update":
        patch = build_schema(world.service.kit).type_map[f"{write.kind}Patch"]
        slots = [s for s in patch.fields if s not in write.closed]  # type: ignore[attr-defined]
        body = write.body or {}
        assert set(body) <= set(slots), f"the body names what the patch has not: {slots}"
        declared.append(f"$set: {write.kind}Patch!")
        variables["set"] = {slot: _as_input(body.get(slot)) for slot in slots}
    elif write.verb == "move":
        declared.append("$to: String!")
        variables["to"] = write.to
        if write.comment:
            declared.append("$comment: String")
            variables["comment"] = write.comment
    args = ", ".join(f"{name}: ${name}" for name in variables)
    selected = "id" if write.verb == "delete" else f"{selection} version"
    query = f"mutation({', '.join(declared)}) {{ {write.field}({args}) {{ {selected} }} }}"
    return {"query": query, "variables": variables}


async def _graphql(
    world: Any, library: Any, who: str, write: Write, iri: str, version: str, selection: str
) -> tuple[dict[str, Any] | None, dict[str, Any] | None]:
    """The write over GraphQL: its result without ``version``, which is checked here, or its problem."""
    scene = library.scene
    request = _mutation(world, write, iri, version, selection)
    request["variables"] = json.loads(world.filled(library, json.dumps(request["variables"])))
    sent = await world.http.post(
        f"{scene.tenant}/rp-graphql", json=request, headers=scene.headers(who)
    )
    answer = sent.json()
    assert "data" in answer, f"the mutation itself is wrong: {sent.text}"
    found = answer["data"][write.field]
    if found is None:
        (error,) = answer["errors"]
        assert error["path"] == [write.field], error
        problem = error["extensions"]["problem"]
        problem.pop("instance", None)
        return None, problem
    assert "errors" not in answer, answer
    if write.verb == "delete":
        assert found == {"id": iri}, "the deleted IRI"
        return None, None
    stored = await world.http.get(_url(library, write, found["id"]), headers=scene.headers(ADA))
    assert found.pop("version") == stored.headers["etag"].strip('"'), "the version it left"
    return found, None


async def left_by(world: Any, who: str, write: Write, selection: str) -> tuple[Left, Left]:
    """The write over the HTTP API in the first tenant, and over GraphQL in the second."""
    both = []
    for library, surface in ((world.first, "rest"), (world.second, "graphql")):
        iri, version = await _prepare(world, library, write)
        before = await _statements(world, library)
        if surface == "rest":
            answer, problem = await _rest(world, library, who, write, iri, version)
        else:
            answer, problem = await _graphql(world, library, who, write, iri, version, selection)
        after = await _statements(world, library)
        added, removed = after - before, before - after
        started = {row[1] for row in added if row[2] == v.ACTIVITY_STARTED}
        both.append(
            Left(
                None if answer is None else _answered(world, answer),
                None if problem is None else json.loads(_named(world, json.dumps(problem))),
                _as_graph(world, added),
                _as_graph(world, removed),
                sorted(
                    tuple(sorted(str(o) for _, s, p, o in added if s == node and p == RDF.type))
                    for node in started
                ),
            )
        )
    return both[0], both[1]
