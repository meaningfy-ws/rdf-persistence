"""The gated SPARQL call of a kit (gated-sparql-graphql D-2, D-4), built from the kit's parts."""

from linkml_runtime.utils.schemaview import SchemaView

from rdf_persistence.api.entrypoints.generated.settings.rp_api_settings import ToolkitSettings
from rdf_persistence.api.services.documents import Documents
from rdf_persistence.api.services.gated_sparql import GatedSparql
from rdf_persistence.iris.services.iris import Iris
from rdf_persistence.schema.services.served_structure import internal_predicates
from rdf_persistence.schema.services.vocabulary import RELAY_PLUMBING
from rdf_persistence.tenancy.services.tenancy import Tenancy


def gated_sparql(
    view: SchemaView,
    documents: Documents,
    tenancy: Tenancy,
    iris: Iris,
    settings: ToolkitSettings,
) -> GatedSparql:
    """The gated call over ``settings.sparql``: it refuses the predicates REST never shows of a thing it does show.

    Those are the schema's ``internal`` slots and the relay's plumbing; not the bookkeeping or the
    session-filled predicates, which a query may name (B-1). Its dataset's types are the served
    classes and their descendants.
    """
    refused = frozenset(str(p) for p in (*internal_predicates(view), *RELAY_PLUMBING))
    served = frozenset(
        str(iri) for cls in documents.aggregates.values() for iri in documents.family(cls)
    )
    return GatedSparql(tenancy, iris, settings.sparql, refused, served)
