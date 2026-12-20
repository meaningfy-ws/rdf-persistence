"""The migration drafted from the changes between two locks, for the developer to review."""

from rdflib import URIRef

from rdf_persistence.core.domain.sparql import term
from rdf_persistence.migrations.services.generated.rp_migrations_services import (
    Migration,
    MigrationStep,
)
from rdf_persistence_generation.generated.rp_generation import LockChange, LockRule, SchemaLock
from rdf_persistence_generation.lock.changes import changes, described

DRAFT_DESCRIPTION = "Drafted by rp-generate from the schema change. Review every step."


def _drop_step(change: LockChange) -> MigrationStep:
    cls, slot = term(URIRef(str(change.class_uri))), term(URIRef(str(change.slot_uri)))
    return MigrationStep(
        title=f"DROP {slot} of {cls} (deletes data)",
        where_pattern=f"?s a {cls} ; {slot} ?o",
        delete_pattern=f"?s {slot} ?o",
    )


def _unresolved_step(change: LockChange) -> MigrationStep:
    return MigrationStep(
        title=described(change),
        unresolved=f"Write the step for this change, or remove it if no data needs moving: {described(change)}",
    )


def draft(old: SchemaLock, new: SchemaLock) -> Migration:
    """The migration from ``old`` to ``new``: a drop per destructive change, an unresolved step per
    needs-a-step change, nothing for a safe one. A not-migratable change never reaches a draft."""
    steps = [
        _drop_step(c) if c.rule == LockRule.DESTRUCTIVE else _unresolved_step(c)
        for c in changes(old, new)
        if c.rule in (LockRule.DESTRUCTIVE, LockRule.NEEDS_STEP)
    ]
    return Migration(
        schema_id=new.schema_id,
        from_version=old.schema_version,
        to_version=new.schema_version,
        description=DRAFT_DESCRIPTION,
        steps=steps,
    )
