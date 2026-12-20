"""The provenance warning (#781, D-19): a schema with aggregate roots imports ``rp_provenance``.

Every write records an activity, and the relay decodes it against the application's schema; without
the module it cannot, so the activity is marked failed and no event is published. A warning, not a
refusal: it never fails the run.
"""

from pathlib import Path

from linkml_runtime.utils.schemaview import SchemaView

from rdf_persistence.schema.services.schema_roots import aggregate_roots
from rdf_persistence.schema.services.schema_slots import is_toolkit_schema, own_classes, own_schemas
from rdf_persistence_generation.config import toolkit_roots
from rdf_persistence_generation.generated.rp_generation import CheckProblem

PROVENANCE_MODULE = "rp_provenance"
PROVENANCE_IMPORT = f"rdf_persistence/model/{PROVENANCE_MODULE}"


def provenance_warnings(view: SchemaView, folder: Path) -> list[CheckProblem]:
    """One warning when the schema kept in ``folder`` has an aggregate root and its imports do not reach ``rp_provenance``."""
    if is_toolkit_schema(folder, roots=toolkit_roots()):
        return []
    roots = aggregate_roots(view, own_classes(own_schemas(view, folder)))
    if not roots or PROVENANCE_MODULE in {schema.name for schema in view.schema_map.values()}:
        return []
    return [
        CheckProblem(
            element=roots[0].name,
            message=f"the schema has aggregate roots but does not import {PROVENANCE_IMPORT}: "
            "every write records an activity, which the relay cannot decode without it, so no "
            f"event is published; add `{PROVENANCE_IMPORT}` to the imports",
        )
    ]
