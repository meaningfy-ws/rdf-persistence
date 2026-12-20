"""One caller's access to a tenant, read from the tenant's access record in one query (PD-9, PD-10)."""

from functools import cache

from pydantic import ValidationError
from rdflib import Graph, URIRef

from rdf_persistence.access.adapters.generated.callers.rp_access_callers import CallerAccess
from rdf_persistence.access.domain.generated import rp_access, rp_tenancy
from rdf_persistence.access.domain.generated.rp_tenancy import TenantAccess
from rdf_persistence.core.domain.exceptions import NotFound, StoredDataInvalid
from rdf_persistence.core.domain.generated import rp_core
from rdf_persistence.core.domain.sparql import fill, term
from rdf_persistence.iris.domain.layout import graph_iri
from rdf_persistence.iris.services.iris import DEFAULT_IRIS, Iris
from rdf_persistence.persistence.services.mapper import Mapper, generated_models
from rdf_persistence.persistence.services.store import Store
from rdf_persistence.schema.services import vocabulary as v

# The access record's own statements, and the rules that name one principal with their parts.
CONSTRUCT_CALLER_ACCESS = """
CONSTRUCT { $record ?p ?o . ?rule ?rule_p ?rule_o } WHERE {
  GRAPH $graph {
    {
      $record ?p ?o .
      FILTER (?p NOT IN ($p_grants, $p_prohibitions))
    } UNION {
      VALUES ?p { $p_grants $p_prohibitions }
      $record ?p ?rule .
      ?rule $p_assignee $principal ; ?rule_p ?rule_o .
      BIND (?rule AS ?o)
    }
  }
}
"""


@cache
def access_mapper() -> Mapper:
    """The mapper of the access record."""
    return Mapper(v.metamodel(), generated_models(rp_access, rp_core, rp_tenancy))


async def load_caller_access(
    store: Store, system_database: str, tenant: str, principal: str, *, iris: Iris = DEFAULT_IRIS
) -> CallerAccess:
    """The tenant's state and the grants and prohibitions that name ``principal``, in one query.

    The access record is read with one ``CONSTRUCT`` that keeps its own statements and only the
    rules of ``principal``, and decoded by the mapper. ``iris`` is the IRI policy that says where the
    record is (default: the default policy).

    Raises:
        NotFound: The tenant has no access record, or the record cannot be decoded (no state or
            two, an unknown state or action).
        SparqlError: ``tenant`` or ``principal`` is not usable in a query (a ``ValueError``).
    """
    record = iris.access(tenant)
    text = fill(
        CONSTRUCT_CALLER_ACCESS,
        graph=term(graph_iri(str(record))),
        record=term(record),
        principal=term(URIRef(principal)),
        p_grants=term(v.GRANTS),
        p_prohibitions=term(v.PROHIBITIONS),
        p_assignee=term(v.ASSIGNEE),
    )
    stored = (await store.query(system_database, text)).graph
    if stored is None or (record, None, None) not in stored:
        raise NotFound(f"no access record for {tenant}")
    return _caller_access(tenant, record, stored)


def _caller_access(tenant: str, record: URIRef, stored: Graph) -> CallerAccess:
    if len(set(stored.objects(record, v.STATE))) != 1:
        raise NotFound(f"the access record of {tenant} must have exactly one state")
    try:
        decoded = access_mapper().from_graph(
            TenantAccess, str(record), stored, graph_iri(str(record))
        )
    except (ValidationError, ValueError, StoredDataInvalid) as error:
        raise NotFound(f"the access record of {tenant} cannot be read: {error}") from error
    return CallerAccess(
        tenant=tenant,
        state=decoded.state,
        grants=decoded.grants,
        prohibitions=decoded.prohibitions,
    )
