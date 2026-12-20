"""The differences between two locks, classified by the table of PD-3."""

from collections.abc import Iterator

from rdf_persistence_generation.generated.rp_generation import (
    LockChange,
    LockedClass,
    LockedEnum,
    LockedSlot,
    LockRule,
    SchemaLock,
)
from rdf_persistence_generation.lock.summary import merged


def described(change: LockChange) -> str:
    """The change as one line: the sentence, then the slot of the class, or the enum and value."""
    where = " of ".join(f"<{p}>" for p in (change.slot_uri, change.class_uri) if p)
    about = where or " ".join(p for p in (change.enum_name, change.enum_value) if p)
    return f"{change.what}: {about}" if about else change.what


def _slot_changes(class_uri: str, old: LockedSlot, new: LockedSlot) -> Iterator[LockChange]:
    rows = (
        (
            bool(old.inlined) != bool(new.inlined),
            LockRule.NOT_MIGRATABLE,
            "inlined changed (data would move between graphs)",
        ),
        (
            old.range != new.range,
            LockRule.NEEDS_STEP,
            f"range changed from {old.range} to {new.range}",
        ),
        (bool(new.required) and not old.required, LockRule.NEEDS_STEP, "slot became required"),
        (bool(old.required) and not new.required, LockRule.SAFE, "required dropped"),
        (
            bool(old.multivalued) and not new.multivalued,
            LockRule.NEEDS_STEP,
            "multivalued became single",
        ),
        (bool(new.multivalued) and not old.multivalued, LockRule.SAFE, "single became multivalued"),
    )
    for happened, rule, what in rows:
        if happened:
            yield LockChange(rule=rule, what=what, class_uri=class_uri, slot_uri=new.slot_uri)


def _class_changes(old: LockedClass, new: LockedClass) -> Iterator[LockChange]:
    uri = new.class_uri
    if (old.iri_type, old.root_path) != (new.iri_type, new.root_path):
        yield LockChange(
            rule=LockRule.NOT_MIGRATABLE,
            what=f"IRI type or path changed from {old.iri_type}/{old.root_path} "
            f"to {new.iri_type}/{new.root_path} (a step cannot change an IRI)",
            class_uri=uri,
        )
    if old.root_database != new.root_database:
        yield LockChange(
            rule=LockRule.NOT_MIGRATABLE,
            what=f"database changed from {old.root_database} to {new.root_database} "
            "(the data would be read from another database)",
            class_uri=uri,
        )
    yield from _class_slot_changes(old, new)


def _by_iri(lock: LockedClass) -> dict[str, list[LockedSlot]]:
    found: dict[str, list[LockedSlot]] = {}
    for slot in lock.locked_slots or []:
        found.setdefault(slot.slot_uri, []).append(slot)
    return found


def _class_slot_changes(old: LockedClass, new: LockedClass) -> Iterator[LockChange]:
    """The slot changes of a class, slot by slot; slots that share an IRI (#277) are paired.

    The slots an IRI keeps unchanged pair first; the rest pair in lock order, an unpaired old one
    being removed and an unpaired new one added.
    """
    uri = new.class_uri
    old_slots, new_slots = _by_iri(old), _by_iri(new)
    for slot_uri in sorted(old_slots.keys() | new_slots.keys()):
        before, after = list(old_slots.get(slot_uri, [])), list(new_slots.get(slot_uri, []))
        for kept in [s for s in after if s in before]:
            before.remove(kept)
            after.remove(kept)
        for old_slot, new_slot in zip(before, after, strict=False):
            yield from _slot_changes(uri, old_slot, new_slot)
        yield from _unpaired_slots(uri, slot_uri, before, after)


def _unpaired_slots(
    uri: str, slot_uri: str, before: list[LockedSlot], after: list[LockedSlot]
) -> Iterator[LockChange]:
    """The old slots left without a new one are removed, the new ones left without an old one added."""
    yield from _removed_slots(uri, slot_uri, before[len(after) :])
    yield from _added_slots(uri, slot_uri, after[len(before) :])


def _removed_slots(uri: str, slot_uri: str, removed: list[LockedSlot]) -> Iterator[LockChange]:
    for _ in removed:
        yield LockChange(
            rule=LockRule.DESTRUCTIVE,
            what="slot removed (deletes data)",
            class_uri=uri,
            slot_uri=slot_uri,
        )


def _added_slots(uri: str, slot_uri: str, added: list[LockedSlot]) -> Iterator[LockChange]:
    for slot in added:
        rule = LockRule.NEEDS_STEP if slot.required else LockRule.SAFE
        yield LockChange(rule=rule, what="slot added", class_uri=uri, slot_uri=slot_uri)


def _enum_changes(old: LockedEnum, new: LockedEnum) -> Iterator[LockChange]:
    before, after = set(old.enum_values or []), set(new.enum_values or [])
    for value in sorted(after - before):
        yield LockChange(
            rule=LockRule.SAFE, what="enum value added", enum_name=new.name, enum_value=value
        )
    for value in sorted(before - after):
        yield LockChange(
            rule=LockRule.NEEDS_STEP,
            what="enum value removed",
            enum_name=new.name,
            enum_value=value,
        )


def _all_class_changes(old: SchemaLock, new: SchemaLock) -> Iterator[LockChange]:
    old_classes = {c.class_uri: c for c in merged(old.locked_classes or [])}
    new_classes = {c.class_uri: c for c in merged(new.locked_classes or [])}
    for uri in sorted(old_classes.keys() | new_classes.keys()):
        yield from _class_difference(uri, old_classes.get(uri), new_classes.get(uri))


def _class_difference(
    uri: str, old: LockedClass | None, new: LockedClass | None
) -> Iterator[LockChange]:
    if new is None:
        yield LockChange(rule=LockRule.NEEDS_STEP, what="class removed", class_uri=uri)
    elif old is None:
        yield LockChange(rule=LockRule.SAFE, what="class added", class_uri=uri)
    else:
        yield from _class_changes(old, new)


def _enum_or_empty(enums: dict[str, LockedEnum], name: str) -> LockedEnum:
    return enums.get(name) or LockedEnum(name=name)


def _all_enum_changes(old: SchemaLock, new: SchemaLock) -> Iterator[LockChange]:
    old_enums = {e.name: e for e in old.locked_enums or []}
    new_enums = {e.name: e for e in new.locked_enums or []}
    for name in sorted(old_enums.keys() | new_enums.keys()):
        yield from _enum_changes(_enum_or_empty(old_enums, name), _enum_or_empty(new_enums, name))


def changes(old: SchemaLock, new: SchemaLock) -> list[LockChange]:
    """The differences from ``old`` to ``new``, each classified by the PD-3 table; sorted, so stable."""
    return [*_all_class_changes(old, new), *_all_enum_changes(old, new)]
