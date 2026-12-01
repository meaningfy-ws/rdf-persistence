"""Row values and row filters of the ``.qea`` reader: the type constants and the small readers.

Each helper takes a ``sqlite3.Row`` value or a list of rows and gives back a plain value; none
touches the connection.
"""

import re
import sqlite3
from collections.abc import Iterable

from rdf_persistence_generation.generated.rp_generation import (
    CheckProblem,
    UmlLinkKind,
    UmlRule,
    UmlRunValue,
)
from rdf_persistence_generation.uml.models.ea_terms import (
    CLASS_TYPE,
    ENUMERATION_TYPE,
    NOT_MARKED,
)

BOUNDARY_TYPE = "Boundary"
OBJECT_TYPE = "Object"  # an instance of a drawn class: read as a UmlObject, never a problem
STATE_TYPE = "State"
STATE_NODE_TYPE = "StateNode"
STATE_TYPES = frozenset({STATE_TYPE, STATE_NODE_TYPE})
STATE_MACHINE_TYPE = (
    "StateMachine"  # owns a Statechart diagram and carries the workflow's tags (D-1)
)
INITIAL_NODE_TYPE = 3  # the `NType` EA gives an Initial node
STATE_FLOW_TYPE = "StateFlow"
PDATA_COLUMNS = ("PDATA1", "PDATA2", "PDATA3", "PDATA4", "PDATA5")
CONVERTED_TYPES = frozenset({CLASS_TYPE, ENUMERATION_TYPE})
# Object types that are drawing furniture, never converted and never a problem.
PACKAGE_TYPE = "Package"  # the object that draws a package; it shares the package's ea_guid
IGNORED_TYPES = frozenset({PACKAGE_TYPE, "Note", "Text", BOUNDARY_TYPE})
# Drawing furniture a diagram may show with no record of its own: not a member of a ``UmlDiagram`` (PD-12).
FURNITURE_TYPES = frozenset({PACKAGE_TYPE, "Note", "Text"})
LINK_KINDS: dict[str, UmlLinkKind] = {
    "Association": UmlLinkKind.ASSOCIATION,
    "Dependency": UmlLinkKind.DEPENDENCY,
    "Generalization": UmlLinkKind.GENERALISATION,
    "Generalisation": UmlLinkKind.GENERALISATION,
}
AGGREGATION_TYPE = "Aggregation"  # read as a UmlComposition, never a UmlLink (PD-1)
REALISATION_TYPES = frozenset({"Realisation", "Realization"})  # read into UmlObject.realised_ids
OWN_GRAPH_STEREOTYPE = "own graph"
MEMO = "<memo>"
NO_CLASS = "0"  # what EA writes in `PDATA1` when no class backs the association
MULTIPLE_STEREOTYPES = 2
STEREOTYPES_XREF = "Stereotypes"
XREF_STEREOTYPE_NAME = re.compile(r"Name=([^;]+);")
ASSIGNMENT = "="  # splits `Key=value` at the first one, so `Op==` has the value `=`
RUN_STATE_BLOCK = re.compile(r"@VAR;(?P<body>.*?)@ENDVAR;", re.DOTALL)


def text(value: object) -> str | None:
    """The value as the file wrote it, ``None`` when it is ``NULL`` or empty (D-11)."""
    if value is None or str(value).strip() == "":
        return None
    return str(value)


def integer(value: object) -> int | None:
    as_text = text(value)
    if as_text is None:
        return None
    try:
        return int(as_text)
    except ValueError:
        return None


def no_rule(element: str, what: str) -> CheckProblem:
    return CheckProblem(
        rule=UmlRule.NO_RULE.value, element=element, message=f"{what}: no rule converts it"
    )


def of_types(rows: Iterable[sqlite3.Row], types: Iterable[str]) -> list[sqlite3.Row]:
    wanted = set(types)
    return [row for row in rows if row["Object_Type"] in wanted]


def unexpected(rows: Iterable[sqlite3.Row]) -> list[sqlite3.Row]:
    """Rows whose object type is neither converted nor drawing furniture."""
    known = CONVERTED_TYPES | IGNORED_TYPES | STATE_TYPES | {OBJECT_TYPE, STATE_MACHINE_TYPE}
    return [row for row in rows if row["Object_Type"] not in known]


def run_values(run_state: object) -> list[UmlRunValue]:
    """The ``@VAR`` blocks of a ``RunState``, copied as written; judging them is the role rule's."""
    values = []
    for block in RUN_STATE_BLOCK.finditer(text(run_state) or ""):
        parts = (part.partition(ASSIGNMENT) for part in block.group("body").split(";"))
        fields = {key: value for key, separator, value in parts if separator}
        values.append(
            UmlRunValue(
                variable=fields.get("Variable"),
                value=fields.get("Value"),
                operator=fields.get("Op"),
            )
        )
    return values


def run_state_rest(run_state: object) -> str | None:
    """The text of a ``RunState`` outside its ``@VAR`` blocks, stripped; the role rule judges it (D-4)."""
    return text(RUN_STATE_BLOCK.sub("", text(run_state) or "").strip())


def tag_text(value: str | None, notes: str | None) -> str | None:
    """A tagged value's text: its ``Value``, or, for a ``<memo>``, the text EA keeps in the notes."""
    return notes if value == MEMO else value


def plain_boundaries(rows: Iterable[sqlite3.Row]) -> list[sqlite3.Row]:
    """The boundaries without a stereotype: a stereotyped one is a legend, not an aggregate."""
    return [row for row in of_types(rows, {BOUNDARY_TYPE}) if text(row["Stereotype"]) is None]


def mark(value: object) -> int | str:
    """An end's ``IsAggregate`` as a number, ``NULL`` being unmarked; text that is no number as written."""
    as_text = text(value)
    if as_text is None:
        return NOT_MARKED
    try:
        return int(as_text)
    except ValueError:
        return as_text
