"""The query parameters only an HTTP listing takes: ``id``, ``fields`` and ``cursor`` (D-9, D-19).

They are taken out of the query string before ``list_request`` reads the rest, so ``RESERVED`` in
``listing.py`` is unchanged and ``Session.find``, collection rules and validators keep filtering on
a slot of any of these names (RISK-7). Only ``id`` has a meaning yet: ``fields`` and ``cursor``
are reserved names that a listing refuses until the summary listing and the cursor exist.
"""

from collections.abc import Callable, Iterable

from rdf_persistence.core.domain.exceptions import BadQuery
from rdf_persistence.core.domain.sparql import is_absolute_iri
from rdf_persistence.persistence.services.generated.rp_persistence_services import ListRequest
from rdf_persistence.persistence.services.listing import ABSENT, CONTAINS, list_request

ID, FIELDS, CURSOR = "id", "fields", "cursor"
PARAMETERS = frozenset({ID, FIELDS, CURSOR})
# The most distinct IRIs one listing asks for: 50 percent-encoded IRIs stay under h11's request line.
MAX_IRIS = 50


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
    """Refuse a parameter an HTTP listing does not serve yet or ``id`` cannot be filtered by.

    Raises:
        BadQuery: ``fields`` or ``cursor``; ``id~``; or ``absent`` naming ``id``.
    """
    if name in (FIELDS, CURSOR):
        raise BadQuery(f"{name} is not supported yet")
    if name == f"{ID}{CONTAINS}" or (name == ABSENT and value == ID):
        raise BadQuery("id is the identifier: it takes IRIs, not a contains or absent filter")


def _split(params: Iterable[tuple[str, str]]) -> tuple[list[str], list[tuple[str, str]]]:
    """The ``id`` values and the other parameters, each refused as ``_refuse`` says."""
    taken: list[str] = []
    rest: list[tuple[str, str]] = []
    for name, value in params:
        _refuse(name, value)
        if name == ID:
            taken.append(value)
        else:
            rest.append((name, value))
    return taken, rest


def http_list_request(
    params: Iterable[tuple[str, str]], expand_iri: Callable[[str], str]
) -> ListRequest:
    """The listing an HTTP query string asks for: ``list_request`` of the rest, with the ``id`` IRIs.

    ``expand_iri`` reads a compact IRI as the full one (``Documents.expand_iri``).

    Raises:
        BadQuery: ``id`` is not an IRI, is more than ``MAX_IRIS`` distinct, is named in ``id~`` or
            ``absent``; ``fields`` or ``cursor`` is given (not supported yet); or as ``list_request``.
    """
    taken, rest = _split(params)
    return list_request(rest).model_copy(update={"iris": _iris(taken, expand_iri)})
