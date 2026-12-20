"""What a restore checks of a dump before anything is created: its format, its schema, its stamp and its IRI policy (PD-5, PD-15, PD-25.9).

The checks read the manifest and the parsed stamps graph only; ``tenant_dump`` calls them while it reads the
archive, so a refused dump leaves nothing behind.
"""

from collections.abc import Sequence

from linkml_runtime.utils.schemaview import SchemaView
from rdflib import Dataset, URIRef

from rdf_persistence.core.domain.exceptions import InvalidBody, InvalidIri
from rdf_persistence.core.services.yaml_files import shown
from rdf_persistence.iris.services.iri_policy import effective_policy, policy_differences
from rdf_persistence.iris.services.iris import Iris
from rdf_persistence.migrations.services.migrations import SchemaChain, versions
from rdf_persistence.schema.services import vocabulary as v
from rdf_persistence.tenancy.services.generated.rp_tenancy_services import TenantDump
from rdf_persistence.tenancy.services.tenant_move import glued_templates

FORMAT_VERSION = 1


def check_schema(manifest: TenantDump, view: SchemaView, chains: Sequence[SchemaChain]) -> None:
    """The dump's schema is the service's and its version is one of the chain's (PD-15)."""
    own = view.schema.id
    if manifest.schema_id != own:
        raise InvalidBody(
            f"the dump is of schema {shown(manifest.schema_id)}, this service has {own}"
        )
    chain = dict(chains)[str(own)]
    if manifest.schema_version not in versions(chain):
        known = ", ".join(repr(version) for version in versions(chain))
        raise InvalidBody(
            f"the dump is of schema {own} version {shown(manifest.schema_version)}, which this service does not have: its versions are {known}"
        )


def check_stamp_agrees(
    manifest: TenantDump, parsed: Dataset, view: SchemaView, stamps_graph: URIRef
) -> None:
    """The manifest's version is the dump's own stamp of the consumer's schema (PD-25.9).

    A missing or doubled stamp is left to ``migrate_dataset``, which names it.
    """
    held = set(
        parsed.graph(stamps_graph).objects(URIRef(str(view.schema.id)), v.DATA_SCHEMA_VERSION)
    )
    if len(held) == 1 and (stamp := str(next(iter(held)))) != manifest.schema_version:
        raise InvalidBody(
            f"the manifest says version {shown(manifest.schema_version)}, the dump's stamp of {view.schema.id} is {shown(stamp)}"
        )


def check_manifest(
    manifest: TenantDump, view: SchemaView, iris: Iris, *, chains: Sequence[SchemaChain]
) -> None:
    """PD-5, first half: what the manifest alone tells (the service's policy and schema against the dump's)."""
    if manifest.format_version != FORMAT_VERSION:
        raise InvalidBody(
            f"the dump has format version {manifest.format_version}, this service reads {FORMAT_VERSION}"
        )
    check_schema(manifest, view, chains)
    # an older dump has no application_template or activity_template: each reads as the default, as a recorded policy does (PD-11, PD-8)
    dumped_policy = effective_policy(manifest.iri_policy, iris.settings)
    if differing := policy_differences(dumped_policy, iris.effective_policy):
        raise InvalidBody(
            f"the dump was made under another IRI policy: {', '.join(differing)} differ"
        )
    if glued := glued_templates(iris.effective_policy):
        raise InvalidBody(
            f"the IRI policy puts the tenant id next to a letter, a digit or a variable in {', '.join(glued)}, so a dump cannot be moved to a new tenant"
        )
    try:
        consistent = iris.tenant_id_of(manifest.source_tenant) == manifest.source_tenant_id
    except InvalidIri:
        consistent = False
    if not consistent:
        raise InvalidBody(
            f"{manifest.source_tenant} is not a tenant with id {manifest.source_tenant_id}"
        )
