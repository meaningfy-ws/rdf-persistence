"""What the service-agent tests share: a built activity and its triples (mcp-surface D-9, task 3.1)."""

from datetime import UTC, datetime, timedelta

from rdflib import Graph, URIRef
from rdflib.namespace import PROV

from rdf_persistence.core.domain.generated.rp_core import Principal
from rdf_persistence.provenance.domain.generated.rp_provenance import Activity
from rdf_persistence.provenance.services.provenance import activity_triples, completed
from tests.toy import ADA

RP = "https://meaningfy.ws/ns/rdf-persistence#"
AGENT = "https://example.org/agents/assistant"
ACT = "urn:uuid:7a1e1d6e-2f0b-4c57-9a52-2f2f5d1f6a10"
ACT2 = "urn:uuid:7a1e1d6e-2f0b-4c57-9a52-2f2f5d1f6a11"
STARTED = datetime(2026, 11, 14, 10, 0, tzinfo=UTC)
TYPES = [URIRef(f"{RP}Replace"), PROV.Activity]


def built(*, agent: str | None = None, who: str = ADA) -> Activity:
    return completed(
        [],
        served=None,
        principal=Principal(id=who),
        started=STARTED,
        ended=STARTED + timedelta(seconds=1),
        activity_id=ACT,
        **({"agent": agent} if agent else {}),
    )[0]


def triples(model: Activity, **keywords) -> Graph:
    graph = Graph()
    for triple in activity_triples(model, TYPES, **keywords):
        graph.add(triple)
    return graph
