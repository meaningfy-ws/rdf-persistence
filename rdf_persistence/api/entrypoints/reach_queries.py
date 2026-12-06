"""The queries of the reach routes: the members, referrers and collections of an aggregate, and the cascade of a delete.

Pure functions over a query string or a list of heads, with no route and no request: the document API
reads each query through them (split-the-api-kit D-3). A refused query raises ``BadQuery``, which the
problem handlers turn into a ``400``.
"""

from collections.abc import Iterable

from linkml_runtime.utils.schemaview import SchemaView
from rdflib import URIRef

from rdf_persistence.api.entrypoints.generated.rp_api_entrypoints import CollectionRef
from rdf_persistence.api.entrypoints.route_doc_constants import DEEP
from rdf_persistence.collaboration.services.generated.rp_collaboration_services import MemberList
from rdf_persistence.collaboration.services.reference_collections import collection_classes
from rdf_persistence.collaboration.services.referrer_naming import located
from rdf_persistence.core.domain.exceptions import BadQuery
from rdf_persistence.iris.services.iris import Iris
from rdf_persistence.persistence.services.generated.rp_persistence_services import (
    AggregateHead,
    ListRequest,
)
from rdf_persistence.persistence.services.list_request import page_request
from rdf_persistence.schema.services.specificity import most_specific

CASCADE = "cascade"
CASCADE_MEMBERS = "members"
REFERRERS_REFUSAL = "the referrers of an aggregate are listed by IRI and slot; only with, limit and offset are taken"
WITH = "with"  # the query parameter that adds to a listed item what it names
WITH_LABEL = "label"


def collection_items(
    view: SchemaView, iris: Iris, listed: MemberList, heads: Iterable[AggregateHead]
) -> list[CollectionRef]:
    """One ``CollectionRef`` per head that is of a collection class, in head order (DEC-1, DEC-2).

    ``collection_class`` is the most specific of the collection classes among the head's types;
    ``by_rule`` is membership of ``listed.by_rule_iris``; the address is ``located``'s (that of the most
    specific served root that holds it), or neither part. An IRI of ``listed`` with no head (deleted
    since) gives no item.
    """
    classes = collection_classes(view)
    by_rule = set(listed.by_rule_iris or [])
    refs = (_collection_ref(view, iris, head, classes, by_rule) for head in heads)
    return [ref for ref in refs if ref is not None]


def _collection_ref(
    view: SchemaView,
    iris: Iris,
    head: AggregateHead,
    classes: dict[URIRef, str],
    by_rule: set[str],
) -> CollectionRef | None:
    """The ``CollectionRef`` of one head, or none when it is of no collection class."""
    chosen = most_specific(
        view, {classes[URIRef(t)] for t in head.head_types if URIRef(t) in classes}
    )
    if chosen is None:
        return None
    path, found = located(view, iris, chosen, head.head_iri) or (None, None)
    return CollectionRef(
        collection=head.head_iri,
        collection_class=chosen,
        collection_rp_path=path,
        collection_id=found,
        by_rule=head.head_iri in by_rule,
    )


def member_query(params: Iterable[tuple[str, str]]) -> tuple[bool, int, int]:
    """``(deep, limit, offset)`` of the query string of a collection's members (PD-4).

    ``deep`` is ``true`` or ``false`` in lower case, given once, and ``false`` when absent; paging is
    the listings' own. A filter, ``absent`` or ``sort`` is refused: the members are listed by IRI.

    Raises:
        BadQuery: ``deep`` is neither ``true`` nor ``false`` or is given twice, paging is out of
            range, or the query holds a filter, ``absent`` or ``sort``.
    """
    pairs = list(params)
    deep = _deep_values(pairs)
    request = page_request(
        ((name, value) for name, value in pairs if name != DEEP),
        "the members of a collection are listed by IRI; only deep, limit and offset are taken",
    )
    return deep == ["true"], request.limit, request.offset


def _deep_values(pairs: list[tuple[str, str]]) -> list[str]:
    """The values of ``deep``, at most one and ``true`` or ``false``."""
    deep = [value for name, value in pairs if name == DEEP]
    if len(deep) > 1 or any(value not in ("true", "false") for value in deep):
        raise BadQuery("deep is true or false")
    return deep


def referrer_query(params: Iterable[tuple[str, str]]) -> tuple[bool, ListRequest]:
    """``(labelled, paging)`` of the query string of an aggregate's referrers (D-3).

    ``labelled`` is ``True`` for ``with=label`` given once, ``False`` when ``with`` is absent;
    paging is the listings' own. A filter, ``absent`` or ``sort`` is refused.

    Raises:
        BadQuery: ``with`` is not ``label`` or is given twice, paging is out of range, or the query
            holds a filter, ``absent`` or ``sort``.
    """
    pairs = list(params)
    asked = [value for name, value in pairs if name == WITH]
    if asked not in ([], [WITH_LABEL]):
        raise BadQuery("with is label, given once")
    request = page_request(((n, v) for n, v in pairs if n != WITH), REFERRERS_REFUSAL)
    return bool(asked), request


def cascade_of(params: Iterable[tuple[str, str]]) -> bool:
    """Whether the query string of a delete asks for the members to go too (PD-7).

    Absent is ``False``; ``cascade=members`` given once is ``True``.

    Raises:
        BadQuery: ``cascade`` is given twice or with another value.
    """
    values = [value for name, value in params if name == CASCADE]
    if not values:
        return False
    if values != [CASCADE_MEMBERS]:
        raise BadQuery("cascade is members")
    return True
