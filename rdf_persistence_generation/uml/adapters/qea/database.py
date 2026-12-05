"""The ``.qea`` file as a SQLite database: opened read-only and its schema checked (PD-3, PD-4).

A ``.qea`` file is SQLite. It is opened read-only (A-6), and every table and column the reader
needs is checked before the first select.
"""

import sqlite3
from pathlib import Path

from rdf_persistence_generation.exceptions import QeaUsageError

SHOWN = 200  # how much of a rejected input an error text echoes

# The tables and the columns read from them (PD-3, with `t_connector.Direction` from D-14).
TABLE_COLUMNS: dict[str, tuple[str, ...]] = {
    "t_package": ("Package_ID", "Name", "Parent_ID", "Notes", "ea_guid"),
    "t_object": (
        "Object_ID",
        "Object_Type",
        "Name",
        "Alias",
        "Note",
        "Package_ID",
        "Stereotype",
        "Abstract",
        "ea_guid",
        "Classifier",
        "RunState",
        "NType",
        "ParentID",
    ),
    "t_attribute": (
        "ID",
        "Object_ID",
        "Name",
        "Notes",
        "Type",
        "Classifier",
        "LowerBound",
        "UpperBound",
        "Pos",
        "Stereotype",
    ),
    "t_connector": (
        "Connector_ID",
        "Connector_Type",
        "SubType",
        "Stereotype",
        "Notes",
        "Direction",
        "Start_Object_ID",
        "End_Object_ID",
        "SourceRole",
        "SourceCard",
        "SourceIsAggregate",
        "DestRole",
        "DestCard",
        "DestIsAggregate",
        "PDATA1",
        "Name",
        "PDATA2",
        "PDATA3",
        "PDATA4",
        "PDATA5",
        "ea_guid",
    ),
    "t_objectproperties": ("Object_ID", "Property", "Value", "Notes"),
    "t_xref": ("Client", "Name", "Description"),
    "t_diagramobjects": ("Diagram_ID", "Object_ID"),
    "t_diagramlinks": ("DiagramID", "ConnectorID", "Hidden"),
    "t_diagram": ("Diagram_ID", "Name", "Package_ID", "Diagram_Type", "ParentID"),
    "t_connectortag": ("ElementID", "Property", "VALUE", "NOTES"),
    "t_operation": ("Object_ID",),
}

SQLITE_HEADER = b"SQLite format 3\x00"


def cannot_read(path: Path, reason: object) -> QeaUsageError:
    return QeaUsageError(f"{path} cannot be read: {str(reason)[:SHOWN]}")


def _check_header(path: Path) -> None:
    """The path is a readable file that starts with the SQLite header."""
    if not path.is_file():
        raise QeaUsageError(f"{path}: no such file")
    try:
        with path.open("rb") as handle:
            header = handle.read(len(SQLITE_HEADER))
    except OSError as error:
        raise cannot_read(path, error.strerror or error) from error
    if header != SQLITE_HEADER:
        raise QeaUsageError(f"{path} is not an Enterprise Architect .qea (SQLite) file")


def open_database(path: Path) -> sqlite3.Connection:
    """Open the file read-only after checking it is there, readable and SQLite (PD-1).

    With no ``-wal`` file beside it the file is opened ``immutable``, so SQLite creates no side
    file; with one (EA has the model open) it is opened ``mode=ro``, as the side files are there.
    """
    _check_header(path)
    mode = "mode=ro" if Path(f"{path}-wal").exists() else "immutable=1"
    connection = None
    try:
        connection = sqlite3.connect(f"{path.resolve().as_uri()}?{mode}", uri=True)
        connection.row_factory = sqlite3.Row
        connection.execute("pragma trusted_schema=OFF")
        connection.execute("pragma query_only=ON")
        connection.execute("select name from sqlite_master").fetchall()
    except sqlite3.Error as error:
        if connection is not None:
            connection.close()
        raise cannot_read(path, error) from error
    return connection


def _check_tables(connection: sqlite3.Connection, path: Path) -> None:
    tables = {
        row[0] for row in connection.execute("select name from sqlite_master where type = 'table'")
    }
    for table in TABLE_COLUMNS:
        if table not in tables:
            raise QeaUsageError(f"{path} has no table {table}")


def check_schema(connection: sqlite3.Connection, path: Path) -> None:
    _check_tables(connection, path)
    for table, wanted in TABLE_COLUMNS.items():
        present = {row[1] for row in connection.execute(f"pragma table_info({table})")}
        for column in wanted:
            if column not in present:
                raise QeaUsageError(f"{path}: table {table} has no column {column}")
