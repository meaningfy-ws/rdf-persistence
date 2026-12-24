"""The parts of a summary item that need no framing (catalogue-port D-6, D-7, D-16).

``Documents`` frames a page once and calls these for the rest: the summary frame derived from a
class's generated frame, the slots a summary shows, and the keys of an item. A value is never mapped
here: it is the one the body's own context compacts to.
"""

from collections.abc import Iterable
from typing import Any

from linkml_runtime.linkml_model.meta import ClassDefinition, SlotDefinition
from linkml_runtime.utils.schemaview import SchemaView
from rdflib import Graph, URIRef

from rdf_persistence.core.domain.exceptions import BadQuery
from rdf_persistence.persistence.services.list_request import DESCENDING, STAMPS
from rdf_persistence.schema.services.schema_annotations import json_name
from rdf_persistence.schema.services.schema_families import family_listable_slots
from rdf_persistence.schema.services.schema_slots import label_slots
from rdf_persistence.schema.services.served_structure import summary_slots

# The keys an item holds before its slots; no slot is shown under one of them (D-7).
IRI, TYPE, RP_PATH, ID, LABEL = "iri", "type", "rp_path", "id", "label"
IDENTITY = (IRI, TYPE, RP_PATH, ID, LABEL)
_FRAME_TYPE = "@type"
_FRAME_KEYS = {"@embed": "@never", "@omitDefault": True}
# Frame option: a page is a list, whatever its size (the frame's own `@omitGraph` is not read for a lone node).
FRAME_OPTIONS = {"omitGraph": False}


def summary_frame(frame: dict[str, Any]) -> dict[str, Any]:
    """The frame of a summary page, from the generated ``frame`` of the listed class: its types, no node embedded."""
    return {_FRAME_TYPE: frame[_FRAME_TYPE], **_FRAME_KEYS}


def _readable(slot: SlotDefinition, readable: frozenset[str] | None) -> bool:
    """Whether the caller may read ``slot``: ``readable`` is the seam's answer, ``None`` for every slot (D-18)."""
    return readable is None or json_name(slot) in readable


def checked_fields(
    view: SchemaView,
    cls: ClassDefinition,
    fields: list[str],
    readable: frozenset[str] | None,
) -> list[str]:
    """``fields`` when each names a slot a listing of ``cls`` takes, that the caller may read and that no item key is (D-8).

    An unreadable slot is refused as an unknown one is, so the answer does not tell it exists.

    Raises:
        BadQuery: A name is not in ``family_listable_slots`` (an unknown name, ``*``, a path, an
            owned part, an internal or bookkeeping slot), is unreadable, or is an item key other than ``label``.
    """
    listable = family_listable_slots(view, cls)
    for name in fields:
        slot = listable.get(name)
        if slot is None and name in STAMPS:  # a graph stamp, when no slot has the name (DEC-3)
            continue
        if slot is None or not _readable(slot, readable) or (name in IDENTITY and name != LABEL):
            raise BadQuery(f"fields: {name!r} is not a slot this listing can show")
    return fields


def stamps_asked(
    view: SchemaView, cls: ClassDefinition, fields: Iterable[str] | None
) -> dict[str, URIRef]:
    """The graph stamps ``fields`` names, by key: ``created`` and ``modified`` when no listable slot of ``cls`` has the name."""
    listable = family_listable_slots(view, cls)
    return {
        name: URIRef(STAMPS[name])
        for name in dict.fromkeys(fields or [])
        if name in STAMPS and name not in listable
    }


def checked_sort(
    view: SchemaView,
    cls: ClassDefinition,
    sort: str | None,
    readable: frozenset[str] | None,
) -> None:
    """Refuse a ``sort`` key that names a slot the caller may not read, as an unknown one is (D-18).

    The key itself is valid (the plan resolved it); the identifier is no slot of the listing and is always allowed.

    Raises:
        BadQuery: ``sort`` names a listable slot that ``readable`` leaves out.
    """
    if sort is None:
        return
    name = sort.removeprefix(DESCENDING)
    slot = family_listable_slots(view, cls).get(name)
    if slot is not None and not _readable(slot, readable):
        raise BadQuery(f"sort: {name!r} is not a slot this listing can sort by")


def label_slot(
    view: SchemaView, cls: ClassDefinition, readable: frozenset[str] | None = None
) -> SlotDefinition | None:
    """The slot an item's ``label`` shows: the first label slot of ``cls`` (a language string first, D-36), if readable."""
    slots = label_slots(view, cls)
    return slots[0] if slots and _readable(slots[0], readable) else None


def shown_slots(
    view: SchemaView,
    cls: ClassDefinition,
    fields: Iterable[str] | None = None,
    readable: frozenset[str] | None = None,
) -> list[SlotDefinition]:
    """The slots an item shows beside its identity and label, in order.

    ``fields`` names them (task 3.4 validates the names; one that is not a listable slot of the
    family is left out); ``None`` is the class's default: its marked slots, none when it marks none
    (the label is then all it shows). The identifier shows as ``iri``, a label slot as ``label``.
    """
    unique = {json_name(slot): slot for slot in _chosen(view, cls, fields)}
    return [
        slot
        for key, slot in unique.items()
        if not slot.identifier and key not in IDENTITY and _readable(slot, readable)
    ]


def _chosen(
    view: SchemaView, cls: ClassDefinition, fields: Iterable[str] | None
) -> list[SlotDefinition]:
    """The slots asked for by name, or the class's default: its summary slots that are no label slot."""
    if fields is not None:
        listable = family_listable_slots(view, cls)
        return [listable[name] for name in fields if name in listable]
    labels = {slot.name for slot in label_slots(view, cls)}
    return [slot for slot in summary_slots(view, cls) if slot.name not in labels]


def predicates(
    view: SchemaView,
    cls: ClassDefinition,
    fields: Iterable[str] | None = None,
    readable: frozenset[str] | None = None,
) -> list[str]:
    """The predicates a summary page of ``cls`` reads: those of the label slot and of ``shown_slots``."""
    label = label_slot(view, cls, readable)
    slots = [*([label] if label else []), *shown_slots(view, cls, fields, readable)]
    return list(dict.fromkeys(view.get_uri(slot, expand=True) for slot in slots))


def item_keys(label: SlotDefinition | None, slots: list[SlotDefinition]) -> dict[str, str]:
    """The key of each value an item shows after its identity, with the key of the framed node it comes from: ``label`` first."""
    return {
        **({LABEL: json_name(label)} if label is not None else {}),
        **{json_name(slot): json_name(slot) for slot in slots},
    }


def item_of(
    root: URIRef,
    node: dict[str, Any] | None,
    class_name: str,
    rp_path: str,
    keys: dict[str, str],
) -> dict[str, Any]:
    """The item of ``root``, from its framed ``node`` (none: the page held no statement of it): keys as D-7 orders them, a key with no value left out."""
    held = node or {}
    item: dict[str, Any] = {
        IRI: str(root),
        TYPE: class_name,
        RP_PATH: rp_path,
        ID: str(root).rstrip("/").rsplit("/", 1)[-1],
    }
    item.update({key: held[source] for key, source in keys.items() if source in held})
    return item


def stamp_values(graph: Graph, root: URIRef, asked: dict[str, URIRef]) -> dict[str, str]:
    """The ``xsd:dateTime`` lexical form of each asked stamp that the item's ``graph`` holds on ``root``; an absent one has no key."""
    held = {key: graph.value(root, predicate) for key, predicate in asked.items()}
    return {key: str(value) for key, value in held.items() if value is not None}
