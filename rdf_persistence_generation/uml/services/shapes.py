"""Shapes (R-13, PD-16): a usage, the shape a slot has on one class, and how the shapes of a name combine."""

from typing import Final

from linkml_runtime.linkml_model import SlotDefinition

from rdf_persistence.core.domain.generated.rp_core import RpAnnotation
from rdf_persistence_generation.generated.rp_generation import UmlElement, UmlName, UmlRule
from rdf_persistence_generation.uml.models.definitions import annotation
from rdf_persistence_generation.uml.models.naming import (
    check_local_name,
    check_slot_name,
    slot_name,
    title_for,
)
from rdf_persistence_generation.uml.services.context import Context
from rdf_persistence_generation.uml.services.multiplicity import (
    MAXIMUM,
    MINIMUM,
    own_maximum,
    own_minimum,
)

URI: Final = "uri"
OWNED: Final = RpAnnotation.OWNED.value
LOADED_GRAPH: Final = RpAnnotation.RP_LOADED_GRAPH.value  # an «own graph» slot (PD-9)
ANNOTATED: Final = (OWNED, LOADED_GRAPH)  # the shape fields a slot states as an annotation
FROM_ATTRIBUTE: Final = 0  # the first of a usage's ``order`` for a slot an attribute gave
FROM_LINK: Final = 1  # ... for a slot an association or a dependency gave
SHAPE_FIELDS: Final = (
    "range",
    "required",
    "multivalued",
    "description",
    MINIMUM,
    MAXIMUM,
    "minimum_value",
    OWNED,
    LOADED_GRAPH,
)
# What the slot states only when every usage agrees; ``range`` and ``description`` always follow PD-16.
LIMIT_FIELDS: Final = tuple(each for each in SHAPE_FIELDS if each not in ("range", "description"))
# The boolean limits a usage writes as ``false`` when they differ, so it does not inherit a ``true``.
EXPLICIT_FLAGS: Final = frozenset({"required", "multivalued"})


def shape_of(
    name: str,
    range_and_description: tuple[str, str | None],
    bounds: SlotDefinition,
    minimum_value: int | None = None,
    marked: tuple[str, ...] = (),
) -> SlotDefinition:
    """What a slot looks like on one class, as a slot named ``name``: the fields that may differ from one class to the next.

    ``bounds`` gives the multiplicity's limits. A metaslot has no ``owned``, so an owned slot carries the
    ``owned`` annotation that the output states too (``is_owned`` reads it); a slot of an «own graph»
    composition carries ``rp_loaded_graph`` the same way (PD-9). ``marked`` names the annotations
    (``ANNOTATED``) the slot carries.
    """
    range_, description = range_and_description
    return SlotDefinition(
        name=name,
        range=range_,
        description=description,
        required=bounds.required,
        multivalued=bounds.multivalued,
        minimum_cardinality=bounds.minimum_cardinality,
        maximum_cardinality=bounds.maximum_cardinality,
        minimum_value=minimum_value,
        annotations={tag: annotation(tag, "true") for tag in marked},
    )


def is_owned(shape: SlotDefinition) -> bool:
    """Whether a shape is an owned slot: it carries the ``owned`` annotation."""
    return OWNED in shape.annotations


class Usage:
    """One slot on one class: its identity, where in the class it sits and its shape there.

    ``identity`` is the slot's name, explicit ``slot_uri`` and title; ``written`` is the UML name it was
    written as, with the IRI it expands to (the one a toolkit slot is found by).

    It stays hand-written (DEC-4): it holds ``linkml_runtime`` ``SlotDefinition`` objects, which a generated
    model cannot type, and its ``order`` is a tuple sort key, which a generated model does not sort as.
    """

    __slots__ = ("holder", "identity", "order", "shape", "written")

    def __init__(
        self,
        holder: UmlElement,
        identities: tuple[SlotDefinition, UmlName],
        order: tuple[int, int, str],
        shape: SlotDefinition,
    ) -> None:
        self.holder = holder
        self.identity, self.written = identities
        self.order = order
        self.shape = shape

    @property
    def name(self) -> str:
        return str(self.identity.name)

    @property
    def iri(self) -> str:
        return str(self.written.iri)


def _value(shape: SlotDefinition, field_name: str) -> object:
    return (
        field_name in shape.annotations if field_name in ANNOTATED else getattr(shape, field_name)
    )


def _shape_kwargs(shape: SlotDefinition, only: set[str] | frozenset[str]) -> dict[str, object]:
    """The LinkML keywords of the ``only`` fields of a shape; an unset or false field writes nothing."""
    kwargs: dict[str, object] = {}
    notes = {}
    for field_name in SHAPE_FIELDS:
        value = _value(shape, field_name)
        if field_name in only and value is not None and value is not False:
            if field_name in ANNOTATED:
                notes[field_name] = annotation(field_name, str(value).lower())
            kwargs.update(_keyword(field_name, value, shape))
    return {**kwargs, "annotations": notes} if notes else kwargs


def _keyword(name: str, value: object, shape: SlotDefinition) -> dict[str, object]:
    if name == LOADED_GRAPH:
        return {}
    if name == OWNED:
        return {("inlined_as_list" if shape.multivalued else "inlined"): bool(value) or None}
    return {name: value}


def _comparable(shape: SlotDefinition, field_name: str) -> tuple[object, object]:
    """A field's value; an owned one also counts its multiplicity, which picks ``inlined`` or ``inlined_as_list``."""
    value = _value(shape, field_name)
    return (value, bool(shape.multivalued) if field_name == OWNED and value else None)


def differing_fields(shapes: list[SlotDefinition]) -> frozenset[str]:
    """The limits on which the usages of one slot do not all agree."""
    return frozenset(
        field_name
        for field_name in LIMIT_FIELDS
        if len({_comparable(shape, field_name) for shape in shapes}) > 1
    )


def slot_of(
    identity: SlotDefinition, shapes: list[SlotDefinition], differing: frozenset[str]
) -> SlotDefinition:
    """The slot of a name (R-13, PD-16).

    It states the limits every usage agrees on, the first usage's range and the first non-empty
    description, the usages being in PD-16 order.
    """
    description = next((shape.description for shape in shapes if shape.description), None)
    return SlotDefinition(
        name=identity.name,
        slot_uri=identity.slot_uri,
        title=identity.title,
        **_shape_kwargs(shapes[0], frozenset(LIMIT_FIELDS) - differing),
        range=shapes[0].range,
        description=description,
    )


def usage_of(
    name: str, shape: SlotDefinition, differing: frozenset[str], slot: SlotDefinition
) -> SlotDefinition | None:
    """The ``slot_usage`` of a class: what it has of its own, or None.

    That is its value of each differing limit, its range when it is not the slot's and its description
    when it is non-empty and not the slot's; an empty description inherits the slot's. A differing
    ``required`` or ``multivalued`` is written ``false`` too, because an omitted flag inherits the
    parent's ``true`` (D-5). A differing cardinality is the usage's own bound (D-7): an unset one would
    inherit the ancestor's, and an unbounded maximum is not written.
    """
    kwargs = _shape_kwargs(shape, differing)
    for flag in EXPLICIT_FLAGS & differing:
        kwargs[flag] = bool(getattr(shape, flag))
    if MINIMUM in differing:
        kwargs[MINIMUM] = own_minimum(shape)
    if MAXIMUM in differing:
        maximum = own_maximum(shape)
        if maximum is None:
            kwargs.pop(MAXIMUM, None)
        else:
            kwargs[MAXIMUM] = maximum
    if shape.range != slot.range:
        kwargs["range"] = shape.range
    if shape.description and shape.description != slot.description:
        kwargs["description"] = shape.description
    return SlotDefinition(name=name, **kwargs) if kwargs else None


def slot_identity(
    ctx: Context, name: UmlName, element: str
) -> tuple[SlotDefinition, UmlName] | None:
    """The identity of the slot a written name gives (PD-6, D-14); a name that breaks the lint is a problem.

    It is the slot's ``name``, explicit ``slot_uri`` and ``title`` as a slot, and the UML name it was
    written as with the IRI it expands to: LinkML has no metaslot for either, so ``UmlName`` holds them.
    """
    snake = slot_name(name.name)
    problem = check_local_name(name.name, element, UmlRule.ATTRIBUTE_SLOT) or check_slot_name(
        snake, element
    )
    if problem is not None:
        ctx.findings.add(problem)
        return None
    iri = name.iri or ctx.default_namespace() + name.name
    differs = snake != name.name
    explicit = name.curie or (f"{ctx.settings.default_prefix}:{name.name}" if differs else None)
    identity = SlotDefinition(name=snake, slot_uri=explicit, title=title_for(name.name))
    return identity, UmlName(name=name.name, iri=iri)
