from collections.abc import Iterator

from linkml_runtime.linkml_model.meta import (
    ClassDefinition,
    PermissibleValue,
    SchemaDefinition,
    SlotDefinition,
)
from linkml_runtime.utils.schemaview import SchemaView

from rdf_persistence.schema.services.schema import (
    slot_iri,
    slot_name_clashes,
    toolkit_carriers,
)
from rdf_persistence_generation.generated.rp_generation import (
    CheckProblem,
    HardRule,
)
from rdf_persistence_generation.problems import rule_problem

# The metaslot each element rule requires: a rule id is not an attribute name.
ELEMENT_METASLOTS = ((HardRule.TITLE, "title"), (HardRule.DESCRIPTION, "description"))
VALUE_METASLOTS = (*ELEMENT_METASLOTS, (HardRule.MEANING, "meaning"))


def _has_default_prefix(schema: SchemaDefinition) -> bool:
    return bool(schema.default_prefix) and schema.default_prefix in (schema.prefixes or {})


def _element_problems(
    element: object, name: str, explicit_iri: str | None, schema: SchemaDefinition
) -> Iterator[CheckProblem]:
    if not explicit_iri and not _has_default_prefix(schema):
        yield rule_problem(
            HardRule.IRI, name, "no IRI: no explicit URI and no default_prefix in prefixes"
        )
    for rule, metaslot in ELEMENT_METASLOTS:
        if not getattr(element, metaslot, None):
            yield rule_problem(rule, name, f"no {metaslot}")


def _unique_key_problems(cls: ClassDefinition) -> Iterator[CheckProblem]:
    """A key name ends up in the names of generated validators, so it must be an identifier."""
    for key in cls.unique_keys.values():
        name = str(key.unique_key_name)
        if not (name.isidentifier() and name.isascii()):
            yield rule_problem(
                HardRule.UNIQUE_KEY, cls.name, f"unique key {name!r} is not an identifier"
            )


def schema_problems(schema: SchemaDefinition) -> Iterator[CheckProblem]:
    for cls in schema.classes.values():
        yield from _element_problems(cls, cls.name, cls.class_uri, schema)
        for attribute in cls.attributes.values():
            yield from _element_problems(attribute, attribute.name, attribute.slot_uri, schema)
        yield from _unique_key_problems(cls)
    for slot in schema.slots.values():
        yield from _element_problems(slot, slot.name, slot.slot_uri, schema)
    for enum in schema.enums.values():
        yield from _element_problems(enum, enum.name, enum.enum_uri, schema)
        for value in enum.permissible_values.values():
            yield from _value_problems(enum.name, value)


def _value_problems(enum: str, value: PermissibleValue) -> Iterator[CheckProblem]:
    name = value.text
    for rule, metaslot in VALUE_METASLOTS:
        if not getattr(value, metaslot, None):
            yield rule_problem(rule, name, f"permissible value of {enum} has no {metaslot}")


def _slots_by_iri(view: SchemaView) -> dict[str, set[tuple[str, str]]]:
    """An index: IRI -> (slot name, module name), module by module, the identifiers left out (DEC-2)."""
    view.imports_closure()
    by_iri: dict[str, set[tuple[str, str]]] = {}
    for schema in view.schema_map.values():
        for slot in _declared_slots(schema):
            iri = slot_iri(view, schema, slot)
            by_iri.setdefault(iri, set()).add((str(slot.name), schema.name))
    return by_iri


def _declared_slots(schema: SchemaDefinition) -> Iterator[SlotDefinition]:
    """The slots and the class attributes ``schema`` declares, but not those marked ``identifier``."""
    attributes = (attr for cls in schema.classes.values() for attr in cls.attributes.values())
    return (slot for slot in (*schema.slots.values(), *attributes) if not slot.identifier)


def slot_iri_problems(view: SchemaView, own: set[str]) -> Iterator[CheckProblem]:
    """Two slots of different names on one IRI, when one of them is declared in ``own`` (#206)."""
    for iri, declarations in sorted(_slots_by_iri(view).items()):
        mine = sorted(name for name, module in declarations if module in own)
        if mine and len({name for name, _ in declarations}) > 1:
            listed = ", ".join(f"{name} of {module}" for name, module in sorted(declarations))
            message = f"the slots {listed} resolve to {iri}: reuse one slot, or give the other its own slot_uri"
            yield rule_problem(HardRule.SLOT_IRI, mine[0], message)


def slot_name_problems(view: SchemaView, own: set[str]) -> Iterator[CheckProblem]:
    """An application slot named like a toolkit slot a toolkit class carries, with another IRI (#278)."""
    for schema, slot, key, theirs in slot_name_clashes(view):
        carriers = toolkit_carriers(view, str(theirs.name))
        if schema.name not in own or not carriers:
            continue  # an uncarried toolkit slot gave way to the application's (load_schema)
        toolkit = view.schema_map[key]
        yield rule_problem(
            HardRule.TOOLKIT_SLOT_NAME,
            str(slot.name),
            f"the slot {slot.name} of {schema.name} (<{slot_iri(view, schema, slot)}>) takes the "
            f"name of the toolkit slot {theirs.name} of {toolkit.name} "
            f"(<{slot_iri(view, toolkit, theirs)}>), which {', '.join(carriers)} carries: "
            "rename the application slot",
        )
