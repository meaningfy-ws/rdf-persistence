"""The gated SPARQL call of a kit (gated-sparql-graphql D-4, D-31), built from the kit's parts."""

from linkml_runtime.utils.schemaview import SchemaView

from rdf_persistence.api.entrypoints.generated.settings.rp_api_settings import ToolkitSettings
from rdf_persistence.api.services.documents import Documents
from rdf_persistence.api.services.gated_sparql import GatedSparql, served_predicates
from rdf_persistence.iris.services.iris import Iris
from rdf_persistence.tenancy.services.tenancy import Tenancy


def gated_sparql(
    view: SchemaView,
    documents: Documents,
    tenancy: Tenancy,
    iris: Iris,
    settings: ToolkitSettings,
) -> GatedSparql:
    """The gated call over ``settings.sparql``, for the classes ``documents`` serves.

    Its dataset's types are the served classes and their descendants; a query names the predicates of
    their slots and of the activities (``served_predicates``).
    """
    classes = documents.aggregates.values()
    targets = frozenset(str(iri) for cls in classes for iri in documents.family(cls))
    return GatedSparql(tenancy, iris, settings.sparql, served_predicates(view, classes), targets)
