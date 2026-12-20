"""The release of assignees who lost read access, as the service does it (assignee-release-hardening D-2, D-4, D-5; T2-T5).

Every scene seeds its books through ``Collaboration.assign`` (the way users do), except T5's token-role
assignee, which ``assign`` refuses by design. The release is ``Assignments.release_unreadable()``, which tests
every assignee against the access record the object was built with.
"""

import logging
from collections.abc import AsyncIterator, Callable, Sequence
from contextlib import asynccontextmanager
from typing import Any

import pytest
from opentelemetry.trace import StatusCode
from pydantic import ValidationError

from rdf_persistence import generated_models
from rdf_persistence.access.adapters.generated.callers.rp_access_callers import CallerAccess
from rdf_persistence.access.services.policy import AccessPolicy
from rdf_persistence.collaboration.services.aggregate_validators import AggregateValidators
from rdf_persistence.collaboration.services.assignments import Assignments
from rdf_persistence.collaboration.services.rule_types import AggregateReader
from rdf_persistence.collaboration.services.workflows import Workflows
from rdf_persistence.collaboration.services.write_guards import WriteGuards
from rdf_persistence.core.domain.exceptions import (
    DatabaseGone,
    Forbidden,
    InvalidBody,
    InvalidIri,
    KeyConflict,
    RuleRefusal,
    StoredDataInvalid,
    StoreUnavailable,
)
from rdf_persistence.core.domain.generated.rp_core import Principal
from rdf_persistence.persistence.services.listing import Listings
from rdf_persistence.persistence.services.session import Session
from rdf_persistence.testkit import FakeStore, fake_session
from rdf_persistence.testkit.fakes import FAKE_DATABASE
from tests.toy import (
    ADA,
    MODULES,
    TENANT,
    TOY_SCHEMA,
    book_iri,
    caller,
    dune,
    held,
    role,
    toy_mapper,
)
from tests.unit.collaboration.assignees_world import (
    LIBRARIAN,
    NOBODY,
    P1,
    P2,
    TWO,
    AssigneesWorld,
    add,
    assignees_of,
    assigner,
    replace,
    write_world,
)
from tests.unit.collaboration.collaboration_data import REVIEW, VIEW, combined, version_of

pytestmark = pytest.mark.spec("rp-workflow", "Losing read access releases an assignment")

B1, B2 = book_iri(1), book_iri(2)
REFUSED = "Refused"
STEP = "rp.step"
RELEASE_SPAN = "rp.assignees.release"
# P1 lost every grant; P2 and the librarian kept theirs
LOST_P1 = held(role("librarian"), role("reader", who=P2))


@pytest.fixture
def world(tmp_path) -> AssigneesWorld:
    return write_world(tmp_path)


@pytest.fixture
async def store() -> FakeStore:
    fake = FakeStore()
    await fake.create_dataset(FAKE_DATABASE)
    return fake


@asynccontextmanager
async def tenant(
    store: FakeStore, world: AssigneesWorld, validators: AggregateValidators | None = None
) -> AsyncIterator[Session]:
    """A session of the toy tenant, guarded by the world's workflows and, if given, the validators."""
    listings = Listings(VIEW)
    guards = WriteGuards(
        toy_mapper(),
        generated_models(*MODULES),
        listings,
        world.workflows,
        validators=validators,
    )
    async with fake_session(
        store,
        tenant_iri=TENANT,
        principal=Principal(id=ADA),
        listings=listings,
        guards=guards,
        dependent_records=combined(),
    ) as session:
        yield session


def book(iri: str, assignees: frozenset[str] = frozenset(), label: str = "Dune"):
    return dune(iri).model_copy(update={"assigned_to": sorted(assignees) or None, "label": label})


async def seeded(
    world: AssigneesWorld,
    session: Session,
    *iris: str,
    labels: dict[str, str] | None = None,
) -> None:
    """Each book of ``iris`` stored and assigned to P1 and P2, through ``assign``."""
    librarian = assigner(world, session, LIBRARIAN)
    for iri in iris:
        await add(session, book(iri, label=(labels or {}).get(iri, "Dune")))
        await librarian.assign(iri, [P1, P2], if_version=await version_of(session, iri))


def releaser(
    world: AssigneesWorld,
    session: Session,
    access: CallerAccess = LOST_P1,
    workflows: Workflows | None = None,
) -> Assignments:
    return Assignments(
        session,
        view=VIEW,
        policy=AccessPolicy.from_rules(world.rules),
        mapper=toy_mapper(),
        caller=caller(principal=ADA),
        access=access,
        workflows=workflows or world.workflows,
    )


def edits(store: FakeStore, world: AssigneesWorld, iri: str) -> Callable[[], Any]:
    """Another writer's change of ``iri`` (its label; the assignees stay), for a hook to run."""

    async def edit() -> None:
        async with tenant(store, world) as other:
            await replace(other, book(iri, TWO, label="Edited"))

    return edit


def warned(caplog: pytest.LogCaptureFixture) -> list[logging.LogRecord]:
    return [r for r in caplog.records if r.__dict__.get(STEP) == "release-assignees"]


def release_span(spans: Callable[[], Sequence[Any]]) -> Any:
    found = [s for s in spans() if s.name == RELEASE_SPAN]
    assert len(found) == 1, f"one {RELEASE_SPAN} span, found {len(found)}"
    return found[0]


def refusing(error: Exception) -> tuple[AggregateValidators, list[bool]]:
    """Validators that refuse a book labelled REFUSED with ``error`` once the returned switch holds an item."""
    on: list[bool] = []

    def rule(old: Any, new: Any, who: Any, reader: AggregateReader) -> None:
        if on and new.label == REFUSED:
            raise error

    return AggregateValidators(VIEW, {"Book": [rule]}, TOY_SCHEMA.parent), on


def a_validation_error() -> ValidationError:
    return ValidationError.from_exception_data("Book", [])


# -- T2: a conflict is retried once ------------------------------------------------------------------

# (id, conflicts met, who is still assigned afterwards, warnings)
CONFLICTS = [
    ("once-then-stored", 1, frozenset({P2}), 0),
    ("twice-then-left", 2, TWO, 1),
]


@pytest.mark.spec(
    "rp-workflow", "Losing read access releases an assignment", "a root that keeps conflicting"
)
@pytest.mark.parametrize(
    ("conflicts", "left", "warnings"), [c[1:] for c in CONFLICTS], ids=[c[0] for c in CONFLICTS]
)
async def test_a_conflict_is_retried_once_and_a_second_one_leaves_the_root(
    store, world, caplog, conflicts, left, warnings
):  # T2
    async with tenant(store, world) as session:
        await seeded(world, session, B1, B2)
        for nth in range(1, conflicts + 1):
            store.after_read(B1, edits(store, world, B1), nth=nth)

        with caplog.at_level(logging.WARNING):
            await releaser(world, session).release_unreadable()

        assert await assignees_of(session, B1) == left, "who is assigned after the release"
        assert await assignees_of(session, B2) == frozenset({P2}), "the next root is released"
        records = warned(caplog)
        assert len(records) == warnings, "the warnings of the release"
        assert [r.__dict__.get("rp.resource") for r in records] == [B1] * warnings, (
            "the root left is named"
        )
        assert all(
            r.__dict__.get("error.type") == "rdf_persistence.core.domain.exceptions.Conflict"
            for r in records
        ), "the warning says why"
        assert all(r.exc_info is None for r in records), "no traceback on the record of one root"


async def test_a_retry_that_finds_nothing_to_release_stores_no_record_and_warns_nothing(
    store, world, caplog
):  # error matrix: two grant changes release the same root at once
    async with tenant(store, world) as session:
        await seeded(world, session, B1)
        rival = releaser(world, session)
        before = len(await rival.assignments(B1))

        async def the_other_release() -> None:
            async with tenant(store, world) as other:
                await releaser(world, other).release_unreadable()

        store.after_read(B1, the_other_release)

        with caplog.at_level(logging.WARNING):
            await rival.release_unreadable()

        assert await assignees_of(session, B1) == frozenset({P2}), "released once"
        assert len(await rival.assignments(B1)) == before + 1, "one record, the other release's"
        assert warned(caplog) == [], "no WARNING for a race that was won by the other"


# -- T3: what leaves a root, what skips it, what stops the release -----------------------------------


@pytest.mark.spec(
    "rp-workflow",
    "Losing read access releases an assignment",
    "the store goes away during the release",
)
async def test_a_store_that_is_gone_aborts_the_release_and_marks_the_span(
    store, world, spans, caplog
):  # T3
    async with tenant(store, world) as session:
        await seeded(world, session, B1, B2)
        gone = DatabaseGone("the database is gone")

        async def fail_the_next_query() -> None:
            store.on("query", gone)

        store.after_read(B1, fail_the_next_query)

        with pytest.raises(DatabaseGone), caplog.at_level(logging.WARNING):
            await releaser(world, session).release_unreadable()

        assert await assignees_of(session, B2) == TWO, "the root after the abort is untouched"
        assert warned(caplog) == [], "an abort is not a root left"
        span = release_span(spans)
        assert span.status.status_code == StatusCode.ERROR, "the span ends in error"
        assert (
            span.attributes["error.type"] == "rdf_persistence.core.domain.exceptions.DatabaseGone"
        )


async def test_a_root_deleted_after_the_scan_is_skipped(store, world, spans, caplog):  # T3
    async with tenant(store, world) as session:
        await seeded(world, session, B1, B2)

        async def delete() -> None:
            async with tenant(store, world) as other:
                await other.remove(B1, await version_of(other, B1))

        store.after_read(B1, delete)

        with caplog.at_level(logging.WARNING):
            await releaser(world, session).release_unreadable()

        assert await assignees_of(session, B2) == frozenset({P2}), "the next root is released"
        assert warned(caplog) == [], "a deleted root is no refusal"
        assert release_span(spans).status.status_code != StatusCode.ERROR, "no error on the span"


# (id, the error a consumer's validator raises on the refused root)
REFUSALS = [
    ("invalid-body", InvalidBody("this book may not be stored")),
    ("pydantic-validation-error", a_validation_error()),
    ("rule-refusal", RuleRefusal(object())),
]

# (id, the error the store's write raises; the validators wrap every error but InvalidBody, so these
# arise below them)
STORE_REFUSALS = [
    ("forbidden", Forbidden("this book may not be changed")),
    ("invalid-iri", InvalidIri("not an IRI of this tenant")),
    ("stored-data-invalid", StoredDataInvalid("the stored book cannot be decoded")),
]

# (id, an error outside D-4's table: no refusal of one root, so it stops the release)
NOT_REFUSALS = [
    ("store-unavailable", StoreUnavailable("the store cannot be reached")),
    ("runtime-error", RuntimeError("a bug")),
]


@pytest.mark.spec(
    "rp-observability", "The toolkit's own work is traced", "a release that leaves an aggregate"
)
@pytest.mark.parametrize("error", [r[1] for r in REFUSALS], ids=[r[0] for r in REFUSALS])
async def test_a_root_the_validator_refuses_is_left_and_the_next_is_released(
    store, world, spans, caplog, error
):  # T3
    validators, armed = refusing(error)
    async with tenant(store, world, validators) as session:
        await seeded(world, session, B1, B2, labels={B1: REFUSED})
        armed.append(True)

        with caplog.at_level(logging.WARNING):
            await releaser(world, session).release_unreadable()

        assert await assignees_of(session, B1) == TWO, "the refused root stays as it was"
        assert await assignees_of(session, B2) == frozenset({P2}), "the next root is released"
        records = warned(caplog)
        assert [r.__dict__.get("rp.resource") for r in records] == [B1], "the root is named"
        spelling = f"{type(error).__module__}.{type(error).__qualname__}"
        assert records[0].__dict__.get("error.type") == spelling, "with the error's type"
        assert records[0].exc_info is None, "and no traceback"
        span = release_span(spans)
        assert span.status.status_code == StatusCode.ERROR, "the span ends in error"
        assert span.attributes["error.type"] == spelling, "named for the first root left"


@pytest.mark.parametrize(
    "error", [r[1] for r in STORE_REFUSALS], ids=[r[0] for r in STORE_REFUSALS]
)
async def test_a_root_the_store_refuses_is_left_and_the_next_is_released(
    store, world, spans, caplog, error
):  # T3
    async with tenant(store, world) as session:
        await seeded(world, session, B1, B2)

        async def refuse_the_next_write() -> None:
            store.on("update", error)

        store.after_read(B1, refuse_the_next_write)

        with caplog.at_level(logging.WARNING):
            await releaser(world, session).release_unreadable()

        assert await assignees_of(session, B1) == TWO, "the refused root stays as it was"
        assert await assignees_of(session, B2) == frozenset({P2}), "the next root is released"
        records = warned(caplog)
        assert [r.__dict__.get("rp.resource") for r in records] == [B1], "the root is named"
        spelling = f"{type(error).__module__}.{type(error).__qualname__}"
        assert records[0].__dict__.get("error.type") == spelling, "with the error's type"
        assert records[0].exc_info is None, "and no traceback"
        span = release_span(spans)
        assert span.status.status_code == StatusCode.ERROR, "the span ends in error"
        assert span.attributes["error.type"] == spelling, "named for the first root left"


@pytest.mark.parametrize("error", [r[1] for r in NOT_REFUSALS], ids=[r[0] for r in NOT_REFUSALS])
async def test_an_error_outside_the_refusals_stops_the_release_and_leaves_no_warning(
    store, world, spans, caplog, error
):  # T3, D-4: only the table's errors leave a root; the rest propagates
    validators, armed = refusing(error)
    async with tenant(store, world, validators) as session:
        await seeded(world, session, B1, B2, labels={B1: REFUSED})
        armed.append(True)

        with pytest.raises(type(error)), caplog.at_level(logging.WARNING):
            await releaser(world, session).release_unreadable()

        assert await assignees_of(session, B2) == TWO, "the root after the stop is untouched"
        assert warned(caplog) == [], "a stop is not a root left"
        span = release_span(spans)
        assert span.status.status_code == StatusCode.ERROR, "the span ends in error"
        assert (
            span.attributes["error.type"] == f"{type(error).__module__}.{type(error).__qualname__}"
        )


FIRST, SECOND = "Alpha", "Beta"
SECRET = "SECRET-TENANT-DATA"


def refusing_by_label() -> tuple[AggregateValidators, list[bool]]:
    """Validators that refuse FIRST with an ``InvalidBody`` and SECOND with a ``ValidationError``."""
    on: list[bool] = []

    def rule(old: Any, new: Any, who: Any, reader: AggregateReader) -> None:
        if on and new.label == FIRST:
            raise InvalidBody(f"the book {SECRET} may not be stored")
        if on and new.label == SECOND:
            raise a_validation_error()

    return AggregateValidators(VIEW, {"Book": [rule]}, TOY_SCHEMA.parent), on


@pytest.mark.spec("rp-observability", "The toolkit's own work is traced", confidence="medium")
async def test_two_refused_roots_are_both_left_and_the_span_names_the_first(
    store, world, spans, caplog
):  # T3, D-5: every root left is warned, the span's error.type is the first one's
    validators, armed = refusing_by_label()
    async with tenant(store, world, validators) as session:
        await seeded(world, session, B1, B2, labels={B1: FIRST, B2: SECOND})
        armed.append(True)

        with caplog.at_level(logging.WARNING):
            await releaser(world, session).release_unreadable()

        assert await assignees_of(session, B1) == TWO, "the first stays as it was"
        assert await assignees_of(session, B2) == TWO, "the second stays as it was"
        records = warned(caplog)
        assert [r.__dict__.get("rp.resource") for r in records] == [B1, B2], "both are named"
        span = release_span(spans)
        assert span.status.status_code == StatusCode.ERROR, "the span ends in error"
        assert span.attributes["error.type"] == (
            "rdf_persistence.core.domain.exceptions.InvalidBody"
        ), "named for the first root left, not the last"


@pytest.mark.spec(
    "rp-observability", "Log records carry a constant message and conventional attributes"
)
async def test_the_warning_has_no_traceback_and_no_tenant_data(store, world, spans, caplog):
    # rp-observability: a validator's text can quote tenant data; neither log nor span may carry it
    validators, armed = refusing_by_label()
    async with tenant(store, world, validators) as session:
        await seeded(world, session, B1, labels={B1: FIRST})
        armed.append(True)

        with caplog.at_level(logging.WARNING):
            await releaser(world, session).release_unreadable()

        [record] = warned(caplog)
        assert record.exc_info is None, "no exc_info"
        assert record.exc_text is None, "no rendered traceback"
        assert record.levelno == logging.WARNING, "a WARNING"
        assert SECRET not in record.getMessage(), "the message is constant"
        assert not any(SECRET in str(value) for value in record.__dict__.values()), (
            "no field of the record carries the error's text"
        )
        span = release_span(spans)
        assert SECRET not in str(dict(span.attributes or {})), "nor an attribute of the span"
        assert SECRET not in str([dict(e.attributes or {}) for e in span.events]), "nor its events"


async def test_a_key_conflict_leaves_the_root_without_a_retry(store, world, caplog):  # T3
    async with tenant(store, world) as session:
        await seeded(world, session, B1, B2)

        async def refuse_the_next_write() -> None:
            store.on("update", KeyConflict("a key is held", iris=(B1,), keys=("isbn",)))

        store.after_read(B1, refuse_the_next_write)

        with caplog.at_level(logging.WARNING):
            await releaser(world, session).release_unreadable()

        assert await assignees_of(session, B1) == TWO, "a retry would have stored it"
        assert await assignees_of(session, B2) == frozenset({P2}), "the next root is released"
        assert [r.__dict__.get("rp.resource") for r in warned(caplog)] == [B1], "the root is named"


@pytest.mark.spec(
    "rp-observability", "The toolkit's own work is traced", "a release that leaves nothing"
)
async def test_a_clean_release_leaves_a_span_with_no_error(store, world, spans):  # T3
    async with tenant(store, world) as session:
        await seeded(world, session, B1)

        await releaser(world, session).release_unreadable()

        span = release_span(spans)
        assert span.status.status_code != StatusCode.ERROR, "no error on the span"
        assert "error.type" not in span.attributes, "and no error type"
        assert span.attributes["rp.tenant.id"] == TENANT, "the span names the tenant"


# -- T4, T5 ------------------------------------------------------------------------------------------


@pytest.mark.spec(
    "rp-workflow", "Losing read access releases an assignment", "a workflow no longer assignable"
)
async def test_a_workflow_no_longer_assignable_still_has_its_assignees_released(store, world):  # T4
    async with tenant(store, world) as session:
        await seeded(world, session, B1)
        no_longer = Workflows([REVIEW], VIEW, world.rules)

        await releaser(world, session, workflows=no_longer).release_unreadable()

        assert await assignees_of(session, B1) == frozenset({P2}), "the assignee who lost read goes"


@pytest.mark.spec(
    "rp-workflow", "An assignee may read the aggregate", "a reader through a token role only"
)
@pytest.mark.spec(
    "rp-workflow",
    "An assignee may read the aggregate",
    "a token-role reader who took the work is released",
)
async def test_a_reader_by_a_token_role_alone_is_refused_when_added_and_released_when_held(
    store, world
):  # T5
    async with tenant(store, world) as session:
        await add(session, book(B1))
        librarian = assigner(world, session, LIBRARIAN)
        with pytest.raises(InvalidBody, match="may not read"):
            await librarian.assign(B1, [NOBODY], if_version=await version_of(session, B1))

        # ``assign`` cannot make this state: the one allowed seeding that is not an assignment
        await replace(session, book(B1, frozenset({NOBODY})), allowing=frozenset({NOBODY}))
        assert await assignees_of(session, B1) == frozenset({NOBODY}), "the scene holds him"

        await releaser(world, session).release_unreadable()

        assert await assignees_of(session, B1) == frozenset(), "the release lets him go"
