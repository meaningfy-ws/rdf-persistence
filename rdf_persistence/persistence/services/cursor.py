"""The list cursor of a listing, summary or full body (catalogue-port D-11, D-16; typed-ts-client DD-11): its text, its fingerprint, its checks.

A cursor is the base64url of the JSON of a generated ``ListCursor``: version ``1``, the fingerprint
of the listing that gave it and the position after that page's last item. It is not signed: a
forged cursor only moves the caller's position inside what the caller may read, and its key and
root are written into a query through ``term()``. The fingerprint leaves out the hidden graphs on
purpose: each page reads with the hidden graphs of its own request, so a cursor carries no access
and a change of grants between two pages narrows or widens the next page, never refuses the cursor.
"""

import base64
import hashlib
import json
from collections.abc import Awaitable, Callable
from typing import Any

from rdflib import Graph, Literal, URIRef
from rdflib.exceptions import Error as RdflibError

from rdf_persistence.core.domain.exceptions import BadQuery, SparqlError, StoreUnavailable
from rdf_persistence.core.domain.media import N_TRIPLES
from rdf_persistence.core.domain.sparql import is_absolute_iri, term
from rdf_persistence.persistence.services.catalogue import CataloguePage
from rdf_persistence.persistence.services.generated.rp_persistence_services import (
    Condition,
    KeysetPosition,
    ListCursor,
    ListPlan,
    ListProjection,
    Page,
)

VERSION = 1
FINGERPRINT_DIGITS = 16
_SUBJECT, _PREDICATE = URIRef("urn:rp:cursor"), URIRef("urn:rp:key")
_OTHER_LISTING = "the cursor belongs to another listing or an older schema; start again without it"


def encode(cursor: ListCursor) -> str:
    """The text of ``cursor``: base64url of its JSON, without padding."""
    payload = json.dumps(cursor.model_dump(mode="json", exclude_none=True), separators=(",", ":"))
    return base64.urlsafe_b64encode(payload.encode()).decode().rstrip("=")


def _key_term(text: str) -> Literal:
    """The literal an N-Triples ``text`` writes, and nothing else.

    Raises:
        BadQuery: ``text`` is not exactly one N-Triples literal.
    """
    graph = Graph()
    try:
        graph.parse(data=f"<{_SUBJECT}> <{_PREDICATE}> {text} .\n", format=N_TRIPLES)
    except (RdflibError, ValueError) as error:
        raise BadQuery("the cursor is not one this service gave") from error
    keys = list(graph.objects(_SUBJECT, _PREDICATE))
    if len(graph) != 1 or not isinstance(keys[0], Literal):
        raise BadQuery("the cursor is not one this service gave")
    try:
        term(keys[0])  # rdflib parses datatype IRIs that a query refuses (S3-1)
    except SparqlError as error:
        raise BadQuery("the cursor is not one this service gave") from error
    return keys[0]


def decode(text: str) -> ListCursor:
    """The cursor ``text`` holds.

    Raises:
        BadQuery: ``text`` is not base64url JSON of a cursor, its version is not ``1``, its root is
            no absolute IRI or its key no N-Triples literal.
    """
    try:
        raw = base64.urlsafe_b64decode(text + "=" * (-len(text) % 4))
        cursor = ListCursor.model_validate(json.loads(raw))
    except Exception as error:  # any failure to read is a bad query (D-43)
        raise BadQuery("the cursor is not one this service gave") from error
    if cursor.version != VERSION:
        raise BadQuery("the cursor is not one this service gave")
    position = cursor.position
    if not is_absolute_iri(position.after_root):
        raise BadQuery("the cursor is not one this service gave")
    if position.after_key is not None:
        _key_term(position.after_key)
    return cursor


def key_of(position: KeysetPosition) -> Literal | None:
    """The sort key a decoded ``position`` holds, ``None`` when it holds none."""
    return None if position.after_key is None else _key_term(position.after_key)


def literal_text(key: Literal) -> str:
    """``key`` as one N-Triples literal (rdflib's ``n3()`` can write a triple-quoted one)."""
    graph = Graph()
    graph.add((_SUBJECT, _PREDICATE, key))
    line = graph.serialize(format=N_TRIPLES).strip()
    return line.removeprefix(f"<{_SUBJECT}> <{_PREDICATE}> ").removesuffix(" .")


def _condition_order(condition: Condition) -> tuple[Any, ...]:
    flags = (condition.reference, condition.contains, condition.absent)
    return (
        condition.predicate,
        condition.value,
        tuple(condition.via or ()),
        condition.datatype or "",
        flags,
        tuple(sorted(condition.any_of or ())),
    )


def _dumped(condition: Condition) -> dict[str, Any]:
    """The condition as the fingerprint holds it: its any-of values, a set, in sorted order."""
    dump = condition.model_dump(mode="json", exclude_none=True)
    if condition.any_of:
        dump["any_of"] = sorted(condition.any_of)
    return dump


def _sorted(values: list[str] | None) -> list[str] | None:
    return None if values is None else sorted(values)


def _membership(plan: ListPlan) -> dict[str, object]:
    """The membership the caller asked for, each key only when set (``held_deep`` only when true)."""
    asked = {"held_by": plan.held_by, "not_held_by": plan.not_held_by}
    return {
        **{key: value for key, value in asked.items() if value},
        **({"held_deep": True} if plan.held_deep else {}),
    }


def _apart(plan: ListPlan) -> dict[str, object]:
    """The any-of and text-match conditions, each key only when set, sorted as sets (D-6)."""
    kept = {"any_of": plan.any_of, "match_any": plan.match_any}
    return {
        key: [_dumped(c) for c in sorted(conditions, key=_condition_order)]
        for key, conditions in kept.items()
        if conditions
    }


def fingerprint(plan: ListPlan) -> str:
    """The first 16 hex digits of the SHA-256 of the canonical listing ``plan`` asks for (D-11).

    It holds the class and its family, the conditions, the IRIs, the sort key and direction, the
    projection and the summary predicates, each set in sorted order; so the order of a query string
    does not matter and a schema change that moves a predicate changes it. The membership the caller
    asked for (``held_by``, ``not_held_by``, and ``held_deep`` when true) is part of it, each only
    when set; the IRIs it resolved to (``held_iris``, ``excluded_iris``) are not, as the page, the
    position and the hidden graphs are not.
    """
    canonical = {
        "target": plan.target,
        "targets": _sorted(plan.targets),
        "conditions": [_dumped(c) for c in sorted(plan.conditions or [], key=_condition_order)]
        if plan.conditions is not None
        else None,
        **_apart(plan),
        "iris": _sorted(plan.iris),
        "sort_by": plan.sort_by,
        "descending": bool(plan.descending),
        **({"sort_on_graph": True} if plan.sort_on_graph else {}),
        "projection": ListProjection(plan.projection).value if plan.projection else None,
        "summary_predicates": _sorted(plan.summary_predicates),
        **({"summary_stamps": _sorted(plan.summary_stamps)} if plan.summary_stamps else {}),
        **_membership(plan),
    }
    text = json.dumps(canonical, sort_keys=True, separators=(",", ":"))
    return hashlib.sha256(text.encode()).hexdigest()[:FINGERPRINT_DIGITS]


def next_cursor(plan: ListPlan, position: KeysetPosition) -> str:
    """The cursor text that resumes ``plan``'s listing after ``position``."""
    return encode(ListCursor(version=VERSION, fingerprint=fingerprint(plan), position=position))


def position_after(text: str, plan: ListPlan) -> KeysetPosition:
    """The position the cursor ``text`` holds, given back to the listing ``plan`` that gave it.

    Raises:
        BadQuery: As ``decode``; or the cursor was given by another listing or an older schema.
    """
    cursor = decode(text)
    if cursor.fingerprint != fingerprint(plan):
        raise BadQuery(_OTHER_LISTING)
    return cursor.position


async def cursor_page(
    plan: ListPlan,
    cursor: str | None,
    read: Callable[[ListPlan], Awaitable[CataloguePage]],
    items: Callable[[CataloguePage], Awaitable[list[Any]]],
) -> Page:
    """One page of the keyset listing ``plan``, after the position ``cursor`` holds when it is given.

    ``read`` reads the page of the plan it is given (``plan`` with the position); ``items`` makes
    the page's items of what it read. The page carries ``next_cursor`` when more follow, a cursor
    fingerprinted by ``plan``; past a cursor its ``offset`` is the number of matches before it.

    Raises:
        BadQuery: As ``position_after``.
        StoreUnavailable: The store answered the page without the listing's count.
    """
    after = None if cursor is None else position_after(cursor, plan)
    answer = await read(plan.replaced(after=after))
    if answer.total is None:
        raise StoreUnavailable("the store answered a listing page without its count")
    return Page(
        items=await items(answer),
        total=answer.total,
        limit=plan.limit,
        offset=answer.offset,
        next_cursor=None if answer.next_after is None else next_cursor(plan, answer.next_after),
    )
