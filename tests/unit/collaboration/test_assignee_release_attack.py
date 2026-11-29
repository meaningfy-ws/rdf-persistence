"""Attacks on the release of assignees (assignee-release-hardening D-2, D-4, D-5, D-6, D-12, D-13; error matrix).

The tests of ``test_assignee_release_service`` prove the retry, the refusals and the abort. These try the
edges they leave: who is kept or stripped by each way a read can be lost or kept, a second release, the
span and the WARNING under two refused roots, a root under no workflow, a retry that finds nothing, and
the kit's two early returns (a schema without ``rp_workflow``, a tenant not active).
"""

import logging
from collections.abc import AsyncIterator, Sequence
from contextlib import asynccontextmanager
from pathlib import Path
from typing import Any

import pytest
import yaml
from opentelemetry.trace import StatusCode
from rdflib import URIRef

from rdf_persistence import Action, Grant, GrantSet, InvalidBody, service_view
from rdf_persistence.access.services.generated.rp_access_services import CallerAccess
from rdf_persistence.collaboration.services.aggregate_validators import (
    AggregateReader,
    AggregateValidators,
)
from rdf_persistence.collaboration.services.assignments import Assignments
from rdf_persistence.collaboration.services.workflows import load_workflow
from rdf_persistence.core.domain.exceptions import StoreUnavailable
from rdf_persistence.core.domain.media import JSON
from rdf_persistence.schema.services import vocabulary as v
from rdf_persistence.testkit import FakeStore
from rdf_persistence.testkit.fakes import FAKE_DATABASE
from tests.scene import Scene
from tests.toy import (
    ADA,
    REVIEW_WORKFLOW,
    TOY_SCHEMA,
    ban,
    caller,
    direct,
    graph_of,
    held,
    role,
    toy_mapper,
)
from tests.toy_service import ADA as ADA_SUB
from tests.toy_service import DUNE_BODY, RITA, ToyService, principal_of
from tests.unit.collaboration.assignees_world import (
    LIBRARIAN,
    P1,
    P2,
    TWO,
    AssigneesWorld,
    assignees_of,
    assigner,
    write_world,
)
from tests.unit.collaboration.collaboration_data import VIEW, version_of
from tests.unit.collaboration.test_assignee_release_service import (
    B1,
    B2,
    LOST_P1,
    a_validation_error,
    edits,
    release_span,
    releaser,
    seeded,
    tenant,
    warned,
)


@pytest.fixture
def world(tmp_path) -> AssigneesWorld:
    return write_world(tmp_path)


@pytest.fixture
async def store() -> FakeStore:
    fake = FakeStore()
    await fake.create_dataset(FAKE_DATABASE)
    return fake


SECRET = "SECRET-TENANT-DATA"
NONE: frozenset[str] = frozenset()
ONLY_P2 = frozenset({P2})
ONLY_P1 = frozenset({P1})


def readers(*who: str) -> list[Any]:
    return [role("reader", who=w) for w in who]


# -- D-2, T5: who is kept and who is stripped, by each way a read is lost or kept -------------------------

# (id, the access record after the grants changed, who stays on B1, who stays on B2)
# P1 and P2 are assigned to both books; the librarian ADA holds the tenant in every row.
ACCESS = [
    ("nobody-lost-anything", held(role("librarian"), *readers(P1, P2)), TWO, TWO),
    ("p1-lost-every-grant", LOST_P1, ONLY_P2, ONLY_P2),
    (
        "p1-prohibited-on-one-aggregate",
        held(role("librarian"), *readers(P1, P2), bans=[ban(Action.READ, graph_of(B1), who=P1)]),
        ONLY_P2,
        TWO,
    ),
    (
        "p1-prohibited-on-the-tenant",
        held(role("librarian"), *readers(P1, P2), bans=[ban(Action.READ, who=P1)]),
        ONLY_P2,
        ONLY_P2,
    ),
    (
        "p1-keeps-a-grant-on-the-aggregate-itself",
        held(role("librarian"), direct(Action.READ, graph_of(B1), who=P1), *readers(P2)),
        TWO,
        ONLY_P2,
    ),
    (
        "p1-inherits-a-role-from-the-tenant",
        held(role("librarian"), role("librarian", who=P1)),
        ONLY_P1,
        ONLY_P1,
    ),
    ("everyone-but-the-librarian-lost", held(role("librarian")), NONE, NONE),
]


@pytest.mark.parametrize(
    ("access", "on_b1", "on_b2"), [a[1:] for a in ACCESS], ids=[a[0] for a in ACCESS]
)
async def test_each_assignee_is_kept_or_released_by_what_the_record_says_of_his_read(
    store, world, access: CallerAccess, on_b1, on_b2
):  # probe of D-2 (the record of this object is the only test) and of the "may not read" rule
    async with tenant(store, world) as session:
        await seeded(world, session, B1, B2)

        await releaser(world, session, access).release_unreadable()

        assert await assignees_of(session, B1) == on_b1, "who stays on the first book"
        assert await assignees_of(session, B2) == on_b2, "who stays on the second book"


async def test_the_caller_who_is_assigned_and_may_read_is_kept(store, world):
    """probe of D-2: the caller of the release is no exception, and no victim, when he may read."""
    async with tenant(store, world) as session:
        await seeded(world, session, B1)
        librarian = assigner(world, session, LIBRARIAN)
        await librarian.assign(B1, [P1, P2, ADA], if_version=await version_of(session, B1))

        await releaser(world, session).release_unreadable()  # ADA is the librarian of LOST_P1

        assert await assignees_of(session, B1) == frozenset({P2, ADA}), "P1 goes, the caller stays"


async def test_the_caller_who_is_assigned_and_lost_his_read_is_released_too(store, world):
    """probe of D-2: "the caller is not checked" is about authority, not about who is released."""
    async with tenant(store, world) as session:
        await seeded(world, session, B1)
        librarian = assigner(world, session, LIBRARIAN)
        await librarian.assign(B1, [P1, P2, ADA], if_version=await version_of(session, B1))

        await releaser(world, session, held(role("reader", who=P2))).release_unreadable()

        assert await assignees_of(session, B1) == ONLY_P2, "ADA lost his read: he goes with P1"


# -- D-5, error matrix "a second release changes nothing" ------------------------------------------------


async def test_a_second_release_stores_nothing_and_adds_no_record(store, world):
    """probe of the idempotency row: no new ``Assignment``, no new version."""
    async with tenant(store, world) as session:
        await seeded(world, session, B1)
        release = releaser(world, session)
        await release.release_unreadable()
        records = await release.assignments(B1)
        version = await version_of(session, B1)

        await release.release_unreadable()

        assert await version_of(session, B1) == version, "the aggregate is not stored again"
        assert len(await release.assignments(B1)) == len(records), "no new Assignment"
        released = [r for r in records if r.released_principals]
        assert [r.released_principals for r in released] == [[P1]], "the first one named P1 alone"


# -- D-4: the span and the WARNING under two refused roots -----------------------------------------------

FIRST, SECOND = "Alpha", "Beta"


def refusing_by_label() -> tuple[AggregateValidators, list[bool]]:
    """Validators that refuse FIRST with an ``InvalidBody`` and SECOND with a ``ValidationError``."""
    on: list[bool] = []

    def rule(old: Any, new: Any, who: Any, reader: AggregateReader) -> None:
        if on and new.label == FIRST:
            raise InvalidBody(f"the book {SECRET} may not be stored")
        if on and new.label == SECOND:
            raise a_validation_error()

    return AggregateValidators(VIEW, {"Book": [rule]}, TOY_SCHEMA.parent), on


async def test_two_refused_roots_are_both_left_and_the_span_names_the_first(
    store, world, spans, caplog
):
    """probe of D-4 and D-6: every root left is warned, the span's ``error.type`` is the first one's."""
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


async def test_the_warning_has_no_traceback_and_no_tenant_data(store, world, spans, caplog):
    """probe of D-4: a validator's text can quote tenant data; neither log nor span may carry it."""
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


# -- D-12: a root under no workflow class ----------------------------------------------------------------


async def test_a_root_under_no_workflow_is_left_alone(store, world, caplog):
    """probe of D-12 (T4's other half): a release with no workflows wired finds no class to follow."""
    async with tenant(store, world) as session:
        await seeded(world, session, B1)
        version = await version_of(session, B1)
        release = Assignments(
            session,
            view=VIEW,
            rules=world.rules,
            mapper=toy_mapper(),
            caller=caller(principal=ADA),
            access=LOST_P1,
            workflows=None,
        )

        with caplog.at_level(logging.WARNING):
            await release.release_unreadable()

        assert await assignees_of(session, B1) == TWO, "nobody is released"
        assert await version_of(session, B1) == version, "nothing is stored"
        assert warned(caplog) == [], "and nothing is warned"


# -- error matrix "two grant changes release the same root at once" --------------------------------------


async def test_a_retry_that_finds_nothing_to_release_stores_no_record_and_warns_nothing(
    store, world, caplog
):
    """probe of the row "Two grant changes release the same root at once"."""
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

        assert await assignees_of(session, B1) == ONLY_P2, "released once"
        assert len(await rival.assignments(B1)) == before + 1, "one record, the other release's"
        assert warned(caplog) == [], "no WARNING for a race that was won by the other"


async def test_a_conflict_with_an_unrelated_edit_still_releases_on_the_retry(store, world, caplog):
    """probe of D-4: the retry re-reads, so another writer's edit does not lose the release."""
    async with tenant(store, world) as session:
        await seeded(world, session, B1)
        store.after_read(B1, edits(store, world, B1))

        with caplog.at_level(logging.WARNING):
            await releaser(world, session).release_unreadable()

        assert await assignees_of(session, B1) == ONLY_P2, "released on the second try"
        assert warned(caplog) == [], "no WARNING"


# -- the kit: a schema without rp_workflow, a tenant not active (D-2 steps 0 and 1) ----------------------

MIA = "mia"


def assignable_workflow(folder: Path) -> Path:
    path = folder / "assignable.workflow.yaml"
    review = load_workflow(REVIEW_WORKFLOW).model_copy(update={"assignable": True})
    path.write_text(
        yaml.safe_dump(review.model_dump(mode="json", exclude_none=True)), encoding="utf-8"
    )
    return path


@asynccontextmanager
async def scene_with(folder: Path) -> AsyncIterator[Scene]:
    toy = ToyService(workflows=(assignable_workflow(folder),))
    async with toy.app.router.lifespan_context(toy.app), toy.client() as http:
        yield await Scene.set_up(toy, http)


async def mia_holds_a_book_without_reading_it(scene: Scene) -> str:
    """A book assigned to RITA and MIA, where the grants name the librarian and RITA only."""
    made = await scene.http.post(
        f"{scene.tenant}/books", json=dict(DUNE_BODY), headers=scene.headers(ADA_SUB)
    )
    assert made.status_code == 201, made.text
    book = made.json()["id"]
    grants: Sequence[Grant] = [
        Grant(assignee=principal_of(ADA_SUB), target=scene.tenant_iri, role="librarian"),
        Grant(assignee=principal_of(RITA), target=scene.tenant_iri, role="reader"),
    ]
    current = await scene.http.get(f"{scene.tenant}/grants", headers=scene.headers(ADA_SUB))
    put = await scene.http.put(
        f"{scene.tenant}/grants",
        content=GrantSet(grants=list(grants)).model_dump_json(exclude_none=True),
        headers=scene.headers(
            ADA_SUB, **{"If-Match": current.headers["etag"], "Content-Type": JSON}
        ),
    )
    assert put.status_code == 200, put.text
    wanted = frozenset(principal_of(s) for s in (RITA, MIA))
    async with scene.service.kit.session(scene.tenant_iri, ADA_SUB) as session:
        graph, _, version = await session.get_graph(book)
        triples = [t for t in graph if t[1] != v.WORKFLOW_ASSIGNEES]
        triples += [(URIRef(book), v.WORKFLOW_ASSIGNEES, URIRef(p)) for p in sorted(wanted)]
        async with session.transaction() as transaction:
            transaction._allow_assignees(book, wanted)
            await transaction.replace_graph(book, triples, version)
    return book


def writes(scene: Scene) -> int:
    sent = scene.service.store.sent  # type: ignore[attr-defined]
    return len(sent("update")) + len(sent("put_graph"))


async def test_a_schema_without_the_workflow_module_returns_at_once(
    tmp_path, monkeypatch: pytest.MonkeyPatch
):
    """probe of the row "The schema does not import rp_workflow": a return, no error, no write."""
    async with scene_with(tmp_path) as scene:
        book = await mia_holds_a_book_without_reading_it(scene)
        kit = scene.service.kit
        written = writes(scene)
        partial = service_view(TOY_SCHEMA.parent / "partial.yaml")
        assert partial.get_class("Assignment") is None, "the view has no Assignment class"
        monkeypatch.setattr(kit, "view", partial)  # X3

        await kit.release_assignees(scene.tenant_iri, _caller())

        assert writes(scene) == written, "nothing was written"
        async with kit.session(scene.tenant_iri, ADA_SUB) as session:
            assert await assignees_of(session, book) == frozenset(
                principal_of(s) for s in (RITA, MIA)
            ), "MIA, who may not read, is still assigned"


async def test_a_tenant_that_is_not_active_releases_nothing(tmp_path):
    """probe of the row "A tenant deleting": it lets no one read, so a release would strip everyone."""
    async with scene_with(tmp_path) as scene:
        await mia_holds_a_book_without_reading_it(scene)
        kit, store = scene.service.kit, scene.service.store
        _, version = await kit.tenancy.get(scene.tenant_iri)
        store.on("drop_dataset", StoreUnavailable("the store went away"))  # type: ignore[attr-defined]
        with pytest.raises(StoreUnavailable):
            await kit.tenancy.delete(scene.tenant_iri, version)
        record, _ = await kit.tenancy.get(scene.tenant_iri)
        assert record.state == "deleting", "the tenant is set to deleting"
        written = writes(scene)

        await kit.release_assignees(scene.tenant_iri, _caller())

        assert writes(scene) == written, "nothing was written: MIA was not stripped"


def _caller() -> Any:
    return caller(principal=principal_of(ADA_SUB))
