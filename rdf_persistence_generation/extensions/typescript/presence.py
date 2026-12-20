from collections.abc import Callable

from linkml_runtime.linkml_model.meta import ClassDefinition, SlotDefinition
from linkml_runtime.utils.schemaview import SchemaView

from rdf_persistence_generation.exceptions import refusing_unsupported_rules
from rdf_persistence_generation.extensions.typescript.types import UNION
from rdf_persistence_generation.generated.rp_generation import TsInterface, TsUnion
from rdf_persistence_generation.schema_reading import (
    ABSENT,
    ANY_OF,
    EXACTLY_ONE_OF,
    presence_alternatives,
)

NameOf = Callable[[SlotDefinition], str]
TypeOf = Callable[[SlotDefinition], str]


def _presence(view: SchemaView, cls: ClassDefinition, name: NameOf, type_of: TypeOf) -> str | None:
    """The type that says which slots a ``cls`` value holds, from its ``exactly_one_of`` and ``any_of`` rules.

    One union of branches per rule, as the OpenAPI ``oneOf`` does; ``exactly_one_of`` also bars,
    in each branch, the slots only the other branches name. ``None`` when the class has no rule.
    """
    factors = []
    for ancestor in view.class_ancestors(cls.name):
        for rule in (EXACTLY_ONE_OF, ANY_OF):
            with refusing_unsupported_rules():
                alternatives = presence_alternatives(view, view.get_class(ancestor), rule)
            every = {slot for alternative in alternatives for slot, _ in alternative}
            branches = [
                _branch(
                    dict(alternative),
                    every if rule == EXACTLY_ONE_OF else set(),
                    lambda slot_name: view.induced_slot(slot_name, cls.name),
                    name,
                    type_of,
                )
                for alternative in alternatives
            ]
            if branches:
                factors.append(f"({UNION.join(branches)})")
    return " & ".join(factors) or None


def _branch(
    states: dict[str, object],
    barred: set[str],
    induced: Callable[[str], SlotDefinition],
    name: NameOf,
    type_of: TypeOf,
) -> str:
    """One branch of a presence union: the slots in ``states`` held or absent, the ``barred`` ones it does not name absent."""
    states = states | {slot: ABSENT for slot in barred - states.keys()}
    members = []
    for slot_name, state in states.items():
        slot = induced(slot_name)
        members.append(
            f"{name(slot)}?: never" if state == ABSENT else f"{name(slot)}: {type_of(slot)}"
        )
    return "{ " + "; ".join(members) + " }"


def with_presence(
    view: SchemaView,
    cls: ClassDefinition,
    interface: TsInterface,
    name: NameOf,
    type_of: TypeOf,
) -> tuple[TsInterface, list[TsUnion]]:
    """``interface``, renamed ``<name>Base`` with a type of its name that adds the class's presence rules (#1058)."""
    presence = _presence(view, cls, name, type_of)
    if presence is None:
        return interface, []
    base = interface.replaced(name=f"{interface.name}Base")
    return base, [TsUnion(name=interface.name, members=[f"{base.name} & {presence}"])]
