"""The request side of a listing (PD-15): what a page of aggregates asks for.

The query string becomes a ``ListRequest``: filtered on the type's slots (equality, or contains
for a name ending in ``~``), ordered by IRI or by one slot, and cut into a page.
"""

import re
from collections import defaultdict
from collections.abc import Iterable, Mapping
from typing import Final

from linkml_runtime.linkml_model.meta import ClassDefinition
from linkml_runtime.utils.formatutils import underscore
from linkml_runtime.utils.schemaview import SchemaView
from pydantic import ValidationError

from rdf_persistence.core.domain.exceptions import BadQuery
from rdf_persistence.persistence.services.generated.rp_persistence_services import (
    Filter,
    ListRequest,
)
from rdf_persistence.schema.services import vocabulary as v
from rdf_persistence.schema.services.schema_structure import (
    ABSENT,
    LIMIT,
    OFFSET,
    RESERVED,
    SORT,
    family_listable_slots,
)

# The most distinct values one parameter takes (listing-queries D-1); ``id`` is bound by the same number.
MAX_VALUES: Final = 50
# The names a listing sorts and summarises by, to the stamp predicate of the aggregate's graph (D-2).
STAMPS: Final = {"created": v.CREATED, "modified": v.MODIFIED}

# The largest page a listing gives: the bound the generated request model enforces.
PAGE = next(m.le for m in ListRequest.model_fields["limit"].metadata if hasattr(m, "le"))
# The furthest position a page can start at: the bound the generated request model enforces.
MAX_OFFSET = next(m.le for m in ListRequest.model_fields["offset"].metadata if hasattr(m, "le"))
# A parameter name ending in it asks for a contains filter on the name without it.
CONTAINS = "~"
DESCENDING = "-"
# A slot name with it crosses references: ``written_by.label`` is the label of the book's author.
PATH = "."
# The most references a filter crosses.
MAX_HOPS = 3
_DIGITS = re.compile(r"[0-9]+")


def _number(name: str, values: list[str]) -> int | None:
    """The one non-negative whole number a parameter holds, or None when it is not sent."""
    if not values:
        return None
    if len(values) > 1 or not _DIGITS.fullmatch(values[0]):
        raise BadQuery(f"{name} must be given once, as a whole number")
    return int(values[0])


def _sent(params: Iterable[tuple[str, str]]) -> defaultdict[str, list[str]]:
    sent: defaultdict[str, list[str]] = defaultdict(list)
    for name, value in params:
        sent[name].append(value)
    return sent


def _paging(sent: Mapping[str, list[str]]) -> dict[str, int]:
    """The ``limit`` and ``offset`` that were sent, as whole numbers."""
    numbers = {name: _number(name, sent.get(name, [])) for name in (LIMIT, OFFSET)}
    return {name: number for name, number in numbers.items() if number is not None}


def list_request(params: Iterable[tuple[str, str]]) -> ListRequest:
    """The listing a query string asks for: ``limit``, ``offset``, ``sort``, ``absent``, every other parameter a filter.

    A name ending in ``~`` is a contains filter on the name without that last ``~`` (``label~=dune``);
    any other name is an equality filter. The value is taken as sent. The reserved names are compared
    before the ``~`` is stripped, so ``sort~`` is a filter on the slot ``sort``. Each ``absent`` value
    names a slot the aggregates must hold no value for (``absent=published``).

    Raises:
        BadQuery: ``limit`` is not between 1 and ``PAGE``, ``offset`` is not between 0 and
            ``MAX_OFFSET``, a number is not a whole number, or ``limit``, ``offset`` or ``sort``
            is given twice.
    """
    sent = _sent(params)
    if len(sent[SORT]) > 1:
        raise BadQuery("sort must be given once")
    filters = [
        Filter(slot=name.removesuffix(CONTAINS), value=value, contains=name.endswith(CONTAINS))
        for name, values in sent.items()
        if name not in RESERVED
        for value in values
    ] + [Filter(slot=name, value="", absent=True) for name in sent[ABSENT]]
    try:
        return ListRequest(
            **_paging(sent), sort=sent[SORT][0] if sent[SORT] else None, filters=filters or None
        )
    except ValidationError as error:
        raise BadQuery(
            f"limit is between 1 and {PAGE} and offset between 0 and {MAX_OFFSET}"
        ) from error


def page_request(params: Iterable[tuple[str, str]], refusal: str) -> ListRequest:
    """The paging a query string asks for, where a filter, ``absent`` or ``sort`` is not taken (PD-2).

    Raises:
        BadQuery: ``refusal`` when the query holds a filter, ``absent`` or ``sort``; else as
            ``list_request`` for paging.
    """
    request = list_request(params)
    if request.filters or request.sort:
        raise BadQuery(refusal)
    return request


def sort_keys(view: SchemaView, cls: ClassDefinition) -> list[str]:
    """The keys a listing of ``cls`` may be ordered by, ascending then descending: the identifier, the family's listable slots and the stamps no slot is named like."""
    identifier = view.get_identifier_slot(cls.name)
    slots = family_listable_slots(view, cls)
    names = [
        *([underscore(identifier.name)] if identifier else []),
        *sorted(slots),
        *(stamp for stamp in STAMPS if stamp not in slots),
    ]
    return [*names, *(f"{DESCENDING}{name}" for name in names)]
