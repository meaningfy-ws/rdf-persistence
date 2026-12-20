from pathlib import Path

from linkml_runtime.utils.schemaview import SchemaView

from rdf_persistence.schema.services.schema_structure import (
    is_toolkit_schema,
    own_classes,
    own_schemas,
)
from rdf_persistence_generation.checks.boundary.holding import (
    holding_problems,
    never_stored_root_problems,
)
from rdf_persistence_generation.checks.boundary.kinds import (
    never_stored_homes,
    technical_classes,
)
from rdf_persistence_generation.checks.boundary.references import (
    direction_problems,
    module_problems,
    ownership_problems,
    reference_problems,
)
from rdf_persistence_generation.checks.dependence import dependence_problems
from rdf_persistence_generation.checks.file_classes import file_class_problems
from rdf_persistence_generation.config import toolkit_roots
from rdf_persistence_generation.generated.rp_generation import CheckProblem


def boundary_problems(view: SchemaView, folder: Path) -> list[CheckProblem]:
    """Every problem of the schemas kept in ``folder``, in a stable order.

    The toolkit's own schemas get the import rule but not the class rules (PD-23), and neither do the
    classes of a module annotated ``module_kind: technical``, which are never stored (D-49).
    """
    schemas = own_schemas(view, folder)
    classes = [] if is_toolkit_schema(folder, roots=toolkit_roots()) else own_classes(schemas)
    technical = technical_classes(schemas)
    exempt = {id(cls) for cls in technical}
    stored = [cls for cls in classes if id(cls) not in exempt]
    homes = never_stored_homes(view)
    return [
        *ownership_problems(view, classes, technical),
        *reference_problems(view, stored, homes),
        *direction_problems(view, classes),
        *module_problems(view, schemas),
        *holding_problems(view, schemas, homes),
        *never_stored_root_problems(view, schemas),
        *dependence_problems(view, stored),
        *file_class_problems(view, stored),
    ]
