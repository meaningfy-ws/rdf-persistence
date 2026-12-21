"""The project IRI check (generation-across-targets D-3, D-6; #649): one IRI, one meaning across a project.

Every target generates its own classes and shapes, and the project's targets share one graph. An IRI that
names two classes or enums, a class and a slot or value, a slot and a value, or slots of two ranges is
ambiguous there, so the check refuses it, whether the elements sit in one module, one target or several.
"""

from collections import defaultdict
from collections.abc import Iterator, Sequence
from pathlib import Path
from typing import NamedTuple

from linkml_runtime.linkml_model.meta import SchemaDefinition, SlotDefinition
from linkml_runtime.utils.schemaview import SchemaView

from rdf_persistence.core.domain.generated.rp_core import ModuleKind, RpAnnotation
from rdf_persistence.schema.services.schema import slot_iri
from rdf_persistence.schema.services.schema_annotations import annotation
from rdf_persistence_generation.checks.extension import declared_extensions
from rdf_persistence_generation.generated.rp_generation import CheckProblem, HardRule
from rdf_persistence_generation.problems import rule_problem


class Entry(NamedTuple):
    """One meaning of an IRI; ``kind`` is ``class``, ``enum``, ``slot`` or ``value``."""

    kind: str
    file: str
    name: str
    slot_range: str


LINKML_NAMESPACE = "https://w3id.org/linkml/"
HINT = "give each its own IRI, or import one module from the other"
CLASS = "class"
TERMS = (CLASS, "enum")
SLOT = "slot"
VALUE = "value"


def _file_of(schema: SchemaDefinition) -> str:
    source = schema.source_file
    return str(Path(str(source)).resolve()) if source else str(schema.id)


def _default_iri(view: SchemaView, schema: SchemaDefinition, uri: object, name: object) -> str:
    return str(view.expand_curie(str(uri or f"{schema.default_prefix}:{name}")))


def _slots(schema: SchemaDefinition) -> Iterator[tuple[str, SlotDefinition]]:
    for slot in schema.slots.values():
        yield str(slot.name), slot
    for cls in schema.classes.values():
        for attribute in cls.attributes.values():
            yield f"{cls.name}.{attribute.name}", attribute


def _schema_entries(view: SchemaView, schema: SchemaDefinition) -> Iterator[tuple[str, Entry]]:
    file = _file_of(schema)
    for cls in schema.classes.values():
        yield (
            _default_iri(view, schema, cls.class_uri, cls.name),
            Entry("class", file, str(cls.name), ""),
        )
    for enum in schema.enums.values():
        yield (
            _default_iri(view, schema, enum.enum_uri, enum.name),
            Entry("enum", file, str(enum.name), ""),
        )
        for key, value in enum.permissible_values.items():
            if value.meaning:
                iri = str(view.expand_curie(str(value.meaning)))
                yield iri, Entry("value", file, f"{enum.name}.{key}", "")
    for name, slot in _slots(schema):
        if not slot.identifier:
            range_ = str(slot.range or schema.default_range or "string")
            yield slot_iri(view, schema, slot), Entry(SLOT, file, name, range_)


def _own_schemas(views: Sequence[SchemaView]) -> Iterator[tuple[SchemaView, SchemaDefinition]]:
    for view in views:
        view.imports_closure()
        for schema in view.schema_map.values():
            if annotation(schema, RpAnnotation.MODULE_KIND) != ModuleKind.TECHNICAL.value:
                yield view, schema


def iri_index(views: Sequence[SchemaView]) -> dict[str, set[Entry]]:
    """For each IRI the project's modules give a meaning, the entries (a set: a shared module counts once)."""
    index: dict[str, set[Entry]] = defaultdict(set)
    for view, schema in _own_schemas(views):
        for iri, entry in _schema_entries(view, schema):
            if not iri.startswith(LINKML_NAMESPACE):
                index[iri].add(entry)
    return index


def _is_clash(
    entries: set[Entry], *, allowed_pairs: frozenset[frozenset[str]] = frozenset()
) -> bool:
    """Two classes or enums; one of them with a slot or value; a slot with a value; or slots of two ranges.

    With ``n`` the classes and enums and ``k`` how many of "a slot", "a value" are present, that is
    ``n + k >= 2``. Exactly the two classes of an allowed pair (a toolkit class and its declared
    extension, D-7) count as one.
    """
    terms = sum(1 for entry in entries if entry.kind in TERMS)
    if frozenset(entry.name for entry in entries if entry.kind == CLASS) in allowed_pairs:
        terms -= 1
    kinds = {entry.kind for entry in entries}
    ranges = {entry.slot_range for entry in entries if entry.kind == SLOT}
    return terms + len(kinds & {SLOT, VALUE}) > 1 or len(ranges) > 1


def project_iri_problems(views: Sequence[SchemaView], base: Path) -> list[CheckProblem]:
    """One problem per IRI that names more than one thing; ``base`` is the folder file names are shown from."""
    ids = {_file_of(schema): str(schema.id) for _, schema in _own_schemas(views)}
    root = base.resolve()
    pairs = frozenset(
        frozenset(pair) for view in views for pair in declared_extensions(view).items()
    )

    def where(file: str) -> str:
        path = Path(file)
        return (
            str(path.relative_to(root))
            if path.is_absolute() and path.is_relative_to(root)
            else ids.get(file, file)
        )

    return [
        rule_problem(
            HardRule.PROJECT_IRI,
            iri,
            "names "
            + "; ".join(
                f"the {kind} {name} of {where(file)}" for kind, file, name, _ in sorted(entries)
            )
            + ": "
            + HINT,
        )
        for iri, entries in sorted(iri_index(views).items())
        if _is_clash(entries, allowed_pairs=pairs)
    ]
