"""The query parameters only an HTTP listing takes: ``id``, ``fields`` and ``cursor`` (D-9, D-19).

They are taken out of the query string before ``list_request`` reads the rest, so ``RESERVED`` in
``schema_structure.py`` is unchanged and ``Session.find``, collection rules and validators keep filtering on
a slot of any of these names (RISK-7). ``cursor`` pages any aggregate listing, summary or full body
(D-11, Q-18, typed-ts-client DD-11): it is read here as text; ``cursor.position_after`` checks it
against the listing that gives it.
"""

from collections.abc import Callable, Iterable

from rdf_persistence.core.domain.exceptions import BadQuery
from rdf_persistence.core.domain.sparql import is_absolute_iri
from rdf_persistence.persistence.services.generated.rp_persistence_services import (
    Filter,
    ListRequest,
)
from rdf_persistence.persistence.services.list_request import CONTAINS, MAX_VALUES, list_request
from rdf_persistence.schema.services.schema_structure import ABSENT, OFFSET

ID, FIELDS, CURSOR = "id", "fields", "cursor"
PARAMETERS = frozenset({ID, FIELDS, CURSOR})
# The most distinct IRIs one listing asks for: 50 percent-encoded IRIs stay under h11's request line.
MAX_IRIS = MAX_VALUES


def _absolute(value: str, expand_iri: Callable[[str], str]) -> str:
    """``value`` as an absolute IRI, a compact one expanded; ``BadQuery`` when it is neither."""
    iri = expand_iri(value)
    if not is_absolute_iri(iri):
        raise BadQuery(f"id takes an IRI, and {value!r} is not one")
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
) -> tuple[list[str], list[str], list[str], list[tuple[str, str]]]:
    """The ``id``, ``fields`` and ``cursor`` values and the other parameters, each refused as ``_refuse`` says."""
    ids: list[str] = []
    fields: list[str] = []
    cursors: list[str] = []
    rest: list[tuple[str, str]] = []
    for name, value in params:
        _refuse(name, value)
        if name == ID:
            ids.append(value)
        elif name == FIELDS:
            fields.append(value)
        elif name == CURSOR:
            cursors.append(value)
        else:
            rest.append((name, value))
    return ids, fields, cursors, rest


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


def http_list_request(
    params: Iterable[tuple[str, str]], expand_iri: Callable[[str], str]
) -> ListRequest:
    """The listing an HTTP query string asks for: ``list_request`` of the rest, with the ``id`` IRIs and the ``fields``.

    ``expand_iri`` reads a compact IRI as the full one (``Documents.expand_iri``). The ``fields``
    names are not checked against a class here (``summaries.checked_fields`` does).

    Raises:
        BadQuery: ``id`` is not an IRI, is more than ``MAX_IRIS`` distinct, is named in ``id~`` or
            ``absent``; ``fields`` is given twice; ``cursor`` is as ``_cursor`` refuses; a filter name has more than
            ``MAX_VALUES`` distinct values (``_grouped``); or as ``list_request``.

    An equality parameter sent with several distinct values is one any-of filter (D-6).
    """
    ids, fields, cursors, rest = _split(params)
    asked = _fields(fields)
    request = list_request(rest)
    return request.replaced(
        filters=_grouped(request.filters),
        iris=_iris(ids, expand_iri),
        fields=asked,
        cursor=_cursor(cursors, rest),
    )
