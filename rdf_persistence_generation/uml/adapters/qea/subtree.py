"""The state of one read: the subtree's rows, and the records and problems the readers collect."""

import sqlite3
from collections import defaultdict
from collections.abc import Iterable, Mapping, Sequence

from rdf_persistence_generation.exceptions import QeaUsageError
from rdf_persistence_generation.generated.rp_generation import (
    CheckProblem,
    UmlComposition,
    UmlLink,
)
from rdf_persistence_generation.uml.adapters.qea.database import TABLE_COLUMNS
from rdf_persistence_generation.uml.adapters.qea.rows import (
    CONVERTED_TYPES,
    OBJECT_TYPE,
    PACKAGE_TYPE,
    STATE_TYPES,
    of_types,
    plain_boundaries,
    unexpected,
)
from rdf_persistence_generation.uml.models.packages import (
    PATH_SEPARATOR,
    chain,
    is_converted,
    is_within,
    leaf_of,
)


def _package_paths(rows: Sequence[sqlite3.Row]) -> dict[int, str]:
    names = {row["Package_ID"]: row["Name"] or "" for row in rows}
    parents = {row["Package_ID"]: row["Parent_ID"] for row in rows}
    return {
        package_id: PATH_SEPARATOR.join(chain(package_id, parents, names)) for package_id in names
    }


def _matching(paths: Mapping[int, str], wanted: str) -> list[int]:
    """The packages named ``wanted`` by their whole path, else those whose path ends with it."""
    exact = [pid for pid, path in paths.items() if path == wanted]
    return exact or [pid for pid, path in paths.items() if path.endswith(f"/{wanted}")]


def _resolve_package(paths: Mapping[int, str], wanted: str) -> int:
    matches = _matching(paths, wanted)
    if not matches:
        raise QeaUsageError(f"no package {wanted}")
    if len(matches) > 1:
        listed = ", ".join(sorted(paths[pid] for pid in matches))
        raise QeaUsageError(f"package {wanted} is ambiguous: {listed}; name it by path")
    return matches[0]


def _package_objects(
    packages: Iterable[sqlite3.Row], objects: Iterable[sqlite3.Row]
) -> dict[int, int]:
    """The object that draws each package, found by the ea_guid EA gives both: package id -> object id."""
    by_guid = {
        row["ea_guid"]: row["Object_ID"]
        for row in of_types(objects, (PACKAGE_TYPE,))
        if row["ea_guid"]
    }
    return {
        row["Package_ID"]: by_guid[row["ea_guid"]] for row in packages if row["ea_guid"] in by_guid
    }


class Subtree:
    """One read of an open file: the subtree's rows, copied into records, problems collected."""

    def __init__(self, connection: sqlite3.Connection, package: str, excluded: tuple[str, ...]):
        self.connection = connection
        self.problems: list[CheckProblem] = []
        self.links: list[UmlLink] = []
        self.compositions: list[UmlComposition] = []
        self.realised: defaultdict[int, set[int]] = defaultdict(
            set
        )  # object id -> classes it realises
        package_rows = self.select("t_package")
        self.paths = _package_paths(package_rows)
        root_id = _resolve_package(self.paths, package)
        root = self.paths[root_id]
        self._check_excluded(excluded, root, package_rows)
        self.all_package_rows = {row["Package_ID"]: row for row in package_rows}
        self.package_rows = [
            row
            for row in package_rows
            if is_converted(self.paths[row["Package_ID"]], root, excluded)
        ]
        self.package_ids = {row["Package_ID"] for row in self.package_rows}
        self._load_objects(self.select("t_object"))
        self.connector_rows = self.select("t_connector")  # read once, for the three readers
        self.diagram_object_rows = self.select(
            "t_diagramobjects"
        )  # read once, for the boundaries and the two placers

    def _check_excluded(
        self, excluded: tuple[str, ...], root: str, package_rows: Sequence[sqlite3.Row]
    ) -> None:
        """An excluded path that matches no package of the subtree is a usage error (D-17)."""
        subtree = [
            self.paths[row["Package_ID"]]
            for row in package_rows
            if is_converted(self.paths[row["Package_ID"]], root, ())
        ]
        for base in excluded:
            if not any(is_within(path, base) for path in subtree):
                raise QeaUsageError(f"no package {base} under {leaf_of(root)}")

    def _index_objects(self, objects: list[sqlite3.Row]) -> None:
        self.object_rows = {row["Object_ID"]: row for row in objects}
        self.object_types = {row["Object_ID"]: row["Object_Type"] for row in objects}
        self.object_names = {row["Object_ID"]: row["Name"] or "" for row in objects}

    def _load_objects(self, objects: list[sqlite3.Row]) -> None:
        self._index_objects(objects)
        in_subtree = [row for row in objects if row["Package_ID"] in self.package_ids]
        self.class_rows = of_types(in_subtree, CONVERTED_TYPES)
        self.unexpected_rows = unexpected(in_subtree)
        self.object_instance_rows = of_types(in_subtree, (OBJECT_TYPE,))
        self.object_instance_ids = {row["Object_ID"] for row in self.object_instance_rows}
        self.state_rows = of_types(in_subtree, STATE_TYPES)
        self.state_ids = {row["Object_ID"] for row in self.state_rows}
        self.class_ids = {row["Object_ID"] for row in self.class_rows}
        self.boundary_rows = plain_boundaries(in_subtree)
        self.package_objects = _package_objects(self.package_rows, objects)

    def select(self, table: str) -> list[sqlite3.Row]:
        columns = ", ".join(TABLE_COLUMNS[table])
        return list(self.connection.execute(f"select {columns} from {table} order by rowid"))

    def label(self, object_id: int | None) -> str:
        return self.object_names.get(object_id) or str(object_id)
