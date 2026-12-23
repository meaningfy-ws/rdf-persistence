"""The join answers as the member list (listing-query-cost D-4, INV-1, INV-2).

The oracle is the old path: the same requests with ``member_source`` patched to return ``members``.
Each property is a sequence of writes, one step per write path, named after what it writes; after
every step the two sides are compared. A difference is OQ-2, never a changed case.
"""

import asyncio
import json
from collections.abc import Iterator
from contextlib import contextmanager
from urllib.parse import urlencode

import httpx
import pytest
from hypothesis import HealthCheck, Phase, example, given, settings
from hypothesis import strategies as st
from rdflib import RDF, SKOS, Dataset, Literal, URIRef

from rdf_persistence.access.domain.generated.rp_access import (
    Action,
    AgentCeiling,
    PolicyDocument,
    Prohibition,
    SlotRule,
)
from rdf_persistence.access.services.policy import AccessPolicy
from rdf_persistence.access.services.policy_file import load_role_definitions
from rdf_persistence.api.entrypoints.generated.rp_api_entrypoints import GrantSet
from rdf_persistence.collaboration.services.reference_collections import ReferenceCollections
from rdf_persistence.core.domain.generated.rp_core import RegistryKind
from rdf_persistence.core.domain.media import JSON, NDJSON
from rdf_persistence.persistence.services.generated.rp_persistence_services import MemberJoin
from rdf_persistence.schema.services import vocabulary as v
from rdf_persistence.schema.services.schema import load_schema
from tests.fixtures.library.domain.generated.books import Genre
from tests.scene import Scene
from tests.toy import ROLES, TOY_SCHEMA, graph_of
from tests.toy_service import ToyService, body_of, dune_book, nesting_shelf, principal_of

pytestmark = pytest.mark.spec(
    "rp-service-api",
    "A collection filter is joined inside the listing query",
    "the join answers as the member list",
)

# held_by and not_held_by name shelves of the world, by name
HELD = (("held_by", "X"),)
LEFT_OUT = (("not_held_by", "X"),)
BOTH = (("held_by", "X"), ("not_held_by", "Y"))
EMPTY = (("held_by", "E"),)
NOT_EMPTY = (("not_held_by", "E"),)
FILTERS = (HELD, LEFT_OUT, BOTH)


@contextmanager
def member_list() -> Iterator[None]:
    """The old path: every collection filter resolves its members first."""

    async def listed(self, collection: str, *, deep: bool = False):
        return await self.members(collection, deep=deep)

    with pytest.MonkeyPatch.context() as patch:
        patch.setattr(ReferenceCollections, "member_source", listed)
        yield


@contextmanager
def counted_joins(joins: list[MemberJoin]) -> Iterator[None]:
    """Records the joins the listing took, so that a comparison cannot pass by joining nothing."""
    real = ReferenceCollections.member_source

    async def spied(self, collection: str, *, deep: bool = False):
        found = await real(self, collection, deep=deep)
        if isinstance(found, MemberJoin):
            joins.append(found)
        return found

    with pytest.MonkeyPatch.context() as patch:
        patch.setattr(ReferenceCollections, "member_source", spied)
        yield


class World:
    """A tenant with books a, b, c and shelves X (a, b, Y), Y (c) and the empty E; Dune is on none."""

    def __init__(self, scene: Scene) -> None:
        self.scene = scene
        self.iris: dict[str, str] = {}
        self.banned: set[str] = set()  # the books rita may not read
        self.joins: list[MemberJoin] = []
        self.made = 0
        self.done: list[str] = []  # the steps taken, for a failure message
        self.deleted: set[str] = set()  # IRIs a replace may no longer name

    async def set_up(self) -> "World":
        await self.add_book("a")
        await self.add_book("b", Genre.POETRY)
        await self.add_book("c")
        await self.add_shelf("Y", "c")
        await self.add_shelf("X", "a", "b", "Y")
        await self.add_shelf("E")
        return self

    # -- writes ---------------------------------------------------------------------------------

    def fresh(self) -> str:
        self.made += 1
        return f"n{self.made}"

    def url(self, path: str, name: str) -> str:
        return f"{self.scene.tenant}/{path}/{self.iris[name].rsplit('/', 1)[1]}"

    async def create(self, path: str, name: str, body: dict) -> None:
        made = await self.scene.http.post(
            f"{self.scene.tenant}/{path}", json=body, headers=self.scene.headers("ada")
        )
        assert made.status_code == 201, made.text
        self.iris[name] = made.json()["id"]

    async def add_book(self, name: str, genre: Genre = Genre.FICTION) -> None:
        book = dune_book(name).model_copy(update={"genre": genre})
        await self.create("books", name, body_of(book))

    async def add_shelf(self, name: str, *members: str) -> None:
        body = nesting_shelf(name, [self.iris[m] for m in members])
        await self.create("shelves", name, body_of(body))

    async def change(self, path: str, name: str, **slots) -> None:
        url, headers = self.url(path, name), self.scene.headers("ada")
        current = await self.scene.http.get(url, headers=headers)
        put = await self.scene.http.put(
            url,
            json={**current.json(), **slots},
            headers={**headers, "If-Match": current.headers["etag"]},
        )
        assert put.status_code == 200, put.text

    async def delete(self, path: str, name: str) -> None:
        url, headers = self.url(path, name), self.scene.headers("ada")
        current = await self.scene.http.get(url, headers=headers)
        gone = await self.scene.http.delete(
            url, headers={**headers, "If-Match": current.headers["etag"]}
        )
        assert gone.status_code == 204, gone.text
        self.deleted.add(self.iris[name])

    async def members_of(self, shelf: str) -> list[str]:
        """The stored ``has_part`` of ``shelf``; the shelf is made again if a step deleted it."""
        current = await self.scene.http.get(
            self.url("shelves", shelf), headers=self.scene.headers("ada")
        )
        if current.status_code == 404:
            await self.add_shelf(shelf, "a", "b")
            return [self.iris["a"], self.iris["b"]]
        return [m for m in current.json().get("has_part", []) if m not in self.deleted]

    async def put_on(self, shelf: str, name: str) -> None:
        members = await self.members_of(shelf)
        await self.change("shelves", shelf, has_part=[*members, self.iris[name]])

    async def database(self) -> str:
        return await self.scene.service.kit.bucket_of(self.scene.tenant_iri)

    async def dataset(self) -> Dataset:
        data = Dataset()
        exported = await self.scene.service.store.export_quads(await self.database())
        data.parse(data=exported, format="nquads")
        return data

    async def import_(self, quads: list[tuple]) -> None:
        data = Dataset()
        for s, p, o, g in quads:
            data.add((s, p, o, data.graph(g)))
        await self.scene.service.store.import_quads(
            await self.database(), data.serialize(format="nquads").encode()
        )

    def mint(self) -> str:
        iris = self.scene.service.kit.iris
        return str(iris.mint_aggregate(self.scene.tenant_iri, "book", "books"))

    async def import_book(self, name: str, iri: str = "") -> None:
        """A copy of book a under a new IRI (``iri``, or a minted one), loaded by ``import_quads``."""
        old = self.iris["a"]
        if old in self.deleted:
            await self.add_book("a")
            old = self.iris["a"]
        new = iri or self.mint()
        moved = lambda t: URIRef(str(t).replace(old, new)) if isinstance(t, URIRef) else t  # noqa: E731
        registry = URIRef(str(self.scene.service.kit.iris.registry(self.scene.tenant_iri)))
        quads = [
            (moved(s), p, moved(o), g if g == registry else URIRef(graph_of(new)))
            for s, p, o, g in (await self.dataset()).quads()
            if g == URIRef(graph_of(old)) or (g == registry and str(s).startswith(graph_of(old)))
        ]
        assert quads, "book a was found in the export"
        self.iris[name] = new
        await self.import_(quads)

    async def import_has_part(self, shelf: str, *values: URIRef | Literal) -> None:
        await self.members_of(shelf)  # exists
        iri = self.iris[shelf]
        await self.import_(
            [(URIRef(iri), v.HAS_PART, value, URIRef(graph_of(iri))) for value in values]
        )

    async def second_graph(self, book: str, name: str) -> None:
        """Give ``book`` a second typed aggregate graph, named after nothing that exists."""
        kit = self.scene.service.kit
        iri = URIRef(self.iris[book])
        other = self.mint()
        self.iris[name] = other
        data = await self.dataset()
        registry = URIRef(str(kit.iris.registry(self.scene.tenant_iri)))
        extra = URIRef(graph_of(other))
        types = [o for s, p, o, g in data.quads((iri, RDF.type, None, URIRef(graph_of(iri))))]
        kind = v.REGISTRY_KIND_IRIS[RegistryKind.AGGREGATE]
        await self.import_(
            [
                *((iri, RDF.type, kind_of, extra) for kind_of in types),
                (extra, v.REGISTRY_KIND, URIRef(str(kind)), registry),
                (extra, v.REGISTRY_OWNED_BY, iri, registry),
            ]
        )

    async def prohibit(self, *names: str) -> None:
        """Replace the Prohibitions of rita with a ``read`` ban on the graph of each of ``names``."""
        url, headers = f"{self.scene.tenant}/grants", self.scene.headers("ada")
        current = await self.scene.http.get(url, headers=headers)
        grants = GrantSet.model_validate(current.json()).grants
        bans = [
            Prohibition(
                assignee=principal_of("rita"),
                target=graph_of(self.iris[n]),
                action=Action.READ,
            )
            for n in names
        ]
        put = await self.scene.http.put(
            url,
            content=GrantSet(grants=grants, prohibitions=bans or None).model_dump_json(
                exclude_none=True
            ),
            headers={**headers, "If-Match": current.headers["etag"], "Content-Type": JSON},
        )
        assert put.status_code == 200, put.text
        self.banned = set(names)

    def hide_has_part(self) -> None:
        """Run the service under a slot rule that shows a shelf's ``has_part`` to librarians only."""
        kit = self.scene.service.kit
        document = PolicyDocument(
            roles=load_role_definitions(ROLES),
            slots=[
                SlotRule(
                    class_name="Shelf",
                    slot_name="has_part",
                    reader_roles=["librarian"],
                    modifier_roles=["librarian"],
                )
            ],
        )
        kit.policy = AccessPolicy.from_document(document, kit.iris).with_slot_rules(
            load_schema(TOY_SCHEMA)
        )

    async def restore_tenant(self) -> None:
        """Dump the tenant, restore it, and go on in the restored one."""
        scene = self.scene
        admin = scene.headers("ada", "restorer")
        dump = await scene.http.get(f"{scene.tenant}/dump", headers=admin)
        assert dump.status_code == 200, dump.text
        restored = await scene.http.post("/libraries/restore", content=dump.content, headers=admin)
        assert restored.status_code == 201, restored.text
        old, new = scene.tenant_iri, restored.json()["id"]
        scene.tenant, scene.tenant_iri = restored.headers["location"], new
        self.iris = {name: iri.replace(old, new) for name, iri in self.iris.items()}
        self.deleted = {iri.replace(old, new) for iri in self.deleted}
        if "a" in self.iris:
            found = await scene.http.get(self.url("books", "a"), headers=scene.headers("ada"))
            assert found.status_code in (200, 404), found.text

    # -- reads and the comparison ---------------------------------------------------------------

    async def get(
        self, query: tuple, headers: dict[str, str], *extra: tuple[str, str]
    ) -> httpx.Response:
        pairs = [(k, self.iris.get(value, value)) for k, value in (*query, *extra)]
        return await self.scene.http.get(
            f"{self.scene.tenant}/books?{urlencode(pairs)}", headers=headers
        )

    async def walk(self, query: tuple, headers: dict[str, str], *extra) -> list:
        """Every page of the listing, two items a page, following the cursors."""
        pages, cursor = [], ()
        while True:
            answer = await self.get(query, headers, ("limit", "2"), *extra, *cursor)
            body = answer.json()
            pages.append((answer.status_code, body))
            if answer.status_code != 200 or not body.get("next_cursor"):
                return pages
            cursor = (("cursor", body["next_cursor"]),)
            assert len(pages) < 20, "the walk ends"

    async def answers(self, query: tuple, headers: dict[str, str]) -> dict:
        """The JSON pages, the summary pages and the stream."""
        stream = await self.get(query, {**headers, "Accept": NDJSON})
        return {
            "json": await self.walk(query, headers),
            "summary": await self.walk(query, headers, ("fields", ""), ("sort", "-label")),
            "stream": (stream.status_code, stream.text.splitlines()),
        }

    async def same(
        self, *filters: tuple, who: tuple[str, ...] = ("ada",), banned_hidden: bool = True
    ) -> dict:
        """Assert both sides answer every filter alike; the join's answers, by (caller, filter)."""
        found = {}
        for name in who:
            headers = self.headers(name)
            for query in filters:
                with counted_joins(self.joins):
                    joined = await self.answers(query, headers)
                with member_list():
                    listed = await self.answers(query, headers)
                for form, answer in joined.items():
                    assert answer == listed[form], f"{form} {query} as {name} after {self.done}"
                if name.startswith("rita") and banned_hidden:
                    self.shows_nothing_banned(joined)
                found[name, query] = joined
        return found

    def shows_nothing_banned(self, answers: dict) -> None:
        """INV-2 beyond the oracle: no banned book is shown, and ``total`` counts the items walked."""
        text = json.dumps(answers)
        assert not [n for n in self.banned if self.iris[n] in text], "a banned book is shown"
        for form in ("json", "summary"):
            pages = answers[form]
            if all(status == 200 for status, _ in pages):
                assert pages[0][1]["total"] == sum(len(body["items"]) for _, body in pages)

    def headers(self, who: str) -> dict[str, str]:
        """``ada``, ``rita``, or ``<who>/<agent>`` for an agent acting for them."""
        name, _, agent = who.partition("/")
        if not agent:
            return self.scene.headers(name)
        token = self.scene.service.signer.issue(sub=name, extra={"act": {"sub": agent}})
        return {"Authorization": f"Bearer {token}"}


def service_of(ceilings: dict[str, list[Action]] | None = None) -> ToyService:
    document = PolicyDocument(
        roles=load_role_definitions(ROLES),
        agents=[
            AgentCeiling(agent=principal_of(a), actions=x) for a, x in (ceilings or {}).items()
        ],
    )
    service = ToyService(rules=AccessPolicy.from_document(document))
    service.kit.settings.tenant_restorer_roles = ["restorer"]
    return service


def run(case, ceilings: dict[str, list[Action]] | None = None) -> None:
    async def main() -> None:
        service = service_of(ceilings)
        async with service.app.router.lifespan_context(service.app), service.client() as http:
            await case(await World(await Scene.set_up(service, http)).set_up())

    asyncio.run(main())


def total(found: dict, who: str, query: tuple) -> int:
    status, body = found[who, query]["json"][0]
    assert status == 200, body
    return body["total"]


# -- INV-1 --------------------------------------------------------------------------------------


async def add_member(world: World) -> None:  # create
    name = world.fresh()
    await world.add_book(name)
    await world.put_on("X", name)


async def change_has_part(world: World) -> None:  # update
    members = await world.members_of("X")
    await world.change("shelves", "X", has_part=members[1:])


async def replace_shelf(world: World) -> None:  # replace
    await world.members_of("X")
    await world.change("shelves", "X", label="Replaced", has_part=[world.iris["c"]])


async def delete_member(world: World) -> None:  # delete
    name = world.fresh()
    await world.add_book(name)
    await world.put_on("X", name)
    await world.delete("books", name)


async def delete_shelf(world: World) -> None:  # delete
    await world.members_of("X")
    await world.delete("shelves", "X")


async def import_members(world: World) -> None:  # bulk or import
    name = world.fresh()
    await world.import_book(name)
    await world.import_has_part("X", URIRef(world.iris[name]))


async def restore_tenant(world: World) -> None:  # bulk or import
    await world.restore_tenant()


MEMBERSHIP_STEPS = (
    add_member,
    change_has_part,
    replace_shelf,
    delete_member,
    delete_shelf,
    import_members,
    restore_tenant,
)

PROPERTY = settings(
    max_examples=2,  # an example is a whole tenant; the two explicit ones take every step
    deadline=None,
    derandomize=True,
    phases=(Phase.explicit, Phase.generate),  # the message names the steps; shrinking takes minutes
    suppress_health_check=[HealthCheck.too_slow],
)


@pytest.mark.slow
@pytest.mark.timeout(300)  # the explicit examples run past 120 s on a loaded machine
@PROPERTY
@example(steps=list(MEMBERSHIP_STEPS))
@example(steps=[delete_shelf, import_members, restore_tenant, add_member])
@given(steps=st.lists(st.sampled_from(MEMBERSHIP_STEPS), min_size=1, max_size=4))
def test_join_equals_member_list(steps) -> None:
    async def case(world: World) -> None:
        first = await world.same(*FILTERS, EMPTY, NOT_EMPTY)
        assert [total(first, "ada", q) for q in FILTERS] == [2, 2, 2], "a and b held of four books"
        for step in steps:
            world.done.append(step.__name__)
            await step(world)
            await world.same(*FILTERS)
        assert world.joins, "the join side joined"

    run(case)


# -- INV-2 --------------------------------------------------------------------------------------


async def prohibit_member(world: World) -> None:  # create
    await world.members_of("X")
    name = world.fresh()
    await world.add_book(name)
    await world.put_on("X", name)
    await world.prohibit(*world.banned, name)


async def hide_has_part(world: World) -> None:  # update
    world.hide_has_part()


async def lift_prohibition(world: World) -> None:  # update
    await world.prohibit()


async def replace_member(world: World) -> None:  # replace
    name = world.fresh()
    await world.add_book(name)
    await world.put_on("X", name)
    await world.prohibit(*world.banned, name)
    await world.change("books", name, label=f"{name} replaced")


async def delete_prohibited_member(world: World) -> None:  # delete
    name = world.fresh()
    await world.add_book(name)
    await world.put_on("X", name)
    await world.prohibit(*world.banned, name)
    await world.delete("books", name)


async def import_prohibited_member(world: World) -> None:  # bulk or import
    name = world.fresh()
    await world.import_book(name)
    await world.import_has_part("X", URIRef(world.iris[name]))
    await world.prohibit(*world.banned, name)


HIDING_STEPS = (
    prohibit_member,
    hide_has_part,
    lift_prohibition,
    replace_member,
    delete_prohibited_member,
    import_prohibited_member,
)


@pytest.mark.slow
@pytest.mark.timeout(300)  # the two explicit examples alone take about 70 s on a loaded machine
@settings(PROPERTY, max_examples=1)
@example(steps=list(HIDING_STEPS))
@example(steps=[import_prohibited_member, replace_member, prohibit_member, hide_has_part])
@given(steps=st.lists(st.sampled_from(HIDING_STEPS), min_size=1, max_size=2))
def test_join_hides_what_the_member_list_hides(steps) -> None:
    async def case(world: World) -> None:
        await world.prohibit("b")
        first = await world.same(*FILTERS, who=("rita", "ada"))
        assert total(first, "rita", HELD) == 1, "b is not held for rita"
        assert total(first, "rita", LEFT_OUT) == 2, "and not among the left either"
        hidden = False
        for step in steps:
            world.done.append(step.__name__)
            await step(world)
            hidden = hidden or step is hide_has_part
            found = await world.same(*FILTERS, who=("rita", "ada"))
            if hidden:
                assert total(found, "rita", HELD) == 0, "a hidden has_part holds nothing"
        assert world.joins, "the join side joined"

    run(case)


# -- the cases D-4 lists for stage 1 ------------------------------------------------------------


@pytest.mark.parametrize("own_hidden", [True, False], ids=["own graph", "second graph"])
def test_a_root_with_two_typed_graphs_one_hidden(own_hidden: bool) -> None:
    async def case(world: World) -> None:
        await world.second_graph("a", "other")
        await world.prohibit("a" if own_hidden else "other")
        # sameness only: what the listing itself shows of such a root is the next test
        found = await world.same(*FILTERS, who=("rita", "ada"), banned_hidden=False)
        assert total(found, "rita", HELD) == (1 if own_hidden else 2), "the own graph decides"
        assert total(found, "ada", HELD) == 2
        assert world.joins

    run(case)


def test_a_banned_root_with_a_second_graph_is_never_listed() -> None:  # INV-2 as worded
    async def case(world: World) -> None:
        await world.second_graph("a", "other")
        await world.prohibit("a")
        for query in ((), LEFT_OUT):
            shown = (await world.get(query, world.headers("rita"))).text
            assert world.iris["a"] not in shown, f"rita is shown the banned a by {query}"

    run(case)


@pytest.mark.parametrize("route", ["rp-lookup", "rp-search"])
def test_a_banned_root_with_a_second_graph_is_never_found(route: str) -> None:
    """#1193: the second graph states the label, so the text finds the root through it, ahead of z."""

    async def case(world: World) -> None:
        await world.second_graph("a", "other")
        a, second = URIRef(world.iris["a"]), URIRef(graph_of(world.iris["other"]))
        await world.import_([(a, SKOS.prefLabel, Literal("zanzibar"), second)])
        await world.add_book("zanzibar z")
        await world.prohibit("a")
        url = f"{world.scene.tenant}/{route}?text=zanzibar&limit=1"
        found = await world.scene.http.get(url, headers=world.headers("ada"))
        assert world.iris["a"] in found.text, "ada finds a first, through its second graph"
        shown = await world.scene.http.get(url, headers=world.headers("rita"))
        assert world.iris["a"] not in shown.text, "rita is shown the banned a"
        assert world.iris["zanzibar z"] in shown.text, "the banned a takes no place on the page"

    run(case)


@pytest.mark.parametrize("who", ["ada/bot", "rita/bot", "ada/stranger"])
def test_a_caller_under_an_agent_ceiling(who: str) -> None:
    async def case(world: World) -> None:
        await world.prohibit("b")
        found = await world.same(*FILTERS, who=(who,))
        status = found[who, HELD]["json"][0][0]
        assert status == (403 if who.endswith("stranger") else 200), "the ceiling applied"

    run(case, {"bot": [Action.READ]})


def test_a_hidden_has_part() -> None:
    async def case(world: World) -> None:
        world.hide_has_part()
        found = await world.same(*FILTERS, who=("rita", "ada"))
        assert total(found, "rita", HELD) == 0, "hidden for a reader"
        assert total(found, "ada", HELD) == 2, "shown to a librarian"

    run(case)


@pytest.mark.parametrize("change", ["add", "remove"], ids=["a member added", "a member taken off"])
def test_a_cursor_across_a_membership_change(change: str) -> None:
    async def case(world: World) -> None:
        headers = world.headers("ada")
        for query in (HELD, LEFT_OUT):
            first = (await world.get(query, headers, ("limit", "1"))).json()
            with member_list():
                listed = (await world.get(query, headers, ("limit", "1"))).json()
            assert first == listed, "the first page and its cursor"
            if change == "add":
                await add_member(world)
            else:
                await change_has_part(world)
            cursor = (("cursor", first["next_cursor"]),) if first.get("next_cursor") else ()
            after = await world.get(query, headers, ("limit", "1"), *cursor)
            with member_list():
                old = await world.get(query, headers, ("limit", "1"), *cursor)
            assert (after.status_code, after.json()) == (old.status_code, old.json()), query
        await world.same(*FILTERS)

    run(case)


@pytest.mark.parametrize("gone", ["a member", "the collection"])
def test_deleted_before_the_listing(gone: str) -> None:
    async def case(world: World) -> None:
        await world.delete(*(("books", "a") if gone == "a member" else ("shelves", "X")))
        found = await world.same(*FILTERS)
        status, body = found["ada", HELD]["json"][0]
        if gone == "a member":
            assert (status, body["total"]) == (200, 1), body
        else:
            assert status == 404, body

    run(case)


def test_an_imported_member_whose_iri_the_policy_does_not_mint() -> None:
    """The join's answer stands: the member is listed and counted, though ``members`` drops it (D-9)."""

    async def case(world: World) -> None:
        iri = f"{world.iris['a'].rsplit('/', 1)[0]}/handmade"
        await world.import_book("h", iri)
        await world.import_has_part("X", URIRef(iri))
        plain = (await world.get((), world.headers("ada"))).json()
        assert plain["total"] == 5, "the unfiltered listing holds a, b, c, Dune and the imported"
        held = (await world.get(HELD, world.headers("ada"))).json()
        assert held["total"] == 3, "a, b and the imported one"
        assert iri in [item["id"] for item in held["items"]]
        left = (await world.get(LEFT_OUT, world.headers("ada"))).json()
        assert left["total"] == 2, "c and Dune: the imported one is held"
        assert iri not in [item["id"] for item in left["items"]]

    run(case)


def test_a_language_tagged_has_part_among_a_thousand_iris() -> None:
    async def case(world: World) -> None:
        base = world.iris["a"].rsplit("/", 1)[0]
        await world.import_has_part(
            "X", *(URIRef(f"{base}/absent{n}") for n in range(1000)), Literal("a", lang="en")
        )
        headers = world.headers("ada")
        for query in (HELD, LEFT_OUT):
            for extra, accept in ((), JSON), ((("fields", ""),), JSON), ((), NDJSON):
                joined = await world.get(query, {**headers, "Accept": accept}, *extra)
                with member_list():
                    listed = await world.get(query, {**headers, "Accept": accept}, *extra)
                assert joined.status_code == listed.status_code == 500, (joined.text, listed.text)
                assert joined.json()["type"] == listed.json()["type"]

    run(case)
