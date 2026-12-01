"""The packages of the subtree, and the classes and packages a connector reaches outside it (D-17)."""

import sqlite3
from collections.abc import Iterable

from rdf_persistence_generation.generated.rp_generation import UmlPackage
from rdf_persistence_generation.uml.adapters.qea.rows import CONVERTED_TYPES, of_types, text
from rdf_persistence_generation.uml.adapters.qea.subtree import Subtree


def packages(subtree: Subtree) -> list[UmlPackage]:
    return [_package_record(subtree, row) for row in _by_path(subtree, subtree.package_rows)]


def outside_rows(subtree: Subtree, ends: Iterable[int]) -> list[sqlite3.Row]:
    """The classes and enumerations at the far end of a connector, not converted, once each."""
    rows = [
        subtree.object_rows[end]
        for end in set(ends) - subtree.class_ids
        if end in subtree.object_rows
    ]
    return sorted(of_types(rows, CONVERTED_TYPES), key=lambda row: row["Object_ID"])


def outside_packages(subtree: Subtree, outside: Iterable[sqlite3.Row]) -> list[UmlPackage]:
    """The packages of the outside classes and their ancestors that are not converted."""
    wanted: set[int] = set()
    for row in outside:
        current = row["Package_ID"]
        while current in subtree.all_package_rows and current not in wanted:
            wanted.add(current)
            current = subtree.all_package_rows[current]["Parent_ID"]
    rows = [subtree.all_package_rows[pid] for pid in wanted - subtree.package_ids]
    return [_package_record(subtree, row) for row in _by_path(subtree, rows)]


def _by_path(subtree: Subtree, rows: Iterable[sqlite3.Row]) -> list[sqlite3.Row]:
    return sorted(rows, key=lambda row: (subtree.paths[row["Package_ID"]], row["Package_ID"]))


def _package_record(subtree: Subtree, row: sqlite3.Row) -> UmlPackage:
    return UmlPackage(
        package_id=row["Package_ID"],
        name=row["Name"] or "",
        parent_id=row["Parent_ID"] or None,
        note=text(row["Notes"]),
        object_id=subtree.package_objects.get(row["Package_ID"]),
    )
