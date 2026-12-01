"""Test helper: declare a tenant's prefixes in one call (tenant-prefix-registry D-6)."""

from collections.abc import Mapping

from linkml_runtime.utils.schemaview import SchemaView

from rdf_persistence.collaboration.services.generated.rp_collaboration_services import PrefixEntry
from rdf_persistence.collaboration.services.prefixes import PrefixDeclarations
from rdf_persistence.iris.services.iris import Iris
from rdf_persistence.persistence.services.mapper import Mapper
from rdf_persistence.persistence.services.session import Session


async def declare_prefixes(
    session: Session,
    prefixes: Mapping[str, str],
    *,
    view: SchemaView,
    iris: Iris,
    mapper: Mapper,
) -> list[PrefixEntry]:
    """Declare each ``prefix -> namespace`` item of the mapping, in key order.

    The session must carry ``aggregate_keys(view)`` (for example
    ``fake_session(keys=aggregate_keys(view))``): without the keys a prefix is not unique and the
    registry refuses to read the tenant back.

    Returns:
        The entries, one per item, in the order declared.

    Raises:
        InvalidPrefixDeclaration: A prefix or a namespace breaks its rule of form.
        PrefixTaken: The tenant already declares a prefix of the mapping.
    """
    registry = PrefixDeclarations(session, view=view, iris=iris, mapper=mapper)
    return [await registry.declare(name, namespace) for name, namespace in prefixes.items()]
