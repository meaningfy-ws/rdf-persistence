"""How the served library reads a schema, beyond what the generator also reads (generator-boundary D-2).

The names only library modules import: the rules the mapper, the listings, the lookups, the
summaries, the tenancy and the OpenAPI document apply to a schema (the term a value is stored as,
the internal predicates, the refusing classes, the lookup and summary slots, the tenant root and
access classes, the IRI types, the aggregate keys). The generator never reads this module, so it is
never an input of a generation manifest; ``schema_structure`` holds what both read and does not
import this module at its top (a module ``__getattr__`` there returns ``iri_types`` and
``aggregate_keys`` lazily, for one minor release).
"""

from collections.abc import Iterable
from typing import Any

from linkml_runtime.linkml_model.meta import ClassDefinition, SlotDefinition
from linkml_runtime.utils.schemaview import SchemaView
from rdflib import XSD, Graph, Literal, URIRef
from rdflib.term import Node

from rdf_persistence.core.domain.exceptions import InvalidBody
from rdf_persistence.core.domain.generated.rp_core import (
    AggregateKey,
    DatabaseKind,
    DependenceLink,
    RpAnnotation,
)
from rdf_persistence.schema.services.schema_annotations import (
    annotation_text,
    flag,
    is_internal,
    is_tenant_root,
    json_name,
    refuses_deletion,
)
from rdf_persistence.schema.services.schema_families import family
from rdf_persistence.schema.services.schema_roots import (
    aggregate_roots,
    database_roots,
    iri_type_of,
    is_scoped,
    keyed_roots,
    owned_classes,
    unique_keys_of,
)
from rdf_persistence.schema.services.schema_slots import (
    datatype_of,
    holds_iri,
    holds_lang_string,
    holds_owned_part,
    label_slots,
)

TENANT_ACCESS = "TenantAccess"
DESCRIPTION = "description"


def refusing_classes(view: SchemaView) -> frozenset[URIRef]:
    """The IRIs of the classes that refuse deletion while another aggregate points at them (PD-2)."""
    return frozenset(
        URIRef(view.get_uri(name, expand=True))
        for name in view.all_classes()
        if refuses_deletion(view, name)
    )


def holds_iri_value(view: SchemaView, slot: SlotDefinition) -> bool:
    """True when an equality filter on the slot names an IRI: it holds one and its range is no enum.

    The listing expands such a value and the OpenAPI document says so: one rule, so they agree (DEC-2).
    """
    range_ = slot.range or str(view.schema.default_range)
    return range_ not in view.all_enums() and holds_iri(view, slot)


def rdf_term(view: SchemaView, slot: SlotDefinition, value: Any) -> URIRef | Literal:
    """``value``, of a slot that holds no owned part, as the RDF term the store keeps it as.

    An enum value is its permissible value's meaning IRI, or a literal of its text when it has none;
    a reference to another aggregate and a ``uri`` are IRIs; any other value is a literal of the
    datatype of the slot's type, a plain literal for a string. A ``lang_string`` is its tagged
    literal, unchanged. The mapper writes values and the listings match them through this one rule.

    Raises:
        ValueError: ``value`` is not a permissible value of the slot's enum, or it is not a
            language-tagged literal for a ``lang_string`` slot.
    """
    range_ = slot.range or str(view.schema.default_range)
    if range_ in view.all_enums():
        text = str(value)
        permissible = view.get_enum(range_).permissible_values.get(text)
        if permissible is None:
            raise ValueError(f"{text!r} is not a value of {range_}")
        meaning = permissible.meaning
        return URIRef(view.expand_curie(str(meaning))) if meaning else Literal(text)
    if holds_iri(view, slot):
        return URIRef(str(value))
    if holds_lang_string(view, slot):
        if not (isinstance(value, Literal) and value.language):
            raise ValueError(f"{slot.name} takes a language-tagged literal, such as 'Dune'@en")
        return value
    datatype = datatype_of(view, range_)
    return Literal(str(value)) if datatype == XSD.string else Literal(value, datatype=datatype)


def internal_predicates(
    view: SchemaView,
) -> dict[Node, str]:  # Node: rdflib types a graph's predicates so
    """The predicate of every ``internal`` slot of the schema, with the JSON name of the slot."""
    return {
        URIRef(view.get_uri(slot, expand=True)): json_name(slot)
        for name in view.all_classes()
        for slot in view.class_induced_slots(name)
        if is_internal(slot)
    }


def toolkit_filled_predicates(view: SchemaView) -> dict[Node, str]:
    """The predicate of every ``toolkit_filled`` slot of the schema, with the JSON name of the slot."""
    return {
        URIRef(view.get_uri(slot, expand=True)): json_name(slot)
        for name in view.all_classes()
        for slot in view.class_induced_slots(name)
        if flag(slot, RpAnnotation.TOOLKIT_FILLED)
    }


def stored_predicates(view: SchemaView, names: Iterable[str]) -> set[str]:
    """The predicate of every slot a graph of the classes ``names`` may state: their families' and their owned parts'."""
    found: set[str] = set()
    seen: set[str] = set()
    pending = list(names)
    while pending:
        name = pending.pop()
        if name in seen:
            continue
        seen.add(name)
        for kind in family(view, name):
            for slot in view.class_induced_slots(kind.name):
                found.add(view.get_uri(slot, expand=True))
                if holds_owned_part(view, slot):
                    pending.append(str(slot.range))
    return found


def refuse_internal(graph: Graph, internal: dict[Node, str]) -> None:
    """Raise ``InvalidBody`` when ``graph`` gives an ``internal`` slot a value: only the service sets those."""
    for predicate in set(graph.predicates()):
        if predicate in internal:
            raise InvalidBody(f"{internal[predicate]} is set by the service")


def refuse_toolkit_filled(graph: Graph, filled: dict[Node, str]) -> None:
    """Raise ``InvalidBody`` when ``graph`` gives a ``toolkit_filled`` slot a value: a caller never writes those.

    The toolkit fills them in the record of a commit; a root that is an activity is written by its
    caller, and the toolkit fills nothing there, so a value is refused as a command's is.
    """
    for predicate in set(graph.predicates()):
        if predicate in filled:
            raise InvalidBody(
                f"{filled[predicate]} is filled by the toolkit: a body does not set it"
            )


def root_class_iris(view: SchemaView, database: DatabaseKind) -> frozenset[URIRef]:
    """The class IRIs of the concrete aggregate roots that live in ``database``, path or not."""
    return frozenset(
        URIRef(view.get_uri(root, expand=True)) for root in database_roots(view, database)
    )


def _only(found: list[ClassDefinition], what: str) -> ClassDefinition:
    if len(found) != 1:
        raise LookupError(f"the schema must define exactly one {what}, found {len(found)}")
    return found[0]


def tenant_root_class(view: SchemaView) -> ClassDefinition:
    """The class of the tenant's root object, the one annotated ``graph: meta``.

    Raises:
        LookupError: The schema has none or several.
    """
    return _only([c for c in view.all_classes().values() if is_tenant_root(c)], "tenant root class")


def tenant_access_class(view: SchemaView) -> ClassDefinition:
    """The application's access record class: the one concrete descendant of ``TenantAccess``.

    Raises:
        LookupError: The schema has none or several.
    """
    found = [
        c
        for c in view.all_classes().values()
        if not c.abstract and not c.mixin and TENANT_ACCESS in view.class_ancestors(c.name)
    ]
    return _only([c for c in found if c.name != TENANT_ACCESS] or found, "tenant access class")


def iri_types(view: SchemaView) -> tuple[frozenset[str], frozenset[str]]:
    """The ``{type}`` values of the concrete aggregate roots and of the concrete owned classes (PD-3b)."""
    classes = list(view.all_classes().values())
    roots = aggregate_roots(view, classes)
    owned = owned_classes(view, classes)
    parts = [c for c in classes if c.name in owned and not c.mixin and not c.abstract]
    return frozenset(map(iri_type_of, roots)), frozenset(map(iri_type_of, parts))


def root_paths(view: SchemaView) -> list[tuple[str, str]]:
    """``(type, rp_path)`` of each concrete aggregate root with a path in the tenant and application databases, sorted.

    These are the roots whose IRIs the policy mints (``Iris.require_roots_apart`` checks them); a root of
    the system database is minted by the access template, and one with no path has no segment to place.
    """
    roots = [
        root
        for kind in (DatabaseKind.TENANT, DatabaseKind.APPLICATION)
        for root in database_roots(view, kind)
    ]
    return sorted(
        (iri_type_of(root), path)
        for root in roots
        if (path := annotation_text(root, RpAnnotation.RP_PATH))
    )


def aggregate_keys(view: SchemaView) -> list[AggregateKey]:
    """The keys across aggregates of the schema: one per keyed root (outside the system database) and scoped key it has.

    A root has the scoped keys it declares and inherits; the nearest declaration of a key name wins.
    The entries are in the order of the root's class IRI, then the key name.
    """
    keys = [
        AggregateKey(
            key_name=str(key.unique_key_name),
            root_class=view.get_uri(root, expand=True),
            key_predicates=[
                view.get_uri(view.induced_slot(str(slot), root.name), expand=True)
                for slot in key.unique_key_slots
            ],
            key_counts_absent=key.consider_nulls_inequal is False,
        )
        for root in keyed_roots(view, list(view.all_classes().values()))
        for key in unique_keys_of(view, root.name).values()
        if is_scoped(key)
    ]
    return sorted(keys, key=lambda key: (key.root_class, key.key_name))


def whole_class_iris(links: Iterable[DependenceLink]) -> frozenset[str]:
    """The IRIs of the classes whose delete cascades: the union of the links' ``whole_classes`` (PD-5) and ``swept_classes`` (D-8)."""
    return frozenset(
        iri for link in links for iri in (*link.whole_classes, *(link.swept_classes or ()))
    )


def _marked_slots(
    view: SchemaView, cls: ClassDefinition, tag: RpAnnotation
) -> list[SlotDefinition]:
    """The slots of ``cls`` annotated ``tag: true``, on the slot or in a ``slot_usage``, an ancestor's included."""
    return [slot for slot in view.class_induced_slots(cls.name) if flag(slot, tag)]


def summary_slots(view: SchemaView, cls: ClassDefinition) -> list[SlotDefinition]:
    """The slots a summary of ``cls`` carries: its identifier, then the slots it marks ``rp_summary``, else its label slots (D-5)."""
    identifiers = [slot for slot in view.class_induced_slots(cls.name) if slot.identifier]
    marked = _marked_slots(view, cls, RpAnnotation.RP_SUMMARY)
    return [*identifiers, *(marked or label_slots(view, cls))]


def lookup_slots(view: SchemaView, cls: ClassDefinition) -> list[SlotDefinition]:
    """The slots a lookup of ``cls`` matches besides its IRI: the label slots, then the slots it marks ``rp_lookup`` (D-5).

    A mark adds to the label slots and never replaces them; the identifier is matched exactly, apart.
    """
    found = [*label_slots(view, cls), *_marked_slots(view, cls, RpAnnotation.RP_LOOKUP)]
    return list({str(slot.name): slot for slot in found}.values())


def search_slots(view: SchemaView, cls: ClassDefinition) -> list[SlotDefinition]:
    """The slots a search of ``cls`` reads: its lookup slots, then the slots it marks ``rp_search`` (DEC-4)."""
    found = [*lookup_slots(view, cls), *_marked_slots(view, cls, RpAnnotation.RP_SEARCH)]
    return list({str(slot.name): slot for slot in found}.values())
