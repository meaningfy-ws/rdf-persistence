"""The history of one aggregate: the activities that generated or invalidated a version of it (model-extension D-6).

The caller has checked who may read the aggregate and that it is stored; this module decodes each
activity graph the session found as its most specific class, leaves out one its class refuses,
narrows it to the aggregate and orders the page.
"""

import logging
from collections.abc import Callable, Mapping

from linkml_runtime.utils.schemaview import SchemaView
from rdflib import Graph

from rdf_persistence.core.adapters.generated.rp_core_adapters import LogContext
from rdf_persistence.core.adapters.telemetry import log_extra
from rdf_persistence.core.domain.exceptions import StoredDataInvalid
from rdf_persistence.provenance.domain.generated.rp_provenance import Activity
from rdf_persistence.provenance.services.activity_reads import (
    GraphDecoder,
    about,
    decode_activity,
    moment_of,
)
from rdf_persistence.provenance.services.provenance import ClassFinder

log = logging.getLogger(__name__)

type Decode = Callable[[str, Graph], Activity]


def activity_decoder(view: SchemaView, models: ClassFinder, mapper: GraphDecoder) -> Decode:
    """What reads the activity at an IRI of a graph: its most specific class, else ``Activity`` itself."""

    def decode(root: str, graph: Graph) -> Activity:
        try:
            return decode_activity(view, models, mapper, root, graph)
        except LookupError:
            return mapper.from_graph(Activity, root, graph, None)

    return decode


def aggregate_history(graphs: Mapping[str, Graph], iri: str, decode: Decode) -> list[Activity]:
    """The activities in ``graphs``, oldest first, ties by IRI, each narrowed to ``iri``.

    An activity its class refuses is left out and logged at ``WARNING``.
    """
    found: list[Activity] = []
    for root, graph in graphs.items():
        try:
            found.append(about(decode(root, graph), iri))
        except (
            ValueError,
            StoredDataInvalid,
        ):  # pydantic's refusal of the triples, or the mapper's
            log.warning(
                "an activity of the history is unreadable and left out",
                extra=log_extra(
                    LogContext(step="history-activity-skipped", activity_id=root, resource=iri)
                ),
            )
    return sorted(found, key=lambda a: (moment_of(a.started_at_time), a.id))
