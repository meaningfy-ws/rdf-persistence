"""Migration files: loaded, checked, and turned into the one guarded update request (PD-4 to PD-8).

A migration is a reviewed YAML file of steps. Each step holds group graph patterns as text; the
toolkit wraps them into one request per migration and database whose every operation matches only
while the database's stamp is still ``from_version``, so a second sender changes nothing.
"""

import re
from collections.abc import Iterable
from pathlib import Path
from typing import Any

from linkml_runtime.utils.schemaview import SchemaView
from pydantic import ValidationError
from pyparsing import ParseBaseException
from rdflib import URIRef

from rdf_persistence.core.domain.exceptions import InvalidMigration, SparqlError
from rdf_persistence.core.domain.sparql import term, term_list
from rdf_persistence.core.domain.sparql_check import CODEPOINT_ESCAPE
from rdf_persistence.core.domain.sparql_parsing import parse_update
from rdf_persistence.core.services.yaml_files import SHOWN, problems_of, read_mapping, shown
from rdf_persistence.migrations.services.generated.rp_migrations_services import Migration
from rdf_persistence.migrations.services.grant_operations import grant_problem

# The stamp names stay importable from this face; they live in migration_stamps.
from rdf_persistence.migrations.services.migration_stamps import (
    INSERT_STAMP as INSERT_STAMP,
)
from rdf_persistence.migrations.services.migration_stamps import (
    SELECT_STAMPS as SELECT_STAMPS,
)
from rdf_persistence.migrations.services.migration_stamps import (
    stamp_if_none as stamp_if_none,
)
from rdf_persistence.migrations.services.migration_stamps import (
    stamp_problems as stamp_problems,
)
from rdf_persistence.migrations.services.migration_stamps import (
    stamps as stamps,
)
from rdf_persistence.migrations.services.step_operations import operations, step_problem
from rdf_persistence.schema.services.comment_classes import CommentClasses

_CHECKED_STAMPS = URIRef("urn:stamps")  # any graph IRI will do to check the shape of the request


def load_migration(path: Path) -> Migration:
    """The migration in the YAML file ``path``, validated and checked step by step (PD-6).

    Raises:
        InvalidMigration: The file cannot be read, is not YAML or not a migration, or a step is a
            draft, lacks a pattern, holds a pattern that does not parse alone, is too long to check,
            has a codepoint escape, a prefixed name, or (in what the parser understood) a blank node
            or one of the toolkit's own predicates in a template, a graph or service pattern or a
            reserved variable, or the request built from the migration does not parse into the
            expected operations; the file has a key twice, or the schema id has a codepoint
            escape; ``grant_roles`` drops a name it renames from or to, renames a name to a name it
            renames or to itself, renames a name twice, or has an empty name; the message names the
            file and the step.
    """
    migration = _validated(
        path, _with_renames_listed(read_mapping(path, "migration", InvalidMigration))
    )
    if CODEPOINT_ESCAPE.search(migration.schema_id):
        raise InvalidMigration(f"{path}: schema_id has a codepoint escape (\\u or \\U)")
    for number, step in enumerate(migration.steps or [], start=1):
        if problem := step_problem(step):
            raise InvalidMigration(f"{path}: step {number} ({shown(step.title)}): {problem}")
    if problem := grant_problem(migration.grant_roles):
        raise InvalidMigration(f"{path}: grant_roles {problem}")
    if problem := _request_problem(migration):
        raise InvalidMigration(f"{path}: {problem}")
    return migration


_NOT_IN_NAME = re.compile(r"[^A-Za-z0-9.-]")


def migration_file_name(from_version: str, to_version: str) -> str:
    """``<from>__<to>.yaml``, each version with every character outside ``[A-Za-z0-9.-]`` as ``_`` (PD-4)."""
    return f"{_NOT_IN_NAME.sub('_', from_version)}__{_NOT_IN_NAME.sub('_', to_version)}.yaml"


# The ordered versions, and the migration from each version to the next (versions[i] to
# versions[i + 1] is migrations[i]). A plain pair: a record class would be a hand-written model.
Chain = tuple[tuple[str, ...], tuple[Migration, ...]]


def load_chain(folder: Path, schema_id: str, current: str) -> Chain:
    """The versions of one schema in order and the migration between each pair (PD-4).

    Reads every ``*.yaml`` of ``folder`` with ``load_migration``; other files, the lock among them,
    are ignored. With no file the chain is ``current`` alone.

    Raises:
        InvalidMigration: The folder is missing, a file fails ``load_migration``, a file's schema id
            is not ``schema_id`` or its name is not ``<from>__<to>.yaml`` of its fields, or the files
            do not form one line ending at ``current`` (a fork, two files reaching one version, a
            file leaving ``current``, a gap, a cycle, two files for one step); the message names the
            files.
    """
    files = _checked_files(folder, schema_id)
    by_from = _one_per(files, "from_version", "leave")
    by_to = _one_per(files, "to_version", "reach")
    if current in by_from:
        raise InvalidMigration(f"{by_from[current]} leaves {current}, the version the schema runs")
    line = _line_ending_at(files, by_to, current)
    if stranded := sorted(path.name for path in files if path not in line):
        raise InvalidMigration(
            f"{', '.join(stranded)} not on the one line of versions that ends at {current}"
            " (a gap or a cycle)"
        )
    migrations = tuple(files[path] for path in line)
    return (*(m.from_version for m in migrations), current), migrations


def _checked_files(folder: Path, schema_id: str) -> dict[Path, Migration]:
    if not folder.is_dir():
        raise InvalidMigration(f"the migrations folder {folder} does not exist")
    files = {path: load_migration(path) for path in sorted(folder.glob("*.yaml"))}
    for path, migration in files.items():
        if problem := _file_problem(path, migration, schema_id):
            raise InvalidMigration(f"{path}: {problem}")
    return files


def _line_ending_at(
    files: dict[Path, Migration], by_to: dict[str, Path], current: str
) -> list[Path]:
    """The files from the oldest step to the one reaching ``current``."""
    line: list[Path] = []
    version = current
    while version in by_to:
        line.append(by_to[version])
        version = files[by_to[version]].from_version
    return line[::-1]


SchemaChain = tuple[str, Chain]  # the schema id and its chain


def chain_of(view: SchemaView, folder: Path) -> SchemaChain:
    """The schema id of ``view`` and the chain of ``folder`` that ends at the schema's version (PD-24.2).

    Raises:
        InvalidMigration: The schema has no ``version``, or ``load_chain`` refuses the folder.
    """
    schema_id = str(view.schema.id)
    if not view.schema.version:
        raise InvalidMigration(
            f"the schema {schema_id} has no version: add version: to the root schema"
        )
    return schema_id, load_chain(folder, schema_id, str(view.schema.version))


def with_classes(found: SchemaChain, cls: URIRef, more: Iterable[URIRef]) -> SchemaChain:
    """``found`` where each ``IN (<cls>)`` of a step's where pattern asks for the classes ``more`` too.

    A file of the toolkit's chain names a class of the toolkit there; the classes an application's
    schema has below it are known only when the service builds its chains. With ``CommentClasses``
    it asks for any class but their ``others``, so a class the schema does not know is asked for too.
    """
    schema_id, (ordered, migrations) = found
    # sorted: the same schema gives the same request
    if isinstance(more, CommentClasses):
        listed = f"NOT IN ({term_list(sorted(more.others - {cls}))})"
    else:
        listed = f"IN ({term_list([cls, *sorted(set(more) - {cls})])})"

    def filled(migration: Migration) -> Migration:
        steps = [
            step.replaced(where_pattern=step.where_pattern.replace(f"IN ({term(cls)})", listed))
            if step.where_pattern
            else step
            for step in migration.steps or []
        ]
        return migration.replaced(steps=steps) if steps else migration

    return schema_id, (ordered, tuple(filled(migration) for migration in migrations))


def versions(chain: Chain) -> tuple[str, ...]:
    """The versions of ``chain`` in order, the oldest first."""
    return chain[0]


def first_version(chain: Chain) -> str:
    """The version a database with no stamp is taken to be at (PD-10)."""
    return versions(chain)[0]


def current_version(chain: Chain) -> str:
    """The last version of ``chain``: the one the schema runs."""
    return versions(chain)[-1]


def pending_from(chain: Chain, version: str) -> tuple[Migration, ...] | None:
    """The migrations that bring ``version`` to the last one, in order; none at the last version.

    Returns None when ``version`` is not in the chain (data newer than the service, or foreign).
    """
    ordered, migrations = chain
    if version not in ordered:
        return None
    return migrations[ordered.index(version) :]


def _file_problem(path: Path, migration: Migration, schema_id: str) -> str | None:
    if migration.schema_id != schema_id:
        return f"is for the schema {shown(migration.schema_id)}, not {shown(schema_id)}"
    expected = migration_file_name(migration.from_version, migration.to_version)
    if path.name != expected:
        steps = f"{shown(migration.from_version)} to {shown(migration.to_version)}"
        return f"holds the step {steps}, so it is named {shown(expected)}"
    return None


def _one_per(files: dict[Path, Migration], field: str, verb: str) -> dict[str, Path]:
    """The file for each value of ``field``; two files for one value are a fork or a duplicate."""
    found: dict[str, Path] = {}
    for path, migration in files.items():
        value = getattr(migration, field)
        if value in found:
            other = found[value]
            raise InvalidMigration(
                f"{other.name} and {path.name} both {verb} {shown(value)}: a fork or a duplicate step"
            )
        found[value] = path
    return found


def _with_renames_listed(data: dict[Any, Any]) -> dict[Any, Any]:
    """``data`` with ``grant_roles.rename`` as the list of pairs the model has, when the file wrote a map.

    The file reads ``rename: {old: new}``; a map keeps the pairs in file order and cannot repeat an old
    name. Anything else is left for the validation to refuse.
    """
    roles = data.get("grant_roles")
    if not (isinstance(roles, dict) and isinstance(roles.get("rename"), dict)):
        return data
    pairs = [{"from_role": old, "to_role": new} for old, new in roles["rename"].items()]
    return {**data, "grant_roles": {**roles, "rename": pairs}}


def _validated(path: Path, data: dict[Any, Any]) -> Migration:
    try:
        return Migration.model_validate(data)
    except ValidationError as error:
        raise InvalidMigration(f"{path}: {problems_of(error)}") from error


def migration_request(
    migration: Migration, stamps: URIRef, *, grants: bool = False, registry: URIRef | None = None
) -> str:
    """The one update request that moves a database from ``from_version`` to ``to_version`` (PD-7).

    Every step as PD-5 states it, then, when ``grants`` is true and the file has ``grant_roles``, the
    operations that rename or drop the roles of the stored grants (grant-roles D-4); then, if there is a
    step or a grant operation, the rotation of every ``rp:version`` token (PD-8), then the stamp move;
    each operation matches only the ``from_version`` stamp. A pattern goes in only as ``checked_group``
    answers it. ``grants`` is true for the system database alone: the grants live there.

    ``registry`` is the registry graph of the database; a step with ``insert_into_sibling`` reads in it,
    and in no other graph, which graphs are listed. None means that the database has no registry graph
    (the system database); whoever migrates a tenant's or the application's database passes it.

    Raises:
        SparqlError: The schema id is not an IRI that SPARQL can carry, or a pattern fails its check.
    """
    return ";\n".join(operations(migration, stamps, grants=grants, registry=registry))


def _request_problem(migration: Migration) -> str | None:
    """What is wrong with the request built from the migration, or None."""
    try:
        expected = len(operations(migration, _CHECKED_STAMPS, grants=True))
        request = migration_request(migration, _CHECKED_STAMPS, grants=True)
        found = len(parse_update(request).request)
    except SparqlError as error:
        return f"cannot build the request: {str(error)[:SHOWN]}"
    except (ParseBaseException, RecursionError) as error:
        return f"the request does not parse: {str(error)[:SHOWN]}"
    if found != expected:
        return f"the request parses into {found} operations, not the {expected} a migration makes"
    return None
