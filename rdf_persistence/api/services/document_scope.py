"""What the parts of ``Documents`` share: the constants of a body and the scope read once at start-up.

The scope holds the schema view, the generated context and shapes, the IRI policy and the tables
derived from the schema; ``Documents`` builds it and every part reads it (split-the-api-kit D-1).
"""

import json
import re
from dataclasses import dataclass
from pathlib import Path
from typing import NamedTuple

from linkml_runtime.linkml_model.meta import ClassDefinition, SlotDefinition
from linkml_runtime.utils.schemaview import SchemaView
from rdflib import Graph, URIRef
from rdflib.term import Node

from rdf_persistence.api.services.stored_parts import StoredParts
from rdf_persistence.core.domain.generated.rp_core import DatabaseKind
from rdf_persistence.core.services.artifacts import CONTEXT_FILE, CONTEXT_KEY, SHAPES_FILE, TYPE_KEY
from rdf_persistence.iris.services.iris import DEFAULT_IRIS, Iris
from rdf_persistence.persistence.services import jsonld
from rdf_persistence.persistence.services.generated.rows.rp_persistence_rows import TermMap
from rdf_persistence.persistence.services.generated.settings.rp_persistence_settings import (
    LimitSettings,
)
from rdf_persistence.schema.services.schema_structure import (
    AGGREGATE_ROOT,
    database_of,
    family,
    holds_iri,
    holds_lang_string,
    holds_owned_part,
    is_internal,
    is_tenant_root,
    json_name,
)
from rdf_persistence.schema.services.served_structure import internal_predicates
from rdf_persistence.schema.services.shacl import load_warm_shapes

NATIVE = {"useNativeTypes": True}
NOT_INLINE = "a JSON-LD context must be inline: remote contexts are not followed"
ONE_GRAPH = "a body describes one graph"
TYPE_KEYS = ("type", TYPE_KEY)
PLAIN_ID = "id"  # the key of a node's IRI in a framed, context-compacted body
VALUE_KEY = "@value"
GRAPH_KEY = "@graph"
LANGUAGE_KEY = "@language"
# What XML 1.0 forbids in text: rdflib's RDF/XML writer passes it through, and no XML parser reads it.
XML_FORBIDDEN = re.compile("[\x00-\x08\x0b\x0c\x0e-\x1f]")


def class_iri(view: SchemaView, cls: ClassDefinition) -> URIRef:
    """The expanded IRI of ``cls``."""
    return URIRef(view.get_uri(cls, expand=True))


def slot_iri(view: SchemaView, slot: SlotDefinition) -> URIRef:
    """The expanded IRI of ``slot``: the predicate its values are stored under."""
    return URIRef(view.get_uri(slot, expand=True))


def part_predicates(
    view: SchemaView,
    slots: dict[str, dict[str, SlotDefinition]],
    family_iris: dict[str, set[URIRef]],
) -> dict[Node, set[URIRef]]:
    """The predicates of the owned-part slots, by the classes they take."""
    parts: dict[Node, set[URIRef]] = {}  # keyed by Node: rdflib types the predicates of a graph so
    for class_slots in slots.values():
        for slot in class_slots.values():
            if not is_internal(slot) and holds_owned_part(view, slot):
                predicate = slot_iri(view, slot)
                parts.setdefault(predicate, set()).update(family_iris[str(slot.range)])
    return parts


def _holds_tenant_reference(view: SchemaView, slot: SlotDefinition) -> bool:
    """True when the slot's values are IRIs of aggregates (abstract ranges included) or of the tenant root, in the tenant databases.

    A slot ranging over an application class is not one: tenant data may refer to it (application-data §6).
    """
    if slot.range not in view.all_classes() or not holds_iri(view, slot):
        return False
    target = view.get_class(str(slot.range))
    is_root = AGGREGATE_ROOT in view.class_ancestors(target.name) or is_tenant_root(target)
    return is_root and database_of(view, target) == DatabaseKind.TENANT


@dataclass(frozen=True)
class ReferenceSlot:
    """A slot that refers to a tenant aggregate: its JSON name and what its values may be (#884, #932).

    ``accepted`` holds the IRIs of the range class and of the classes derived from it (``family``);
    ``tenant_root`` says the range is the tenant root, whose one value is the tenant's own IRI.
    """

    key: str
    range_name: str
    accepted: frozenset[str]
    tenant_root: bool


class Reference(NamedTuple):
    """One value of a reference slot in a body: the slot's JSON name, the IRI named, and the slot."""

    key: str
    value: str
    slot: ReferenceSlot


def _reference_slot(view: SchemaView, key: str, slot: SlotDefinition) -> ReferenceSlot:
    target = view.get_class(str(slot.range))
    return ReferenceSlot(
        key=key,
        range_name=str(slot.range),
        accepted=frozenset(str(class_iri(view, kind)) for kind in family(view, str(slot.range))),
        tenant_root=is_tenant_root(target),
    )


def reference_predicates(
    view: SchemaView, slots: dict[str, dict[str, SlotDefinition]]
) -> dict[Node, dict[Node, ReferenceSlot]]:
    """By class IRI, the predicates of its slots that refer to a tenant aggregate, with their range (#884, #932).

    A reference to an application aggregate is not here: tenant data may refer to one (application-data §6).
    """
    return {
        class_iri(view, cls): {
            URIRef(view.get_uri(slot, expand=True)): _reference_slot(view, key, slot)
            for key, slot in slots[str(name)].items()
            if not is_internal(slot) and _holds_tenant_reference(view, slot)
        }
        for name, cls in view.all_classes().items()
    }


def _slots_of(view: SchemaView) -> dict[str, dict[str, SlotDefinition]]:
    return {
        name: {json_name(slot): slot for slot in view.class_induced_slots(name)}
        for name in view.all_classes()
    }


def _lang_slots_of(
    view: SchemaView, slots: dict[str, dict[str, SlotDefinition]]
) -> dict[str, set[str]]:
    return {
        name: {key for key, slot in named.items() if holds_lang_string(view, slot)}
        for name, named in slots.items()
    }


def _families_of(view: SchemaView) -> dict[str, set[URIRef]]:
    return {
        name: {class_iri(view, kind) for kind in family(view, name)} for name in view.all_classes()
    }


@dataclass(frozen=True)
class DocumentScope:
    """The schema's context, shapes and derived tables, read once; the frame caches fill as they are asked."""

    view: SchemaView
    iris: Iris
    max_nodes: int
    folder: Path
    frames: dict[str, dict]
    summary_frames: dict[str, dict]
    context: dict
    shapes: Graph
    class_of: dict[URIRef, ClassDefinition]
    slots: dict[str, dict[str, SlotDefinition]]
    lang_slots: dict[str, set[str]]
    family: dict[str, set[URIRef]]
    internal: dict[Node, str]
    parts: dict[Node, set[URIRef]]
    references: dict[Node, dict[Node, ReferenceSlot]]
    slot_iris: dict[str, frozenset[Node]]  # by class name, its induced slots' predicates (#785)
    slot_keys: dict[Node, str]  # by predicate, the JSON name of a slot stored under it
    terms: TermMap
    stored: StoredParts

    @classmethod
    def of(
        cls,
        view: SchemaView,
        folder: Path,
        iris: Iris = DEFAULT_IRIS,
        *,
        limits: LimitSettings | None = None,
    ) -> "DocumentScope":
        """Read the artefacts the generator wrote to ``folder`` for the schema ``view``; new parts get
        their IRIs from ``iris`` (default: the default policy). A body holds at most
        ``limits.max_document_nodes`` objects and list values (a fresh ``LimitSettings`` unless
        given); with the byte bound, that keeps one request from costing a minute."""
        context: dict = json.loads((folder / CONTEXT_FILE).read_text(encoding="utf-8"))[CONTEXT_KEY]
        # warmed, so that validation in worker threads needs no parser lock
        shapes = load_warm_shapes(folder / SHAPES_FILE)
        class_of = {class_iri(view, c): c for c in view.all_classes().values()}
        slots = _slots_of(view)
        family_iris = _families_of(view)
        return cls(
            view=view,
            iris=iris,
            max_nodes=(limits or LimitSettings()).max_document_nodes,
            folder=folder,
            frames={},
            summary_frames={},
            context=context,
            shapes=shapes,
            class_of=class_of,
            slots=slots,
            lang_slots=_lang_slots_of(view, slots),
            family=family_iris,
            internal=internal_predicates(view),
            parts=part_predicates(view, slots, family_iris),
            references=reference_predicates(view, slots),
            slot_iris={
                name: frozenset(slot_iri(view, slot) for slot in named.values())
                for name, named in slots.items()
            },
            slot_keys={
                slot_iri(view, slot): key for named in slots.values() for key, slot in named.items()
            },
            terms=jsonld.term_map(context),
            stored=StoredParts(view),
        )
