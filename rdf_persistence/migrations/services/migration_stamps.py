"""The stamp of a database: what it says about each schema's data version, read, written and checked (PD-2, PD-10, PD-24.1).

A stamp is one string literal per schema id in the stamps graph. ``stamp_problems`` checks a dump's stamps
graph against the versions a service may accept; ``stamps`` and ``stamp_if_none`` read and first-write the
stamps of a database in a store.
"""

from collections.abc import Collection, Mapping

from rdflib import Graph, Literal, URIRef
from rdflib.term import Node

from rdf_persistence.core.domain.exceptions import StoredDataInvalid
from rdf_persistence.core.domain.sparql import fill, term
from rdf_persistence.core.services.yaml_files import MOST_PROBLEMS, shown
from rdf_persistence.persistence.services.store import Store
from rdf_persistence.schema.services import vocabulary as v


def stamp_problems(graph: Graph, wanted: Mapping[str, Collection[str]]) -> str | None:
    """How a dump's stamps ``graph`` differs from one stamp per schema of ``wanted`` (schema id to the versions
    it may be at), or None: the one rule behind a restore's stamps check and ``migrate_dataset`` (PD-24.1).

    A schema with no stamp, a second stamp, a stamp of another schema or at another version, and a statement
    that is not a stamp are each a problem; the first ``MOST_PROBLEMS`` are listed.
    """
    held = sorted(graph, key=str)
    found = _stamps_by_schema(held)
    problems = [f"the stamp of {schema} is missing" for schema in wanted if schema not in found]
    problems += [d for triple in held if (d := _stamp_difference(triple, wanted))]
    problems += [
        f"<{schema}> has more than one stamp: {', '.join(texts)}"
        for schema, texts in found.items()
        if schema in wanted and len(texts) > 1
    ]
    more = len(problems) - MOST_PROBLEMS
    if not problems:
        return None
    return "; ".join(problems[:MOST_PROBLEMS]) + (f"; +{more} more" if more > 0 else "")


def _stamps_by_schema(held: list[tuple[Node, Node, Node]]) -> dict[str, list[str]]:
    """The versions, as shown, that each schema is stamped with in ``held``."""
    found: dict[str, list[str]] = {}
    for subject, predicate, value in held:
        if predicate == v.DATA_SCHEMA_VERSION:
            found.setdefault(str(subject), []).append(shown(str(value)))
    return found


def _stamp_difference(
    triple: tuple[Node, Node, Node], wanted: Mapping[str, Collection[str]]
) -> str | None:
    """How one statement of a dump's stamps graph differs from ``wanted``, or None."""
    subject, predicate, value = triple
    text, schema = shown(str(value)), shown(str(subject))
    if predicate != v.DATA_SCHEMA_VERSION or not _is_plain_literal(value):
        return f"{schema} {shown(str(predicate))} {text} is not a stamp"
    if str(subject) not in wanted:
        return f"{schema}, a schema this service does not run, is at {text}"
    accepted = wanted[str(subject)]
    if str(value) not in accepted:
        listed = ", ".join(repr(version) for version in accepted)
        return f"{schema} is at {text}, not {'one of ' if len(accepted) > 1 else ''}{listed}"
    return None


def _is_plain_literal(value: Node) -> bool:
    """A stamp is a string literal with no language tag and no datatype: the one the runner's guard matches.

    rdflib parses ``"1"`` to no datatype and ``"1"^^xsd:string`` to ``xsd:string``, and the two are unequal.
    """
    return isinstance(value, Literal) and value.language is None and value.datatype is None


SELECT_STAMPS = "SELECT ?schema ?version WHERE { GRAPH $graph { ?schema $p_stamp ?version } }"
# The first writer wins: the stamp is inserted only if the schema has none (as the IRI policy record is).
INSERT_STAMP = (
    "INSERT { GRAPH $graph { $schema $p_stamp $version } } "
    "WHERE { FILTER NOT EXISTS { GRAPH $graph { $schema $p_stamp ?any } } }"
)


async def stamps(store: Store, database: str, stamps_graph: URIRef) -> dict[str, str]:
    """The version each schema's data follows in ``database``: schema id to version.

    Raises:
        StoredDataInvalid: One schema has two stamps; the message names both versions.
    """
    text = fill(SELECT_STAMPS, graph=term(stamps_graph), p_stamp=term(v.DATA_SCHEMA_VERSION))
    found: dict[str, set[str]] = {}
    for row in await store.query(database, text):
        found.setdefault(str(row.schema), set()).add(str(row.version))  # type: ignore[union-attr]  # -- a SELECT answers rows, not bool or tuple
    for schema, held in found.items():
        if len(held) > 1:
            both = " and ".join(repr(version) for version in sorted(held))
            raise StoredDataInvalid(f"{database} holds two stamps of {schema}: {both}")
    return {schema: next(iter(held)) for schema, held in found.items()}


async def stamp_if_none(
    store: Store, database: str, stamps_graph: URIRef, schema_id: str, version: str
) -> None:
    """Stamp ``database`` with ``version`` for ``schema_id`` unless it has a stamp for it: first writer wins."""
    text = fill(
        INSERT_STAMP,
        graph=term(stamps_graph),
        schema=term(URIRef(schema_id)),
        p_stamp=term(v.DATA_SCHEMA_VERSION),
        version=term(Literal(version)),
    )
    await store.update(database, text)
