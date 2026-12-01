"""The connectors that touch a converted class: links, compositions and realisations."""

import sqlite3

from rdf_persistence_generation.generated.rp_generation import (
    CheckProblem,
    UmlComposition,
    UmlLink,
    UmlLinkKind,
    UmlRule,
)
from rdf_persistence_generation.uml.adapters.qea.rows import (
    AGGREGATION_TYPE,
    CONVERTED_TYPES,
    IGNORED_TYPES,
    LINK_KINDS,
    NO_CLASS,
    OBJECT_TYPE,
    OWN_GRAPH_STEREOTYPE,
    REALISATION_TYPES,
    STATE_FLOW_TYPE,
    mark,
    no_rule,
    text,
)
from rdf_persistence_generation.uml.adapters.qea.subtree import Subtree
from rdf_persistence_generation.uml.models.ea_terms import (
    ASSOCIATION_CLASS,
    COMPOSITE_MARK,
    NOT_MARKED,
    SHARED_MARK,
)


def _odd_marks(marks: tuple[int | str, int | str]) -> list[str]:
    return [str(each) for each in marks if each not in (NOT_MARKED, SHARED_MARK, COMPOSITE_MARK)]


def _diamond_refusals(label: str, marks: tuple[int | str, int | str]) -> list[CheckProblem]:
    """The problems the two ``IsAggregate`` values of an Aggregation give, none for a composition (D-5)."""
    odd = _odd_marks(marks)
    if odd:
        return [no_rule(label, f"aggregate value {value}") for value in odd]
    if SHARED_MARK in marks:
        return [
            CheckProblem(
                rule=UmlRule.BOUNDARY_OWNED.value,
                element=label,
                message="a shared aggregation; draw a composition (strong) or a plain association",
            )
        ]
    if marks.count(COMPOSITE_MARK) != 1:
        return [no_rule(label, "composition with no single diamond end")]
    return []


def connector_ends(subtree: Subtree) -> set[int]:
    """The ends of every connector kept: a class away from the subtree is listed from these."""
    return _link_ends(subtree) | _composition_ends(subtree) | _realised_ends(subtree)


def _link_ends(subtree: Subtree) -> set[int]:
    return {end for link in subtree.links for end in (link.source_id, link.target_id)}


def _composition_ends(subtree: Subtree) -> set[int]:
    return {each for c in subtree.compositions for each in (c.whole_id, c.part_id)}


def _realised_ends(subtree: Subtree) -> set[int]:
    return {target for targets in subtree.realised.values() for target in targets}


def read_connectors(subtree: Subtree) -> None:
    """Read every connector that touches a converted class into ``links``, ``compositions`` or ``realised``."""
    for row in subtree.connector_rows:
        if row["Connector_Type"] in REALISATION_TYPES and _realisation(subtree, row):
            continue
        if not _is_skipped(subtree, row):
            _read_connector(subtree, row)
    subtree.links.sort(key=lambda link: link.connector_id)
    subtree.compositions.sort(key=lambda composition: composition.composition_id)


def _is_skipped(subtree: Subtree, row: sqlite3.Row) -> bool:
    """Whether a connector is no business of the reader: away from the classes, a transition, furniture."""
    start, end = row["Start_Object_ID"], row["End_Object_ID"]
    if start not in subtree.class_ids and end not in subtree.class_ids:
        return True
    if row["Connector_Type"] == STATE_FLOW_TYPE and {start, end} & subtree.state_ids:
        return True  # a transition of the converted states: `StateMachines` reads or refuses it
    # a note, text, boundary or package end: no link, no problem (D-25)
    return bool({subtree.object_types.get(start), subtree.object_types.get(end)} & IGNORED_TYPES)


def _read_connector(subtree: Subtree, row: sqlite3.Row) -> None:
    if row["Connector_Type"] == AGGREGATION_TYPE:
        composition = _composition(subtree, row)
        if composition is not None:
            subtree.compositions.append(composition)
        return
    link = _link(subtree, row)
    if link is not None:
        subtree.links.append(link)


def _only_object(subtree: Subtree, ends: tuple[int, int]) -> int | None:
    """The end that is an Object, when exactly one end is."""
    objects = [end for end in ends if subtree.object_types.get(end) == OBJECT_TYPE]
    return objects[0] if len(objects) == 1 else None


def _realisation(subtree: Subtree, row: sqlite3.Row) -> bool:
    """Read a Realisation between an Object and a class (PD-11), whichever way it is drawn.

    Returns whether the connector is dealt with: the Object's realised class is recorded, or, for an
    Object that is not of the converted packages (excluded, or outside the subtree), it is skipped
    (A-20). A Realisation between anything else is left to the general rules (a class that
    realises stays a problem).
    """
    ends = (row["Start_Object_ID"], row["End_Object_ID"])
    obj = _only_object(subtree, ends)
    if obj is None:
        return False
    target = ends[0] if ends[1] == obj else ends[1]
    if subtree.object_types.get(target) not in CONVERTED_TYPES:
        return False
    if obj in subtree.object_instance_ids:
        subtree.realised[obj].add(target)
    return True


def _composition(subtree: Subtree, row: sqlite3.Row) -> UmlComposition | None:
    """The composition an Aggregation draws: the end column alone says the whole (PD-1, D-5)."""
    start, end = row["Start_Object_ID"], row["End_Object_ID"]
    marks = (mark(row["SourceIsAggregate"]), mark(row["DestIsAggregate"]))
    refusals = _diamond_refusals(f"{subtree.label(start)} -> {subtree.label(end)}", marks)
    if refusals:
        subtree.problems.extend(refusals)
        return None
    whole_is_start = marks[0] == COMPOSITE_MARK
    stereotype = text(row["Stereotype"])
    return UmlComposition(
        composition_id=row["Connector_ID"],
        whole_id=start if whole_is_start else end,
        part_id=end if whole_is_start else start,
        own_graph=(stereotype or "").strip().lower() == OWN_GRAPH_STEREOTYPE,
        uml_stereotype=stereotype,
        role=text(row["DestRole"] if whole_is_start else row["SourceRole"]),
        note=text(row["Notes"]),
    )


def _link(subtree: Subtree, row: sqlite3.Row) -> UmlLink | None:
    start, end = row["Start_Object_ID"], row["End_Object_ID"]
    label = _link_label(subtree, row)
    kind = LINK_KINDS.get(row["Connector_Type"])
    if kind is None:
        subtree.problems.append(no_rule(label, f"{row['Connector_Type']} connector"))
        return None
    association_class = None
    if kind is UmlLinkKind.ASSOCIATION:
        association_class = _association_class(row)
        if association_class is not None:
            subtree.problems.append(no_rule(label, "association class"))
    return UmlLink(
        connector_id=row["Connector_ID"],
        link_kind=kind,
        sub_type=text(row["SubType"]),
        uml_stereotype=text(row["Stereotype"]),
        note=text(row["Notes"]),
        direction=text(row["Direction"]),
        source_id=start,
        target_id=end,
        source_role=text(row["SourceRole"]),
        source_card=text(row["SourceCard"]),
        source_aggregate=row["SourceIsAggregate"],
        target_role=text(row["DestRole"]),
        target_card=text(row["DestCard"]),
        target_aggregate=row["DestIsAggregate"],
        association_class=association_class,
    )


def _association_class(row: sqlite3.Row) -> str | None:
    sub_type = (text(row["SubType"]) or "").strip().lower()
    named = text(row["PDATA1"])
    if named is not None and named.strip() != NO_CLASS:
        return named
    return text(row["SubType"]) if sub_type == ASSOCIATION_CLASS.lower() else None


def _link_label(subtree: Subtree, row: sqlite3.Row) -> str:
    role = text(row["DestRole"]) or text(row["SourceRole"])
    source = subtree.label(row["Start_Object_ID"])
    target = subtree.label(row["End_Object_ID"])
    return f"{source}.{role} -> {target}" if role else f"{source} -> {target}"
