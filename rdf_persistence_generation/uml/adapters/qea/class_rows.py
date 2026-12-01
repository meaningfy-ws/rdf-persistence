"""The classes, their attributes, the Objects and the tagged values of the subtree."""

import sqlite3
from collections import defaultdict

from rdf_persistence_generation.generated.rp_generation import (
    UmlAttribute,
    UmlClass,
    UmlObject,
    UmlTaggedValue,
)
from rdf_persistence_generation.uml.adapters.qea.rows import (
    MULTIPLE_STEREOTYPES,
    STEREOTYPES_XREF,
    XREF_STEREOTYPE_NAME,
    integer,
    no_rule,
    run_state_rest,
    run_values,
    tag_text,
    text,
)
from rdf_persistence_generation.uml.adapters.qea.subtree import Subtree


def objects(subtree: Subtree) -> list[UmlObject]:
    rows = sorted(subtree.object_instance_rows, key=lambda r: (r["Name"] or "", r["Object_ID"]))
    return [_object_record(subtree, row) for row in rows]


def _object_record(subtree: Subtree, row: sqlite3.Row) -> UmlObject:
    return UmlObject(
        object_id=row["Object_ID"],
        uml_name=row["Name"] or "",
        classifier_id=integer(row["Classifier"]) or None,
        realised_ids=sorted(subtree.realised.get(row["Object_ID"], ())) or None,
        package_path=subtree.paths[row["Package_ID"]],
        run_values=run_values(row["RunState"]),
        run_state_rest=run_state_rest(row["RunState"]),
    )


def _second_stereotypes(subtree: Subtree) -> dict[str, list[str]]:
    found: dict[str, list[str]] = {}
    for row in subtree.select("t_xref"):
        if row["Name"] != STEREOTYPES_XREF:
            continue
        names = XREF_STEREOTYPE_NAME.findall(row["Description"] or "")
        if len(names) >= MULTIPLE_STEREOTYPES:
            found[row["Client"]] = sorted(names)
    return found


def _attributes(subtree: Subtree) -> dict[int, list[UmlAttribute]]:
    rows = [row for row in subtree.select("t_attribute") if row["Object_ID"] in subtree.class_ids]
    rows.sort(key=lambda row: (row["Pos"] or 0, row["Name"] or "", row["ID"]))
    by_owner: dict[int, list[UmlAttribute]] = defaultdict(list)
    for row in rows:
        by_owner[row["Object_ID"]].append(_attribute_record(row))
    return by_owner


def _attribute_record(row: sqlite3.Row) -> UmlAttribute:
    return UmlAttribute(
        attribute_id=row["ID"],
        owner_id=row["Object_ID"],
        name=row["Name"] or "",
        note=text(row["Notes"]),
        declared_type=text(row["Type"]),
        classifier_id=integer(row["Classifier"]) or None,
        lower_bound=text(row["LowerBound"]),
        upper_bound=text(row["UpperBound"]),
        position=row["Pos"],
        uml_stereotype=text(row["Stereotype"]),
    )


def classes(subtree: Subtree) -> list[UmlClass]:
    attributes = _attributes(subtree)
    second = _second_stereotypes(subtree)
    records = []
    for row in sorted(subtree.class_rows, key=lambda r: (r["Name"] or "", r["Object_ID"])):
        names = second.get(row["ea_guid"], [])
        if names:
            subtree.problems.append(
                no_rule(row["Name"] or "", f"two stereotypes ({', '.join(names)})")
            )
        records.append(
            class_record(
                row, attributes.get(row["Object_ID"], []), multiple_stereotypes=bool(names)
            )
        )
    return records


def class_record(
    row: sqlite3.Row,
    attributes: list[UmlAttribute] | None = None,
    multiple_stereotypes: bool = False,
) -> UmlClass:
    """The record of a class row; for an outside class (D-17) no attributes."""
    return UmlClass(
        object_id=row["Object_ID"],
        name=row["Name"] or "",
        object_type=row["Object_Type"],
        uml_alias=text(row["Alias"]),
        note=text(row["Note"]),
        package_id=row["Package_ID"],
        uml_stereotype=text(row["Stereotype"]),
        multiple_stereotypes=multiple_stereotypes,
        is_abstract=str(row["Abstract"]).strip() in ("1", "-1"),
        ea_guid=text(row["ea_guid"]),
        uml_attributes=attributes or [],
    )


def tags(subtree: Subtree) -> list[UmlTaggedValue]:
    """The tagged values of the converted classes and of the converted packages' objects."""
    owners = subtree.class_ids | set(subtree.package_objects.values())
    found = [
        UmlTaggedValue(
            owner_id=row["Object_ID"],
            name=row["Property"] or "",
            tag_value=tag_text(row["Value"], row["Notes"]),
        )
        for row in subtree.select("t_objectproperties")
        if row["Object_ID"] in owners
    ]
    return sorted(found, key=lambda tag: (tag.owner_id, tag.name))
