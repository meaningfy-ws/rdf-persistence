"""The release of assignees who lose read access, through the grants route (workflow-assignees D-6, T14)."""

import logging
from collections.abc import AsyncIterator, Callable, Sequence
from contextlib import asynccontextmanager
from pathlib import Path
from typing import Any

import pytest
import yaml
from rdflib import Graph, URIRef

from rdf_persistence import Action, Conflict, Grant, GrantSet, InvalidBody, UnknownRole
from rdf_persistence.access.domain.generated.rp_access import Prohibition
from rdf_persistence.api.entrypoints import service_startup as service_module
from rdf_persistence.collaboration.domain.generated.rp_workflow import Assignment
from rdf_persistence.collaboration.services.aggregate_validators import AggregateReader
from rdf_persistence.collaboration.services.workflows import load_workflow
from rdf_persistence.core.adapters.telemetry import error_type
from rdf_persistence.core.domain.exceptions import StoreUnavailable
from rdf_persistence.core.domain.generated.rp_core import Principal
from rdf_persistence.core.domain.media import JSON
from rdf_persistence.migrations.services.generated.rp_migrations_services import (
    GrantRoles,
    Migration,
)
from rdf_persistence.schema.services import vocabulary as v
from rdf_persistence.schema.services.service_views import service_view
from rdf_persistence.testkit import FakeStore
from tests.migration_helpers import ISBN, LIB, OLD_ISBN, chain_of, rename
from tests.scene import Scene
from tests.toy import REVIEW_WORKFLOW, TOY_SCHEMA, caller, graph_of
from tests.toy_service import ADA, DUNE_BODY, RITA, TENANT_BODY, ToyService, principal_of
from tests.unit.collaboration.assignees_world import assignees_of

pytestmark = pytest.mark.spec("rp-workflow", "Losing read access releases an assignment")

MIA = "mia"
SHELF_BODY = {"label": "Shelf", "description": "A shelf.", "member_class": "Book"}
OMAR = "omar"
REFUSED_LABEL = "Refused"


def refusing_a_marked_book(armed: list[bool]) -> Callable[[Any, Any, Any, AggregateReader], None]:
    """A validator that refuses the marked book only once ``armed`` holds something: one list per scene."""

    def refuses(old: Any, new: Any, who: Any, reader: AggregateReader) -> None:
        if armed and new.label == REFUSED_LABEL:
            raise InvalidBody("this book may not be stored")

    return refuses


def assignable_workflow(folder: Path) -> Path:
    """The review workflow, assignable, written into ``folder``: the toy roles define no ``reviewer``."""
    path = folder / "assignable.workflow.yaml"
    review = load_workflow(REVIEW_WORKFLOW).model_copy(update={"assignable": True})
    path.write_text(
        yaml.safe_dump(review.model_dump(mode="json", exclude_none=True)), encoding="utf-8"
    )
    return path


@asynccontextmanager
async def scene_with(folder: Path, *, armed: list[bool] | None = None) -> AsyncIterator[Scene]:
    """A scene over the assignable workflow; ``armed`` (a list the test fills) makes the marked book refused."""
    toy = ToyService(
        workflows=(assignable_workflow(folder),),
        aggregate_validators={"Book": [refusing_a_marked_book(armed)]} if armed is not None else {},
    )
    async with toy.app.router.lifespan_context(toy.app), toy.client() as http:
        yield await Scene.set_up(toy, http)


def reader(scene: Scene, sub: str) -> Grant:
    return Grant(assignee=principal_of(sub), target=scene.tenant_iri, role="reader")


def librarian(scene: Scene) -> Grant:
    return Grant(assignee=principal_of(ADA), target=scene.tenant_iri, role="librarian")


async def put_grants(scene: Scene, grants: Sequence[Grant], *bans: Prohibition) -> Any:
    held = await scene.http.get(f"{scene.tenant}/grants", headers=scene.headers(ADA))
    response = await scene.http.put(
        f"{scene.tenant}/grants",
        content=GrantSet(grants=list(grants), prohibitions=list(bans) or None).model_dump_json(
            exclude_none=True
        ),
        headers=scene.headers(ADA, **{"If-Match": held.headers["etag"], "Content-Type": JSON}),
    )
    scene.access_etag = response.headers.get("etag", scene.access_etag)
    return response


async def a_book(scene: Scene, label: str = "Dune") -> str:
    made = await scene.http.post(
        f"{scene.tenant}/books", json={**DUNE_BODY, "label": label}, headers=scene.headers(ADA)
    )
    assert made.status_code == 201, made.text
    return made.json()["id"]


async def assigned(scene: Scene, iri: str, *subs: str, tenant_iri: str | None = None) -> None:
    """Assign ``iri`` to ``subs`` as Ada does, through ``kit.collaboration`` (the path users take)."""
    tenant = tenant_iri or scene.tenant_iri
    kit = scene.service.kit
    async with kit.session(tenant, ADA) as session:
        version = (await session.get_graph(iri))[2]
    authorised = await kit.require(
        scene.headers(ADA)["Authorization"], tenant.rsplit("/", 1)[1], Action.MODIFY
    )
    async with kit.collaboration(authorised) as collaboration:
        await collaboration.assign(iri, [principal_of(s) for s in subs], if_version=version)


async def assigned_directly(scene: Scene, iri: str, *subs: str) -> None:
    """Store ``iri`` assigned to ``subs`` as a past assignment left it, where ``assign`` cannot make the state (no workflow)."""
    wanted = frozenset(principal_of(s) for s in subs)
    async with scene.service.kit.session(scene.tenant_iri, ADA) as session:
        graph, _, version = await session.get_graph(iri)
        triples = [t for t in graph if t[1] != v.WORKFLOW_ASSIGNEES]
        triples += [(URIRef(iri), v.WORKFLOW_ASSIGNEES, URIRef(p)) for p in sorted(wanted)]
        async with session.transaction() as transaction:
            transaction._allow_assignees(iri, wanted)
            await transaction.replace_graph(iri, triples, version)


async def assignees(scene: Scene, iri: str) -> frozenset[str]:
    async with scene.service.kit.session(scene.tenant_iri, ADA) as session:
        return await assignees_of(session, iri)


async def releases(scene: Scene, iri: str, tenant_iri: str | None = None) -> list[Assignment]:
    """The assignments of ``iri`` that released someone, oldest first."""
    return [r for r in await changes(scene, iri, tenant_iri) if r.released_principals]


async def changes(scene: Scene, iri: str, tenant_iri: str | None = None) -> list[Assignment]:
    headers = scene.headers(ADA)
    authorised = await scene.service.kit.require(
        headers["Authorization"], (tenant_iri or scene.tenant_iri).rsplit("/", 1)[1], Action.READ
    )
    async with scene.service.kit.collaboration(authorised) as collaboration:
        return await collaboration.assignments(iri)


def principals(*subs: str) -> frozenset[str]:
    return frozenset(principal_of(s) for s in subs)


def kept_by_an_aggregate_grant(scene: Scene, iri: str) -> list[Any]:
    return [Grant(assignee=principal_of(MIA), target=graph_of(iri), action=Action.READ)]


# (name, who stays assigned, what the new grants and prohibitions are)
LEAVES = [
    ("a member leaves", principals(RITA), "without-mia"),
    ("nobody leaves", principals(RITA, MIA), "same"),
    ("a prohibition takes the reading", principals(RITA), "ban-mia"),
    ("access kept by an aggregate grant", principals(RITA, MIA), "aggregate-grant"),
]


@pytest.mark.spec("rp-workflow", "Losing read access releases an assignment", "a member leaves")
@pytest.mark.spec(
    "rp-workflow", "Losing read access releases an assignment", "access kept another way"
)
@pytest.mark.spec("rp-workflow", "Losing read access releases an assignment")
@pytest.mark.parametrize(("name", "stays", "change"), LEAVES, ids=[c[0] for c in LEAVES])
async def test_an_assignee_who_may_no_longer_read_is_released(
    tmp_path, name: str, stays: frozenset[str], change: str
) -> None:
    async with scene_with(tmp_path) as scene:
        book = await a_book(scene)
        everyone = [librarian(scene), reader(scene, RITA), reader(scene, MIA)]
        assert (await put_grants(scene, everyone)).status_code == 200
        await assigned(scene, book, RITA, MIA)
        bans: list[Prohibition] = []
        grants = {
            "without-mia": [librarian(scene), reader(scene, RITA)],
            "same": everyone,
            "ban-mia": everyone,
            "aggregate-grant": [
                librarian(scene),
                reader(scene, RITA),
                *kept_by_an_aggregate_grant(scene, book),
            ],
        }[change]
        if change == "ban-mia":
            bans = [
                Prohibition(assignee=principal_of(MIA), target=scene.tenant_iri, action=Action.READ)
            ]

        response = await put_grants(scene, grants, *bans)

        assert response.status_code == 200, response.text
        assert await assignees(scene, book) == stays, f"{name}: who is still assigned"
        released = principals(RITA, MIA) - stays
        records = await releases(scene, book)
        assert [set(r.released_principals or []) for r in records] == (
            [released] if released else []
        ), f"{name}: the Assignment lists who was released"
        assert [r.was_associated_with for r in records] == (
            [[principal_of(ADA)]] if released else []
        ), f"{name}: the administrator who changed the grants is the agent"


async def test_running_the_release_again_changes_nothing(tmp_path) -> None:
    async with scene_with(tmp_path) as scene:
        book = await a_book(scene)
        await put_grants(scene, [librarian(scene), reader(scene, RITA), reader(scene, MIA)])
        await assigned(scene, book, RITA, MIA)
        await put_grants(scene, [librarian(scene), reader(scene, RITA)])
        async with scene.service.kit.session(scene.tenant_iri, ADA) as session:
            before = (await session.get_graph(book))[2]
        count = len(await changes(scene, book))

        await scene.service.kit.release_assignees(
            scene.tenant_iri, caller(principal=principal_of(ADA))
        )

        async with scene.service.kit.session(scene.tenant_iri, ADA) as session:
            assert (await session.get_graph(book))[2] == before, (
                "the aggregate was not stored again"
            )
        assert len(await changes(scene, book)) == count, "no new Assignment"


@pytest.mark.spec("rp-access", "Access is checked below every surface", "system reach")
async def test_the_release_is_a_system_act_and_its_trace_says_so(
    tmp_path, spans: Callable[[], tuple[Any, ...]]
) -> None:
    async with scene_with(tmp_path) as scene:
        setup = len(spans())  # the scene's own requests opened sessions of caller reach
        await scene.service.kit.release_assignees(
            scene.tenant_iri, caller(principal=principal_of(ADA))
        )

        reaches = {
            s.attributes["rp.access.reach"]
            for s in spans()[setup:]
            if "rp.access.reach" in s.attributes
        }
        assert reaches == {"system"}, "the release opens a session of system reach, no caller's"


async def test_a_failing_release_still_answers_200_with_the_new_grants(
    tmp_path, monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture
) -> None:
    async with scene_with(tmp_path) as scene:

        async def broken(tenant: str, caller: Any) -> None:
            raise RuntimeError("the store went away")

        monkeypatch.setattr(scene.service.kit, "release_assignees", broken)  # X3
        with caplog.at_level(logging.ERROR):
            response = await put_grants(scene, [librarian(scene)])
        assert response.status_code == 200, response.text
        held = await scene.http.get(f"{scene.tenant}/grants", headers=scene.headers(ADA))
        assert [g.assignee for g in GrantSet.model_validate(held.json()).grants or []] == [
            principal_of(ADA)
        ], "the grants changed"
        steps = [r.__dict__.get("rp.step") for r in caplog.records]
        assert steps == ["release-assignees-after-grants"], "one record says the release failed"
        assert caplog.records[0].levelno == logging.ERROR, "at ERROR"
        assert caplog.records[0].exc_info is not None, "with the error's traceback"


async def test_a_root_the_validator_refuses_does_not_stop_the_others(
    tmp_path, caplog: pytest.LogCaptureFixture
) -> None:
    armed: list[bool] = []  # the validator refuses only once the test has set the world up
    async with scene_with(tmp_path, armed=armed) as scene:
        refused, fine = await a_book(scene, REFUSED_LABEL), await a_book(scene, "Fine")
        everyone = [librarian(scene), reader(scene, RITA), reader(scene, MIA)]
        await put_grants(scene, everyone)
        for iri in (refused, fine):
            await assigned(scene, iri, RITA, MIA)
        armed.append(True)

        with caplog.at_level(logging.WARNING):
            response = await put_grants(scene, [librarian(scene), reader(scene, RITA)])

        assert response.status_code == 200, response.text
        assert await assignees(scene, fine) == principals(RITA), "the other root was released"
        assert await assignees(scene, refused) == principals(RITA, MIA), "the refused root stays"
        warned = [r for r in caplog.records if r.__dict__.get("rp.step") == "release-assignees"]
        assert [r.__dict__.get("rp.resource") for r in warned] == [refused], "the root is named"


async def test_a_root_of_no_workflow_class_is_left_alone(tmp_path) -> None:
    async with scene_with(tmp_path) as scene:
        made = await scene.http.post(
            f"{scene.tenant}/shelves", json=SHELF_BODY, headers=scene.headers(ADA)
        )
        shelf = made.json()["id"]
        await put_grants(scene, [librarian(scene), reader(scene, RITA), reader(scene, MIA)])
        await assigned_directly(scene, shelf, RITA, MIA)  # assign refuses a root under no workflow

        response = await put_grants(scene, [librarian(scene), reader(scene, RITA)])

        assert response.status_code == 200, response.text
        assert await assignees(scene, shelf) == principals(RITA, MIA), "no workflow, no release"


# --- the kit's own entry points: set_grants (T6), the start-up release (T9), assign's readers (T10) ---


def ada() -> Principal:
    return Principal(id=principal_of(ADA))


def everyone_in(tenant_iri: str, *, without: str | None = None) -> GrantSet:
    """Ada a librarian, Rita and Mia readers of ``tenant_iri`` (``without`` leaves one reader out)."""
    grants = [Grant(assignee=principal_of(ADA), target=tenant_iri, role="librarian")]
    grants += [
        Grant(assignee=principal_of(sub), target=tenant_iri, role="reader")
        for sub in (RITA, MIA)
        if sub != without
    ]
    return GrantSet(grants=grants)


async def version_of(scene: Scene, tenant_iri: str | None = None) -> str:
    return (await scene.service.kit.tenancy.records.get(tenant_iri or scene.tenant_iri))[1]


def writes(scene: Scene) -> int:
    store = scene.service.store
    return len(store.sent("update")) + len(store.sent("put_graph"))  # type: ignore[attr-defined]


async def a_book_held_by_rita_and_mia(scene: Scene) -> str:
    """A book of the scene's tenant assigned to Rita and Mia, both of whom may read the tenant."""
    book = await a_book(scene)
    kit = scene.service.kit
    await kit.set_grants(
        scene.tenant_iri, everyone_in(scene.tenant_iri), await version_of(scene), ada()
    )
    await assigned(scene, book, RITA, MIA)
    return book


@pytest.mark.spec(
    "rp-workflow",
    "Losing read access releases an assignment",
    "a member removed by the application's own code",
)
async def test_the_kit_releases_after_it_sets_the_grants(tmp_path) -> None:
    async with scene_with(tmp_path) as scene:
        book = await a_book_held_by_rita_and_mia(scene)
        kit = scene.service.kit

        version = await kit.set_grants(
            scene.tenant_iri,
            everyone_in(scene.tenant_iri, without=MIA),
            await version_of(scene),
            ada(),
        )

        assert version == await version_of(scene), "it answers the version of the stored grants"
        assert await assignees(scene, book) == principals(RITA), "Mia was released"
        released = await releases(scene, book)
        assert [set(r.released_principals or []) for r in released] == [{principal_of(MIA)}], (
            "one assignment lists her"
        )
        assert released[0].was_associated_with == [principal_of(ADA)], "the principal is the agent"


# (name, the refused change, the error)
REFUSALS = [
    ("a role the schema does not define", "unknown-role", UnknownRole),
    ("a version that is no longer current", "stale", Conflict),
]


@pytest.mark.parametrize(("name", "fault", "error"), REFUSALS, ids=[r[0] for r in REFUSALS])
async def test_a_refused_change_of_grants_propagates_and_releases_nothing(
    tmp_path, name: str, fault: str, error: type[Exception]
) -> None:
    async with scene_with(tmp_path) as scene:
        book = await a_book_held_by_rita_and_mia(scene)
        kit = scene.service.kit
        held = await version_of(scene)
        wanted = everyone_in(scene.tenant_iri, without=MIA)
        if fault == "unknown-role":
            wanted.grants = [
                *(wanted.grants or []),
                Grant(assignee=principal_of(OMAR), target=scene.tenant_iri, role="nosuchrole"),
            ]
        else:
            await kit.tenancy.records.set_grants(
                scene.tenant_iri, everyone_in(scene.tenant_iri), held, ada()
            )  # the version `held` is now stale

        with pytest.raises(error):
            await kit.set_grants(scene.tenant_iri, wanted, held, ada())

        assert await assignees(scene, book) == principals(RITA, MIA), f"{name}: nobody released"
        assert await releases(scene, book) == [], f"{name}: no assignment records a release"


@pytest.mark.spec(
    "rp-workflow",
    "Losing read access releases an assignment",
    "the store goes away during the release",
)
async def test_a_failing_release_leaves_the_grants_and_the_kit_answers_their_version(
    tmp_path, monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture
) -> None:
    async with scene_with(tmp_path) as scene:
        kit = scene.service.kit

        async def broken(tenant: str, caller: Any) -> None:
            raise RuntimeError("the store went away")

        monkeypatch.setattr(kit, "release_assignees", broken)  # X3
        with caplog.at_level(logging.ERROR):
            version = await kit.set_grants(
                scene.tenant_iri, everyone_in(scene.tenant_iri), await version_of(scene), ada()
            )

        assert version == await version_of(scene), (
            "the grants are stored and their version answered"
        )
        assert [r.levelno for r in caplog.records] == [logging.ERROR], "one ERROR record"
        record = caplog.records[0]
        assert record.__dict__.get("rp.step") == "release-assignees-after-grants", "the step"
        assert record.__dict__.get("rp.tenant.id") == scene.tenant_iri, "the tenant"
        assert record.__dict__.get("error.type") == "builtins.RuntimeError", "the error type"
        assert record.exc_info is not None, "with the error's traceback"


async def a_deleting_tenant(scene: Scene) -> str:
    """Start deleting the scene's tenant with a store that cannot drop it: the record stays ``deleting``."""
    kit = scene.service.kit
    scene.service.store.on("drop_dataset", StoreUnavailable("the store went away"))  # type: ignore[attr-defined]
    with pytest.raises(StoreUnavailable):
        await kit.tenancy.delete(scene.tenant_iri, await version_of(scene))
    record, _ = await kit.tenancy.records.get(scene.tenant_iri)
    assert record.state == "deleting", "the tenant is left deleting"
    return scene.tenant_iri


async def test_a_deleting_tenant_is_left_alone(tmp_path) -> None:
    async with scene_with(tmp_path) as scene:
        await a_book_held_by_rita_and_mia(scene)
        await kit_set_without_release(scene)
        await a_deleting_tenant(scene)
        written = writes(scene)

        await scene.service.kit.release_assignees(
            scene.tenant_iri, caller(principal=principal_of(ADA))
        )

        assert writes(scene) == written, "a tenant that lets no one read is not stripped"


async def kit_set_without_release(scene: Scene) -> None:
    """Drop Mia's grant straight in the tenancy, as a migration does: her assignment stays."""
    await scene.service.kit.tenancy.records.set_grants(
        scene.tenant_iri,
        everyone_in(scene.tenant_iri, without=MIA),
        await version_of(scene),
        ada(),
    )


async def test_a_schema_without_the_workflow_module_logs_nothing_and_releases_nothing(
    tmp_path, monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture
) -> None:
    async with scene_with(tmp_path) as scene:
        book = await a_book_held_by_rita_and_mia(scene)
        kit = scene.service.kit
        partial = service_view(TOY_SCHEMA.parent / "partial.yaml")
        assert partial.get_class("Assignment") is None, "the view has no Assignment class"
        monkeypatch.setattr(kit, "view", partial)  # X3

        with caplog.at_level(logging.ERROR):
            await kit.set_grants(
                scene.tenant_iri,
                everyone_in(scene.tenant_iri, without=MIA),
                await version_of(scene),
                ada(),
            )
            written = writes(scene)  # the grants are stored: only the release could add more
            await kit.release_assignees(scene.tenant_iri, caller(principal=principal_of(ADA)))

        assert caplog.records == [], "no ERROR record: there is nothing to release"
        assert writes(scene) == written, "no aggregate stored"
        assert await assignees(scene, book) == principals(RITA, MIA), "Mia is still assigned"


async def a_stale_tenant(scene: Scene) -> tuple[str, str]:
    """A new tenant whose book is assigned to Rita and Mia although Mia no longer may read it: what a dropped role leaves."""
    kit = scene.service.kit
    made = await scene.http.post("/libraries", json=TENANT_BODY, headers=scene.headers(ADA))
    assert made.status_code == 201, made.text
    tenant_iri, path = made.json()["id"], made.headers["location"]
    book = await scene.http.post(f"{path}/books", json=DUNE_BODY, headers=scene.headers(ADA))
    assert book.status_code == 201, book.text
    book_iri = book.json()["id"]
    await kit.set_grants(
        tenant_iri, everyone_in(tenant_iri), await version_of(scene, tenant_iri), ada()
    )
    await assigned(scene, book_iri, RITA, MIA, tenant_iri=tenant_iri)
    await kit.tenancy.records.set_grants(
        tenant_iri,
        everyone_in(tenant_iri, without=MIA),
        await version_of(scene, tenant_iri),
        ada(),
    )  # straight in the tenancy: no release
    return tenant_iri, book_iri


async def assignees_in(scene: Scene, tenant_iri: str, iri: str) -> frozenset[str]:
    async with scene.service.kit.session(tenant_iri, ADA) as session:
        return await assignees_of(session, iri)


def spying_on_release(
    scene: Scene, monkeypatch: pytest.MonkeyPatch, failing: frozenset[str] = frozenset()
) -> list[str]:
    """Replace ``kit.release_assignees`` by a pass-through that lists the tenants it is called for and fails for ``failing``."""
    kit = scene.service.kit
    original = kit.release_assignees
    called: list[str] = []

    async def spy(tenant: str, who: Any) -> None:
        called.append(tenant)
        if tenant in failing:
            raise RuntimeError("the store went away")
        await original(tenant, who)

    monkeypatch.setattr(kit, "release_assignees", spy)  # X3 for the failing tenants, X2 otherwise
    return called


async def test_the_start_up_release_skips_a_deleting_and_a_set_aside_tenant(
    tmp_path, monkeypatch: pytest.MonkeyPatch
) -> None:
    async with scene_with(tmp_path) as scene:
        kit = scene.service.kit
        active, active_book = await a_stale_tenant(scene)
        behind, _ = await a_stale_tenant(scene)
        deleting = await a_deleting_tenant(scene)
        kit.tenancy.set_aside([behind])
        called = spying_on_release(scene, monkeypatch)

        await kit.release_assignees_everywhere()

        assert called == [active], "only the active tenant not set aside, the others skipped"
        assert await assignees_in(scene, active, active_book) == principals(RITA), "Mia released"
        released = await releases(scene, active_book, active)
        assert [r.was_associated_with for r in released] == [[kit.tenancy.toolkit.id]], (
            "the toolkit is the agent"
        )
        assert deleting not in called, "the deleting tenant was not visited"


async def test_the_start_up_release_goes_on_after_a_tenant_fails_and_never_raises(
    tmp_path, monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture
) -> None:
    async with scene_with(tmp_path) as scene:
        kit = scene.service.kit
        others = [await a_stale_tenant(scene) for _ in range(2)]
        tenants = sorted([scene.tenant_iri, *(t for t, _ in others)])
        called = spying_on_release(scene, monkeypatch, failing=frozenset(tenants[:1]))

        with caplog.at_level(logging.ERROR):
            await kit.release_assignees_everywhere()

        assert called == tenants, "every tenant was tried, in IRI order"
        failed = [
            r
            for r in caplog.records
            if r.__dict__.get("rp.step") == "release-assignees-at-start-up"
        ]
        assert [r.__dict__.get("rp.tenant.id") for r in failed] == tenants[:1], "the failing one"
        assert failed[0].levelno == logging.ERROR, "at ERROR"
        assert failed[0].exc_info is not None, "with the error's traceback"
        for tenant, book in others:
            expected = principals(RITA, MIA) if tenant == tenants[0] else principals(RITA)
            assert await assignees_in(scene, tenant, book) == expected, (
                "the tenants after the failing one were released; the failing one was not"
            )


async def test_the_start_up_release_never_raises_when_the_tenants_cannot_be_listed(
    tmp_path, caplog: pytest.LogCaptureFixture
) -> None:
    async with scene_with(tmp_path) as scene:
        kit = scene.service.kit
        await a_book_held_by_rita_and_mia(scene)
        await kit_set_without_release(scene)
        written = writes(scene)
        scene.service.store.on("query", StoreUnavailable("the store went away"))  # type: ignore[attr-defined]

        with caplog.at_level(logging.ERROR):
            await kit.release_assignees_everywhere()

        assert [r.__dict__.get("rp.step") for r in caplog.records] == [
            "release-assignees-at-start-up"
        ], "one record says the release failed"
        record = caplog.records[0]
        assert record.levelno == logging.ERROR, "at ERROR"
        assert record.exc_info is not None, "with the error's traceback"
        assert record.__dict__.get("error.type") == error_type(StoreUnavailable("")), "the type"
        assert "rp.tenant.id" not in record.__dict__, "no tenant: none was reached"
        assert writes(scene) == written, "nothing was released"


@pytest.mark.spec(
    "rp-workflow", "Losing read access releases an assignment", "a role dropped by a migration"
)
@pytest.mark.parametrize("regranted", [True, False], ids=["a role was dropped", "none was"])
async def test_the_lifespan_releases_everywhere_only_when_a_migration_regranted(
    tmp_path, monkeypatch: pytest.MonkeyPatch, regranted: bool
) -> None:
    toy = ToyService(workflows=(assignable_workflow(tmp_path),))
    calls: list[str] = []
    original = toy.kit.release_assignees_everywhere

    async def spy() -> None:
        calls.append("everywhere")
        await original()

    async def migrated(*_: Any) -> bool:
        return regranted

    monkeypatch.setattr(toy.kit, "release_assignees_everywhere", spy)  # X2
    monkeypatch.setattr(service_module, "migrate_shared", migrated)  # X3

    async with toy.app.router.lifespan_context(toy.app):
        pass

    assert calls == (["everywhere"] if regranted else []), "called once, and only then"


class OrderedStore(FakeStore):
    """A fake store that keeps one ordered list of the writes it was sent: ``(kind, database, text)``."""

    def __init__(self) -> None:
        super().__init__()
        self.writes: list[tuple[str, str, str]] = []

    async def update(self, dataset: str, sparql: str) -> None:
        self.writes.append(("update", dataset, sparql))
        await super().update(dataset, sparql)

    async def put_graph(self, dataset: str, graph_iri: URIRef, graph: Graph) -> None:
        self.writes.append(("put_graph", dataset, str(graph_iri)))
        await super().put_graph(dataset, graph_iri, graph)


async def restamp_library(toy: ToyService, database: str, version: str) -> None:
    """Replace the library stamp of ``database`` with ``version``, as the release before a migration left it."""
    graph = toy.kit.tenancy.stamps_graph
    await toy.store.update(database, f"DELETE WHERE {{ GRAPH <{graph}> {{ <{LIB}> ?p ?o }} }}")
    await toy.store.update(
        database,
        f'INSERT DATA {{ GRAPH <{graph}> {{ <{LIB}> <{v.DATA_SCHEMA_VERSION}> "{version}" }} }}',
    )


@pytest.mark.spec(
    "rp-workflow", "Losing read access releases an assignment", "a role dropped by a migration"
)
async def test_a_role_dropped_by_a_migration_releases_the_assignee_after_the_tenants_migrate(
    tmp_path,
) -> None:
    store = OrderedStore()
    first = ToyService(store, workflows=(assignable_workflow(tmp_path),))
    async with first.app.router.lifespan_context(first.app), first.client() as http:
        scene = await Scene.set_up(first, http)
        book = await a_book(scene)
        grants = GrantSet(
            grants=[
                Grant(assignee=principal_of(who), target=scene.tenant_iri, role=role)
                for who, role in ((ADA, "librarian"), (RITA, "librarian"), (MIA, "reader"))
            ]
        )
        await first.kit.set_grants(scene.tenant_iri, grants, await version_of(scene), ada())
        await assigned(scene, book, RITA, MIA)
    tenant_database = first.kit.tenancy.database_of(scene.tenant_iri)
    for database in (first.kit.tenancy.system_database, tenant_database):
        await restamp_library(first, database, "0")  # the data waits for the 0 to 1 migration
    step = Migration(
        schema_id=LIB,
        from_version="0",
        to_version="1",
        steps=[rename(OLD_ISBN, ISBN)],
        grant_roles=GrantRoles(drop=["reader"]),
    )
    chain = tmp_path / "chain"
    chain_of(chain, LIB, step, current="1")
    store.writes.clear()

    second = ToyService(store, workflows=(assignable_workflow(tmp_path),), migrations=chain)
    async with second.app.router.lifespan_context(second.app):
        authorised = await second.kit.require(
            second.bearer(ADA)["Authorization"], scene.tenant_iri.rsplit("/", 1)[1], Action.READ
        )
        async with second.kit.session(scene.tenant_iri, ADA) as session:
            held = await assignees_of(session, book)
        async with second.kit.collaboration(authorised) as collaboration:
            records = [r for r in await collaboration.assignments(book) if r.released_principals]

    assert held == principals(RITA), "Mia, whose only grant the migration dropped, was released"
    assert [set(r.released_principals or []) for r in records] == [{principal_of(MIA)}], (
        "one Assignment lists her"
    )
    assert [r.was_associated_with for r in records] == [[second.kit.tenancy.toolkit.id]], (
        "the toolkit is the agent"
    )
    on_tenant = [
        (kind, text) for kind, database, text in store.writes if database == tenant_database
    ]
    migrated = [i for i, (_, text) in enumerate(on_tenant) if str(OLD_ISBN) in text]
    released = [i for i, (_, text) in enumerate(on_tenant) if str(v.WORKFLOW_ASSIGNEES) in text]
    assert migrated, f"the tenant was migrated: {on_tenant}"
    assert released, f"the release wrote to the tenant: {on_tenant}"
    assert max(migrated) < min(released), "the release came after the tenant's migration"


# (name, who is added, whether assign accepts)
ADDED = [
    ("a principal with a stored grant", MIA, True),
    ("a principal with none", OMAR, False),
]


@pytest.mark.spec(
    "rp-workflow",
    "An assignee may read the aggregate",
    "an outsider",
    confidence="medium",
    part=True,
)
@pytest.mark.parametrize(("name", "who", "accepted"), ADDED, ids=[a[0] for a in ADDED])
async def test_assign_through_the_kit_reads_the_stored_grants_of_the_added_principal(
    tmp_path, name: str, who: str, accepted: bool
) -> None:
    async with scene_with(tmp_path) as scene:
        book = await a_book(scene)
        await scene.service.kit.set_grants(
            scene.tenant_iri, everyone_in(scene.tenant_iri), await version_of(scene), ada()
        )

        if accepted:
            await assigned(scene, book, who)
            assert await assignees(scene, book) == principals(who), f"{name}: assigned"
        else:
            with pytest.raises(InvalidBody):
                await assigned(scene, book, who)
            assert await assignees(scene, book) == frozenset(), f"{name}: refused, none assigned"
