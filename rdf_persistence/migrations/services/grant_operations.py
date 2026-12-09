"""The steps that rename and drop the roles of the stored grants, and the checks of a file's ``grant_roles`` (grant-roles D-4).

Each rename or drop is made into a ``MigrationStep``, so it goes through the same guarded template as a
consumer's step. The patterns hold ``?rec``, ``?old``, ``?new``, ``?x``, ``?a``, ``?t``, ``?p`` and ``?o`` as
ordinary variables of the step; the role names enter as literals made with ``term``.
"""

from collections.abc import Collection

from rdflib import Literal

from rdf_persistence.core.domain.sparql import fill, term
from rdf_persistence.core.services.yaml_files import shown
from rdf_persistence.migrations.services.generated.rp_migrations_services import (
    GrantRoles,
    MigrationStep,
)
from rdf_persistence.schema.services import vocabulary as v

_DEDUP_WHERE = (  # a grant whose renamed form the same assignee holds on the same target (DEC-3)
    "?rec $p_grant ?old . ?old $p_role $old_role ; $p_assignee ?a ; $p_target ?t . "
    "?rec $p_grant ?new . ?new $p_role $new_role ; $p_assignee ?a ; $p_target ?t . "
    "?old ?p ?o ."
)
_DEDUP_DELETE = "?rec $p_grant ?old . ?old ?p ?o ."
_RENAME_WHERE = "?rec $p_grant ?x . ?x $p_role $old_role ."
_RENAME_DELETE = "?x $p_role $old_role ."
_RENAME_INSERT = "?x $p_role $new_role ."
_DROP_WHERE = "?rec $p_grant ?x . ?x $p_role $role . ?x ?p ?o ."
_DROP_DELETE = "?rec $p_grant ?x . ?x ?p ?o ."


def grant_steps(roles: GrantRoles | None) -> list[MigrationStep]:
    """The steps that rename and drop the roles of the stored grants, in the order that must be kept.

    Each rename in file order: first the removal of the grants whose renamed form the same assignee holds
    on the same target, then the rename itself; so a merge (two names renamed to one) leaves no duplicate
    grant, which would stop the access record from decoding. The drops come last.
    """
    if roles is None:
        return []
    steps = [
        step for pair in roles.rename or [] for step in rename_steps(pair.from_role, pair.to_role)
    ]
    return [*steps, *(drop_step(name) for name in roles.drop or [])]


def rename_steps(old: str, new: str) -> list[MigrationStep]:
    grant, role = term(v.GRANTS), term(v.ROLE)
    source, result = term(Literal(old)), term(Literal(new))
    removal = MigrationStep(
        title=f"delete the grant of {old!r} that {new!r} already gives",
        where_pattern=fill(
            _DEDUP_WHERE,
            p_grant=grant,
            p_role=role,
            p_assignee=term(v.ASSIGNEE),
            p_target=term(v.TARGET),
            old_role=source,
            new_role=result,
        ),
        delete_pattern=fill(_DEDUP_DELETE, p_grant=grant),
    )
    renaming = MigrationStep(
        title=f"rename the role {old!r} to {new!r}",
        where_pattern=fill(_RENAME_WHERE, p_grant=grant, p_role=role, old_role=source),
        delete_pattern=fill(_RENAME_DELETE, p_role=role, old_role=source),
        insert_pattern=fill(_RENAME_INSERT, p_role=role, new_role=result),
    )
    return [removal, renaming]


def drop_step(name: str) -> MigrationStep:
    grant = term(v.GRANTS)
    return MigrationStep(
        title=f"delete the grants of the role {name!r}",
        where_pattern=fill(
            _DROP_WHERE, p_grant=grant, p_role=term(v.ROLE), role=term(Literal(name))
        ),
        delete_pattern=fill(_DROP_DELETE, p_grant=grant),
    )


def grant_problem(roles: GrantRoles | None) -> str | None:
    """What is wrong with the ``grant_roles`` of a file, or None; two names renamed to one are a merge, allowed."""
    if roles is None:
        return None
    pairs = [(pair.from_role, pair.to_role) for pair in roles.rename or []]
    drops = roles.drop or []
    return name_problem(pairs, drops) or overlap_problem(pairs, drops)


def name_problem(pairs: list[tuple[str, str]], drops: list[str]) -> str | None:
    """An empty name, a rename to itself, or one name renamed twice."""
    sources = [source for source, _ in pairs]
    if any(not name.strip() for name in (*sources, *(target for _, target in pairs), *drops)):
        return "has an empty role name"
    return named("renames {} to itself", [s for s, t in pairs if s == t]) or named(
        "renames {} more than once", [s for s in sources if sources.count(s) > 1]
    )


def overlap_problem(pairs: list[tuple[str, str]], drops: list[str]) -> str | None:
    """A chain of renames, or a dropped name that is also renamed from or to."""
    sources = {source for source, _ in pairs}
    targets = {target for _, target in pairs}
    return named("renames {} and also renames to it (no chains)", sources & targets) or named(
        "drops {}, which it also renames", set(drops) & (sources | targets)
    )


def named(template: str, names: Collection[str]) -> str | None:
    """``template`` with the first of ``names`` (in sorted order) shown, or None when there is none."""
    return template.format(shown(min(names))) if names else None
