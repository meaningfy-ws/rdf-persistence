"""The Enterprise Architect ``.qea`` reader (PD-3, PD-4): a model file in, ``UmlModel`` records out.

A ``.qea`` file is SQLite. The reader opens it read-only (A-6), checks every table and column it
needs before the first select, and copies what it needs into the generated ``Uml*`` records,
leaving every card, bound and note as the file writes it (the converter interprets them, D-11).
Everything it emits is sorted, whatever order SQLite returns rows in (A-5).

Two kinds of failure, kept apart: a *usage* error (not a SQLite file, a missing table or column,
an unknown or ambiguous package) raises ``QeaUsageError``, which the command line turns into
exit 2; a *model* problem (``no_rule``) is collected, all of them (A-9), and the reader then
returns the problems instead of a model.
"""

import sqlite3
from collections.abc import Sequence
from pathlib import Path

from rdf_persistence_generation.generated.rp_generation import CheckProblem, UmlModel
from rdf_persistence_generation.problems import format_problem
from rdf_persistence_generation.uml.adapters.qea import (
    class_rows,
    connector_rows,
    diagram_rows,
    package_rows,
)
from rdf_persistence_generation.uml.adapters.qea.database import (
    cannot_read,
    check_schema,
    open_database,
)
from rdf_persistence_generation.uml.adapters.qea.rows import no_rule
from rdf_persistence_generation.uml.adapters.qea.state_machines import StateMachines
from rdf_persistence_generation.uml.adapters.qea.subtree import Subtree


def read_qea(
    path: Path, package: str, excluded: Sequence[str] = ()
) -> UmlModel | list[CheckProblem]:
    """Read the subtree of ``package`` (a name, or a path ``A/B``) without the ``excluded`` paths.

    Returns the model, or every ``no_rule`` problem found, sorted.

    Raises:
        QeaUsageError: The path is no file, cannot be read, is not SQLite, any ``sqlite3.Error``
            occurs (corrupt, locked, changed during the read), a table or column is missing (a
            view or trigger named like a table is no table), or the package is unknown or
            ambiguous.
    """
    connection = open_database(path)
    try:
        check_schema(connection, path)
        return read(Subtree(connection, package, tuple(excluded)))
    except sqlite3.Error as error:
        raise cannot_read(path, error) from error
    finally:
        connection.close()


def read(subtree: Subtree) -> UmlModel | list[CheckProblem]:
    """Call the readers in the order that fixes the order of the problems, then build the model."""
    for row in subtree.unexpected_rows:
        subtree.problems.append(no_rule(row["Name"] or "", f"{row['Object_Type']} object"))
    connector_rows.read_connectors(subtree)
    outside = package_rows.outside_rows(subtree, connector_rows.connector_ends(subtree))
    nodes, flows, charts = StateMachines(subtree).read()
    model = UmlModel(
        uml_packages=package_rows.packages(subtree),
        uml_outside_packages=package_rows.outside_packages(subtree, outside),
        uml_classes=class_rows.classes(subtree),
        uml_outside_classes=[class_rows.class_record(row) for row in outside],
        uml_links=subtree.links,
        uml_compositions=subtree.compositions,
        uml_tagged_values=class_rows.tags(subtree),
        uml_boundaries=diagram_rows.boundaries(subtree),
        uml_diagrams=diagram_rows.diagrams(subtree),
        uml_objects=class_rows.objects(subtree),
        uml_state_nodes=nodes,
        uml_state_flows=flows,
        uml_statecharts=charts,
    )
    if not subtree.problems:
        return model
    unique = {format_problem(problem): problem for problem in subtree.problems}
    return [unique[line] for line in sorted(unique)]
