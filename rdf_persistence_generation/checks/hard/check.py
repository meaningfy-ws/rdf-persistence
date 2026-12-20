from collections.abc import Iterator
from pathlib import Path

import yaml
from linkml_runtime.linkml_model.meta import (
    ClassDefinition,
    SchemaDefinition,
)
from linkml_runtime.utils.schemaview import SchemaView

from rdf_persistence.core.domain.generated.rp_core import (
    RpAnnotation,
)
from rdf_persistence.persistence.services.list_parameters import CURSOR, FIELDS, Q_IN, Q
from rdf_persistence.schema.services.schema_annotations import annotation_text
from rdf_persistence.schema.services.schema_families import family_listable_slots
from rdf_persistence.schema.services.schema_roots import aggregate_roots, root_classes
from rdf_persistence.schema.services.schema_slots import (
    is_toolkit_schema,
    own_classes,
    own_schemas,
)
from rdf_persistence_generation.checks.boundary.kinds import technical_classes
from rdf_persistence_generation.checks.default_instance import default_instance_problems
from rdf_persistence_generation.checks.hard.annotations import annotation_problems
from rdf_persistence_generation.checks.hard.classes import class_problems
from rdf_persistence_generation.checks.hard.elements import (
    schema_problems,
    slot_iri_problems,
    slot_name_problems,
)
from rdf_persistence_generation.config import toolkit_roots
from rdf_persistence_generation.generated.rp_generation import (
    CheckProblem,
    HardRule,
)
from rdf_persistence_generation.problems import rule_problem

QUOTES = ('"', "'")  # the styles of a quoted YAML scalar


VERSION_KEY = "version"  # the root key of a schema's YAML source that holds its version


def warning_problems(view: SchemaView, folder: Path) -> list[CheckProblem]:
    """What the generator warns about and does not refuse (D-19, D-33 S1-10).

    A listable slot of a served class named like a reserved listing parameter (``fields``,
    ``cursor``, ``q``, ``q_in``): over HTTP the parameter wins, so the slot can no longer be filtered on; ``Session.find``
    and the rules still can.
    """
    classes = _stored_classes(own_schemas(view, folder), folder)
    return [
        CheckProblem(
            element=cls.name,
            message=f"slot {name!r} is named like the reserved listing parameter {name!r}: "
            "a listing over HTTP cannot filter on it; Session.find and rules still can",
        )
        for cls in aggregate_roots(view, classes)
        if annotation_text(cls, RpAnnotation.RP_PATH)
        for name in sorted(family_listable_slots(view, cls))
        if name in (FIELDS, CURSOR, Q, Q_IN)
    ]


def _version_problems(view: SchemaView) -> Iterator[CheckProblem]:
    """The root schema's ``version`` is a quoted string in the YAML source (PD-1): ``1.10`` is read as 1.1."""
    rule = HardRule.QUOTED_VERSION
    if not view.schema.source_file:
        yield rule_problem(
            rule, str(view.schema.name), "has no source file to read the `version:` from"
        )
        return
    source = Path(str(view.schema.source_file))
    name = source.name
    root = yaml.compose(source.read_text(encoding="utf-8"))
    if not isinstance(root, yaml.MappingNode):
        yield rule_problem(rule, name, "must be a YAML mapping with a root `version:`")
        return
    yield from _version_node_problems(rule, name, root)


def _version_node_problems(
    rule: HardRule, name: str, root: yaml.MappingNode
) -> Iterator[CheckProblem]:
    version = next((value for key, value in root.value if key.value == VERSION_KEY), None)
    if version is None:
        yield rule_problem(rule, name, "a target with migrations needs a root `version:`")
    elif version.style not in QUOTES:
        yield rule_problem(
            rule,
            name,
            f'`version: {version.value}` must be a quoted string (`version: "{version.value}"`): '
            "an unquoted number loses its zeros",
        )


def stored_schema_problems(
    view: SchemaView, folder: Path, migrations: Path | None
) -> list[CheckProblem]:
    """The declarations a stored schema needs (PD-1, PD-14).

    A target whose own modules define a root class sets ``migrations`` (the folder, read with
    ``config.migrations_folder``); a target that sets it has a quoted root ``version``.
    """
    if migrations:
        return list(_version_problems(view))
    roots = [cls.name for cls in root_classes(view, folder)]
    if not roots:
        return []
    return [
        rule_problem(
            HardRule.MIGRATIONS_FOLDER,
            ", ".join(roots),
            "a target that stores its own root classes needs a `migrations` folder in its "
            "[tool.rp-generate] entry",
        )
    ]


def _stored_classes(schemas: list[SchemaDefinition], folder: Path) -> list[ClassDefinition]:
    """The classes the root and owned-class rules apply to: none of the toolkit's own (PD-23), none of a technical module (D-49)."""
    if is_toolkit_schema(folder, roots=toolkit_roots()):
        return []
    exempt = {id(cls) for cls in technical_classes(schemas)}
    return [cls for cls in own_classes(schemas) if id(cls) not in exempt]


def hard_problems(view: SchemaView, folder: Path) -> list[CheckProblem]:
    """Every problem of the schemas kept in ``folder``, in a stable order.

    The toolkit's own schemas get the element rules but not the root and owned-class rules (PD-23);
    nor do the classes of a module annotated ``module_kind: technical``, which are never stored (D-49).
    """
    schemas = own_schemas(view, folder)
    classes = _stored_classes(schemas, folder)
    own = {schema.name for schema in schemas}
    return [
        *(p for schema in schemas for p in schema_problems(schema)),
        *(p for schema in schemas for p in annotation_problems(schema)),
        *default_instance_problems(view, schemas),
        *class_problems(view, classes, folder),
        *slot_name_problems(view, own),
        *slot_iri_problems(view, own),
    ]
