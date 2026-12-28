"""The query parameters only an HTTP listing takes: ``id``, ``fields``, ``cursor``, ``held_by``, ``not_held_by``, ``deep``, ``q`` and ``q_in`` (D-4, D-9, D-19).

They are taken out of the query string before ``list_request`` reads the rest, so ``RESERVED`` in
``schema_structure.py`` is unchanged and ``Session.find``, collection rules and validators keep filtering on
a slot of any of these names (RISK-7). ``cursor`` pages any aggregate listing, summary or full body
(D-11, Q-18, typed-ts-client DD-11): it is read here as text; ``cursor.position_after`` checks it
against the listing that gives it. ``held_by`` and ``not_held_by`` name a collection (an IRI, given at
most once) and ``deep`` (``true`` or ``false``) widens it to its sub-collections; they are only read
here: the API entrypoint resolves the members (listing-queries D-3).
"""

from collections.abc import Callable, Iterable

from rdf_persistence.core.domain.exceptions import BadQuery
from rdf_persistence.core.domain.sparql import is_absolute_iri
from rdf_persistence.persistence.services.generated.rp_persistence_services import (
    Filter,
    ListRequest,
)
from rdf_persistence.persistence.services.generated.settings.rp_persistence_settings import (
    LimitSettings,
)
from rdf_persistence.persistence.services.list_request import CONTAINS, MAX_VALUES, list_request
from rdf_persistence.schema.services.schema_families import ABSENT, OFFSET

ID, FIELDS, CURSOR = "id", "fields", "cursor"
HELD_BY, NOT_HELD_BY, DEEP = "held_by", "not_held_by", "deep"
Q, Q_IN = "q", "q_in"
DEEP_VALUES = {"true": True, "false": False}
PARAMETERS = frozenset({ID, FIELDS, CURSOR, HELD_BY, NOT_HELD_BY, DEEP, Q, Q_IN})
# The most distinct IRIs one listing asks for: 50 percent-encoded IRIs stay under h11's request line.
MAX_IRIS = MAX_VALUES


def _absolute(value: str, expand_iri: Callable[[str], str], name: str = ID) -> str:
    """``value`` as an absolute IRI, a compact one expanded; ``BadQuery`` naming ``name`` when it is neither."""
    iri = expand_iri(value)
    if not is_absolute_iri(iri):
        raise BadQuery(f"{name} takes an IRI, and {value!r} is not one")
    return iri


def _iris(values: list[str], expand_iri: Callable[[str], str]) -> list[str] | None:
    """The distinct absolute IRIs of the ``id`` values, in the order sent; ``None`` when none was sent.

    Raises:
        BadQuery: A value is not an absolute or compact IRI, or more than ``MAX_IRIS`` are distinct.
    """
    iris = list(dict.fromkeys(_absolute(value, expand_iri) for value in values))
    if len(iris) > MAX_IRIS:
        raise BadQuery(f"id takes at most {MAX_IRIS} distinct IRIs")
    return iris or None


def _refuse(name: str, value: str) -> None:
    """Refuse what ``id`` cannot be filtered by.

    Raises:
        BadQuery: ``id~``; or ``absent`` naming ``id``.
    """
    if name == f"{ID}{CONTAINS}" or (name == ABSENT and value == ID):
        raise BadQuery("id is the identifier: it takes IRIs, not a contains or absent filter")


def _fields(given: list[str]) -> list[str] | None:
    """The slot names ``fields`` asks for, distinct and in the order sent; ``None`` when it was not sent.

    ``fields=`` is an empty list: the class's default summary (D-8).

    Raises:
        BadQuery: ``fields`` is given more than once.
    """
    if len(given) > 1:
        raise BadQuery(f"{FIELDS} is a comma-separated list: give it once")
    if not given:
        return None
    text = given[0].strip()
    return list(dict.fromkeys(name.strip() for name in text.split(","))) if text else []


def _split(
    params: Iterable[tuple[str, str]],
) -> tuple[dict[str, list[str]], list[tuple[str, str]]]:
    """The values of each reserved name (``PARAMETERS``) and the other parameters, each refused as ``_refuse`` says."""
    reserved: dict[str, list[str]] = {name: [] for name in PARAMETERS}
    rest: list[tuple[str, str]] = []
    for name, value in params:
        _refuse(name, value)
        if name in reserved:
            reserved[name].append(value)
        else:
            rest.append((name, value))
    return reserved, rest


def _once(name: str, given: list[str]) -> str | None:
    """The one value of ``name``; ``None`` when it was not sent.

    Raises:
        BadQuery: ``name`` is given more than once.
    """
    if len(given) > 1:
        raise BadQuery(f"{name} must be given once")
    return given[0] if given else None


def _membership(
    reserved: dict[str, list[str]], expand_iri: Callable[[str], str]
) -> tuple[str | None, str | None, bool | None]:
    """The ``held_by`` and ``not_held_by`` IRIs and the ``deep`` flag; each ``None`` when it was not sent.

    Raises:
        BadQuery: One is given twice; a collection is not an IRI; ``deep`` is not ``true`` or
            ``false``, or comes with neither ``held_by`` nor ``not_held_by``.
    """
    held = _once(HELD_BY, reserved[HELD_BY])
    excluded = _once(NOT_HELD_BY, reserved[NOT_HELD_BY])
    deep = _once(DEEP, reserved[DEEP])
    if deep is not None and deep not in DEEP_VALUES:
        raise BadQuery(f"{DEEP} is true or false, and {deep!r} is neither")
    if deep is not None and held is None and excluded is None:
        raise BadQuery(f"{DEEP} widens {HELD_BY} or {NOT_HELD_BY}: it cannot be given alone")
    return (
        None if held is None else _absolute(held, expand_iri, HELD_BY),
        None if excluded is None else _absolute(excluded, expand_iri, NOT_HELD_BY),
        None if deep is None else DEEP_VALUES[deep],
    )


def _match(reserved: dict[str, list[str]]) -> tuple[str | None, list[str] | None]:
    """The text ``q`` seeks and the distinct slot names of ``q_in`` (comma-separated, repeatable), in the order sent.

    Raises:
        BadQuery: ``q`` is given twice or empty, ``q_in`` has an empty name, or only one of them is sent.
    """
    text = _once(Q, reserved[Q])
    if text is None and not reserved[Q_IN]:
        return None, None
    names = [name.strip() for value in reserved[Q_IN] for name in value.split(",")]
    if not text or not names or not all(names):
        raise BadQuery(
            f"{Q} (a text) goes with {Q_IN} (comma-separated slot names); neither may be empty"
        )
    return text, list(dict.fromkeys(names))


def _cursor(given: list[str], rest: list[tuple[str, str]]) -> str | None:
    """The cursor text sent; ``None`` when there is none.

    Raises:
        BadQuery: ``cursor`` is given more than once, or with an ``offset``.
    """
    if not given:
        return None
    if len(given) > 1:
        raise BadQuery(f"{CURSOR} must be given once")
    if any(name == OFFSET for name, _ in rest):
        raise BadQuery(f"a {CURSOR} gives the page's position: {OFFSET} cannot go with it")
    return given[0]


def _grouped(filters: list[Filter] | None) -> list[Filter] | None:
    """``filters`` with the equality filters of one slot name sent with several distinct values made one any-of filter (D-6).

    The one filter stands where the name was first sent, holds the distinct values sorted, and its
    ``value`` is the first of them, so a query string in another order plans the same.

    Raises:
        BadQuery: A name has more than ``MAX_VALUES`` distinct values.
    """
    if filters is None:
        return None
    values: dict[str, set[str]] = {}
    for f in filters:
        if _equality(f):
            values.setdefault(f.slot, set()).add(f.value)
    made = {slot: _equal_to_any(slot, distinct) for slot, distinct in values.items()}
    grouped: list[Filter] = []
    for f in filters:
        if not _equality(f):
            grouped.append(f)
        elif made[f.slot] not in grouped:  # its name's group, or its plain filter, is not in yet
            grouped.append(made[f.slot])
    return grouped


def _equality(filter_: Filter) -> bool:
    return not filter_.contains and not filter_.absent


def _equal_to_any(slot: str, values: set[str]) -> Filter:
    """The filter that a slot holds one of ``values``: a plain one for one value, else any-of, sorted.

    Raises:
        BadQuery: There are more than ``MAX_VALUES`` values.
    """
    if len(values) > MAX_VALUES:
        raise BadQuery(f"{slot} takes at most {MAX_VALUES} distinct values")
    distinct = sorted(values)
    return Filter(slot=slot, value=distinct[0], any_of=distinct if len(distinct) > 1 else None)


def _bounded(filters: list[Filter] | None, most: int) -> None:
    """Refuse more than ``most`` contains texts, over all slots and repeats included: each is a text filter in the store.

    Raises:
        BadQuery: There are more.
    """
    if sum(bool(f.contains) for f in filters or ()) > most:
        raise BadQuery(f"a listing takes at most {most} contains texts")


def http_list_request(
    params: Iterable[tuple[str, str]],
    expand_iri: Callable[[str], str],
    max_contains: int = LimitSettings.model_fields["max_contains"].default,
) -> ListRequest:
    """The listing an HTTP query string asks for: ``list_request`` of the rest, with the ``id`` IRIs, the ``fields``
    and the membership parameters (``held_by``, ``not_held_by``, ``deep``).

    ``expand_iri`` reads a compact IRI as the full one (``Documents.expand_iri``). The ``fields``
    names are not checked against a class here (``summaries.checked_fields`` does), nor is a
    collection (the API entrypoint resolves it).

    Raises:
        BadQuery: ``id`` is not an IRI, is more than ``MAX_IRIS`` distinct, is named in ``id~`` or
            ``absent``; ``fields`` is given twice; ``cursor`` is as ``_cursor`` refuses; the
            membership parameters are as ``_membership`` refuses; a filter name has more than
            ``MAX_VALUES`` distinct values (``_grouped``); there are more than ``max_contains``
            contains texts; or as ``list_request``.

    An equality parameter sent with several distinct values is one any-of filter (D-6).
    """
    reserved, rest = _split(params)
    asked = _fields(reserved[FIELDS])
    request = list_request(rest)
    _bounded(request.filters, max_contains)
    held_by, not_held_by, held_deep = _membership(reserved, expand_iri)
    match_text, match_slots = _match(reserved)
    return request.replaced(
        filters=_grouped(request.filters),
        iris=_iris(reserved[ID], expand_iri),
        fields=asked,
        cursor=_cursor(reserved[CURSOR], rest),
        held_by=held_by,
        not_held_by=not_held_by,
        held_deep=held_deep,
        match_text=match_text,
        match_slots=match_slots,
    )
