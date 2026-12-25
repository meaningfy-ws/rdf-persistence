"""The join answers as the member list (listing-query-cost D-4, INV-1, INV-2).

The oracle is the old path: the same requests with ``member_source`` patched to return ``members``.
Each property is a sequence of writes, one step per write path, named after what it writes; after
every step the two sides are compared. A difference is OQ-2, never a changed case.

The properties start on plain shelves (stage 1) and go on with ``X`` ruled and nesting (stage 4).
"""

import asyncio
import json
from collections.abc import Iterator
from contextlib import contextmanager
from urllib.parse import urlencode

import httpx
import pytest
from hypothesis import HealthCheck, Phase, given, settings
from hypothesis import strategies as st
from rdflib import RDF, SKOS, Dataset, Literal, URIRef

from rdf_persistence.access.domain.generated.rp_access import (
    Action,
    AgentCeiling,
    Grant,
    PolicyDocument,
    Prohibition,
    RoleDefinition,
    RoleLevel,
    SlotRule,
)
from rdf_persistence.access.services.policy import AccessPolicy
from rdf_persistence.access.services.policy_file import load_role_definitions
from rdf_persistence.api.entrypoints.generated.rp_api_entrypoints import GrantSet
from rdf_persistence.core.domain.generated.rp_core import RegistryKind
from rdf_persistence.core.domain.media import JSON, NDJSON
from rdf_persistence.persistence.services.generated.rp_persistence_services import MemberJoin
from rdf_persistence.reference_collections.services.reference_collections import (
    ReferenceCollections,
)
from rdf_persistence.schema.services import vocabulary as v
from rdf_persistence.schema.services.schema import load_schema
from tests.fixtures.library.domain.generated.books import Genre
from tests.scene import Scene, use_roles
from tests.toy import ROLES, TOY_SCHEMA, graph_of, poetry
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
STAGE_4 = (*FILTERS, *(((*q, ("deep", "true"))) for q in FILTERS))
# a role on one aggregate, to show a shelf's protected slot and not another's
EDITOR = RoleDefinition(role="editor", level=RoleLevel.AGGREGATE, actions=[Action.READ])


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
        self.two_graphed: set[str] = set()  # banned books a second graph still shows (#1193)
        self.rule: str | None = None  # the genre X's rule asks for, once X is ruled
        self.hidden_slots: set[str] = set()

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

    async def add_shelf(
        self,
        name: str,
        *members: str,
        rule: tuple[str, str] | None = None,
        member_class: str = "Book",
    ) -> None:
        nests = member_class != "Shelf"  # a collection of collections may not nest
        body = nesting_shelf(name, [self.iris[m] for m in members], member_class, nests)
        if rule:
            body = body.model_copy(update={"membership_rule": poetry(*rule)})
        await self.create("shelves", name, body_of(body))

    async def set_rule(self, name: str, genre: str) -> None:
        rule = poetry("genre", genre).model_dump(mode="json", exclude_none=True)
        await self.change("shelves", name, membership_rule=rule)

    async def make_ruled(self) -> None:
        """Stage 4: ``X`` is ruled (poetry) and ``Y`` nests ``W``, which names the book ``w``."""
        await self.members_of("X")
        self.rule = "poetry"
        await self.set_rule("X", self.rule)
        await self.add_book("w")
        await self.add_shelf("W", "w")
        await self.members_of("Y")
        await self.put_on("Y", "W")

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
            rule = ("genre", self.rule) if self.rule and shelf == "X" else None
            await self.add_shelf(shelf, "a", "b", rule=rule)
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

    async def import_book(self, name: str, iri: str = "", of: str = "a") -> None:
        """A copy of book ``of`` under a new IRI (``iri``, or a minted one), loaded by ``import_quads``."""
        old = self.iris[of]
        if old in self.deleted:
            await self.add_book(of)
            old = self.iris[of]
        new = iri or self.mint()
        moved = lambda t: URIRef(str(t).replace(old, new)) if isinstance(t, URIRef) else t  # noqa: E731
        registry = URIRef(str(self.scene.service.kit.iris.registry(self.scene.tenant_iri)))
        quads = [
            (moved(s), p, moved(o), g if g == registry else URIRef(graph_of(new)))
            for s, p, o, g in (await self.dataset()).quads()
            if g == URIRef(graph_of(old)) or (g == registry and str(s).startswith(graph_of(old)))
        ]
        assert quads, f"book {of} was found in the export"
        self.iris[name] = new
        await self.import_(quads)

    async def import_has_part(self, shelf: str, *values: URIRef | Literal) -> None:
        await self.members_of(shelf)  # exists
        iri = self.iris[shelf]
        await self.import_(
            [(URIRef(iri), v.HAS_PART, value, URIRef(graph_of(iri))) for value in values]
        )

    async def second_graph(self, book: str, name: str, label: str = "") -> None:
        """Give ``book`` a second typed aggregate graph, named after nothing that exists, that
        labels it ``label`` too."""
        kit = self.scene.service.kit
        iri = URIRef(self.iris[book])
        other = self.mint()
        self.iris[name] = other
        data = await self.dataset()
        registry = URIRef(str(kit.iris.registry(self.scene.tenant_iri)))
        extra = URIRef(graph_of(other))
        own = list(data.quads((iri, None, None, URIRef(graph_of(iri)))))
        types = [o for _, p, o, _ in own if p == RDF.type]
        labels = {p for _, p, o, _ in own if str(o) == book}
        kind = v.REGISTRY_KIND_IRIS[RegistryKind.AGGREGATE]
        await self.import_(
            [
                *((iri, RDF.type, kind_of, extra) for kind_of in types),
                (extra, v.REGISTRY_KIND, URIRef(str(kind)), registry),
                (extra, v.REGISTRY_OWNED_BY, iri, registry),
                *((iri, p, Literal(label), extra) for p in labels if label),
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

    def hide_slot(self, slot: str, class_name: str = "Shelf", *readers: str) -> None:
        """Run the service under slot rules that show the slots hidden so far to ``readers`` only
        (librarians unless said)."""
        self.hidden_slots.add(slot)
        kit = self.scene.service.kit
        who = list(readers) or ["librarian"]
        document = PolicyDocument(
            roles=[*load_role_definitions(ROLES), EDITOR],
            slots=[
                SlotRule(class_name=class_name, slot_name=n, reader_roles=who, modifier_roles=who)
                for n in sorted(self.hidden_slots)
            ],
        )
        kit.policy = AccessPolicy.from_document(document, kit.iris).with_slot_rules(
            load_schema(TOY_SCHEMA)
        )

    def hide_has_part(self) -> None:
        self.hide_slot("has_part")

    async def grant(self, who: str, **given) -> None:
        """Add one grant for ``who`` to the tenant's."""
        url, headers = f"{self.scene.tenant}/grants", self.scene.headers("ada")
        current = await self.scene.http.get(url, headers=headers)
        held = GrantSet.model_validate(current.json())
        grants = [*held.grants, Grant(assignee=principal_of(who), **given)]
        put = await self.scene.http.put(
            url,
            content=GrantSet(grants=grants, prohibitions=held.prohibitions).model_dump_json(
                exclude_none=True
            ),
            headers={**headers, "If-Match": current.headers["etag"], "Content-Type": JSON},
        )
        assert put.status_code == 200, put.text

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
        self, query: tuple, headers: dict[str, str], *extra: tuple[str, str], path: str = "books"
    ) -> httpx.Response:
        pairs = [(k, self.iris.get(value, value)) for k, value in (*query, *extra)]
        return await self.scene.http.get(
            f"{self.scene.tenant}/{path}?{urlencode(pairs)}", headers=headers
        )

    async def walk(self, query: tuple, headers: dict[str, str], *extra, path="books") -> list:
        """Every page of the listing, two items a page, following the cursors."""
        pages, cursor = [], ()
        while True:
            answer = await self.get(query, headers, ("limit", "2"), *extra, *cursor, path=path)
            body = answer.json()
            pages.append((answer.status_code, body))
            if answer.status_code != 200 or not body.get("next_cursor"):
                return pages
            cursor = (("cursor", body["next_cursor"]),)
            assert len(pages) < 20, "the walk ends"

    async def answers(self, query: tuple, headers: dict[str, str], path: str) -> dict:
        """The JSON pages, the summary pages and the stream."""
        stream = await self.get(query, {**headers, "Accept": NDJSON}, path=path)
        summary = (("fields", ""), ("sort", "-label"))
        return {
            "json": await self.walk(query, headers, path=path),
            "summary": await self.walk(query, headers, *summary, path=path),
            "stream": (stream.status_code, stream.text.splitlines()),
        }

    async def same(
        self,
        *filters: tuple,
        who: tuple[str, ...] = ("ada",),
        banned_hidden: bool = True,
        path: str = "books",
    ) -> dict:
        """Assert both sides answer every filter alike; the join's answers, by (caller, filter)."""
        found = {}
        for name in who:
            headers = self.headers(name)
            for query in filters:
                with counted_joins(self.joins):
                    joined = await self.answers(query, headers, path)
                with member_list():
                    listed = await self.answers(query, headers, path)
                for form, answer in joined.items():
                    assert answer == listed[form], f"{form} {query} as {name} after {self.done}"
                if name.startswith("rita") and banned_hidden:
                    self.shows_nothing_banned(query, joined)
                found[name, query] = joined
        return found

    def shows_nothing_banned(self, query: tuple, answers: dict) -> None:
        """INV-2 beyond the oracle: no banned book is shown, and ``total`` counts the items walked."""
        text = json.dumps(answers)
        held = any(k == "held_by" for k, _ in query)
        banned = self.banned if held else self.banned - self.two_graphed
        assert not [n for n in banned if self.iris[n] in text], f"a banned one is shown: {query}"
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


async def add_sub_shelf(world: World) -> None:  # create
    await world.members_of("X")
    book, sub = world.fresh(), world.fresh()
    await world.add_book(book)
    await world.add_shelf(sub, book)
    await world.put_on("X", sub)


async def change_rule(world: World) -> None:  # update
    await world.members_of("X")
    world.rule = "fiction" if world.rule == "poetry" else "poetry"
    await world.set_rule("X", world.rule)


async def edit_member_slot(world: World) -> None:  # update
    url, headers = world.url("books", "c"), world.scene.headers("ada")
    genre = (await world.scene.http.get(url, headers=headers)).json()["genre"]
    await world.change("books", "c", genre="poetry" if genre == "fiction" else "fiction")


async def unnest_sub_shelf(world: World) -> None:  # update
    members = await world.members_of("X")
    await world.change("shelves", "X", has_part=[m for m in members if "/shelves/" not in m])


async def change_sub_shelf_nests(world: World) -> None:  # update
    members = await world.members_of("Y")
    url, headers = world.url("shelves", "Y"), world.scene.headers("ada")
    if (await world.scene.http.get(url, headers=headers)).json().get("nests"):
        # the write path refuses a flat shelf that names a shelf, so its sub-shelves come off
        books = [m for m in members if "/shelves/" not in m]
        await world.change("shelves", "Y", nests=False, has_part=books)
    else:
        await world.change("shelves", "Y", nests=True, has_part=[*members, world.iris["W"]])


async def change_sub_shelf_member_class(world: World) -> None:  # update
    await world.members_of("X")
    sub = world.fresh()
    await world.add_shelf(sub, member_class="Author")
    # the write path refuses to name it, or to change the class of one a nesting shelf holds
    await world.import_has_part("X", URIRef(world.iris[sub]))


async def delete_sub_shelf(world: World) -> None:  # delete
    await add_sub_shelf(world)
    await world.delete("shelves", f"n{world.made}")


async def import_ruled_members(world: World) -> None:  # bulk or import
    name = world.fresh()
    await world.import_book(name, of="b" if world.rule == "poetry" else "a")


STAGE_4_MEMBERSHIP_STEPS = (
    add_sub_shelf,
    change_rule,
    edit_member_slot,
    import_ruled_members,
    change_sub_shelf_nests,
    change_sub_shelf_nests,  # off and on again
    unnest_sub_shelf,
    delete_sub_shelf,
    change_sub_shelf_member_class,  # last: a sub-shelf of another class refuses every deep read
)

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
    max_examples=2,  # an example is a whole tenant; the given sequences take every step
    deadline=None,
    derandomize=True,
    phases=(Phase.generate,),  # the message names the steps; shrinking takes minutes
    suppress_health_check=[HealthCheck.too_slow],
)


def join_equals_after(steps) -> None:
    async def case(world: World) -> None:
        first = await world.same(*FILTERS, EMPTY, NOT_EMPTY)
        assert [total(first, "ada", q) for q in FILTERS] == [2, 2, 2], "a and b held of four books"
        await world.make_ruled()
        await world.same(*STAGE_4)
        assert any(j.join_structure for j in world.joins), "a deep join with structure was read"
        assert any(s.rule_targets for j in world.joins for s in j.join_sources), "and a rule"
        for step in steps:
            world.done.append(step.__name__)
            await step(world)
            await world.same(*STAGE_4)

    run(case)


# one test per given sequence, so that each stays under the 600 s a timeout mark may ask for
@pytest.mark.slow
@pytest.mark.timeout(600)
@pytest.mark.parametrize(
    "steps",
    [
        MEMBERSHIP_STEPS,
        (delete_shelf, import_members, restore_tenant, add_member),
        STAGE_4_MEMBERSHIP_STEPS,
        (delete_shelf, import_ruled_members, restore_tenant, add_sub_shelf),
    ],
    ids=["every write", "a deleted shelf", "every stage 4 write", "a deleted ruled shelf"],
)
def test_join_equals_member_list(steps) -> None:
    join_equals_after(steps)


@pytest.mark.slow
@pytest.mark.timeout(600)
@PROPERTY
@given(
    steps=st.lists(
        st.sampled_from(MEMBERSHIP_STEPS + STAGE_4_MEMBERSHIP_STEPS), min_size=1, max_size=4
    )
)
def test_join_equals_member_list_after_any_writes(steps) -> None:
    join_equals_after(steps)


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


async def prohibit_sub_shelf(world: World) -> None:  # create
    await add_sub_shelf(world)
    await world.prohibit(*world.banned, f"n{world.made}")


async def hide_membership_rule(world: World) -> None:  # update
    world.hide_slot("membership_rule")


async def replace_ruled_member(world: World) -> None:  # replace
    name, other = world.fresh(), world.fresh()
    await world.add_book(name, Genre.POETRY)
    await world.change("books", name, label=name)
    await world.second_graph(name, other)
    world.two_graphed.add(name)
    await world.prohibit(*world.banned, name)


STAGE_4_HIDING_STEPS = (prohibit_sub_shelf, replace_ruled_member, hide_membership_rule)

HIDING_STEPS = (
    prohibit_member,
    hide_has_part,
    lift_prohibition,
    replace_member,
    delete_prohibited_member,
    import_prohibited_member,
)


def join_hides_after(steps) -> None:
    async def case(world: World) -> None:
        await world.prohibit("b")
        first = await world.same(*FILTERS, who=("rita", "ada"))
        assert total(first, "rita", HELD) == 1, "b is not held for rita"
        assert total(first, "rita", LEFT_OUT) == 2, "and not among the left either"
        await world.make_ruled()
        await world.same(*STAGE_4, who=("rita", "ada"))
        hidden = False
        for step in steps:
            world.done.append(step.__name__)
            await step(world)
            hidden = hidden or step is hide_has_part
            if step is lift_prohibition:
                world.two_graphed.clear()
            found = await world.same(*STAGE_4, who=("rita", "ada"))
            if hidden:  # X is ruled, so its rule may still hold a book; its named a is not one
                assert "a" not in shown(found, "rita", HELD), "a hidden has_part names nothing"
        assert world.joins, "the join side joined"

    run(case)


@pytest.mark.slow
@pytest.mark.timeout(600)
@pytest.mark.parametrize(
    "steps",
    [
        HIDING_STEPS,
        (import_prohibited_member, replace_member, prohibit_member, hide_has_part),
        STAGE_4_HIDING_STEPS,
        (hide_has_part, hide_membership_rule, prohibit_sub_shelf, lift_prohibition),
    ],
    ids=["every write", "an imported ban", "every stage 4 write", "hidden slots"],
)
def test_join_hides_what_the_member_list_hides(steps) -> None:
    join_hides_after(steps)


@pytest.mark.slow
@pytest.mark.timeout(600)
@settings(PROPERTY, max_examples=1)
@given(steps=st.lists(st.sampled_from(HIDING_STEPS + STAGE_4_HIDING_STEPS), min_size=1, max_size=2))
def test_join_hides_after_any_writes(steps) -> None:
    join_hides_after(steps)


# -- the cases D-4 lists for stage 1------------------------------------------------------------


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


# -- the cases D-4 adds for stage 4 -------------------------------------------------------------

LEFT_R = (("not_held_by", "R"),)
HELD_R = (("held_by", "R"),)


def deep(query: tuple) -> tuple:
    return (*query, ("deep", "true"))


def shallow_and_deep(*queries: tuple) -> list[tuple]:
    return [q for query in queries for q in (query, deep(query))]


def shown(found: dict, who: str, query: tuple) -> list[str]:
    """The labels, which are the names, of the items of the JSON walk, sorted."""
    return sorted(item["label"] for _, body in found[who, query]["json"] for item in body["items"])


@pytest.mark.parametrize("members", [(), ("b",)], ids=["a rule alone", "a rule naming its match"])
def test_a_ruled_shelf(members: tuple[str, ...]) -> None:
    async def case(world: World) -> None:
        await world.add_shelf("R", *members, rule=("genre", "poetry"))
        found = await world.same(*shallow_and_deep(HELD_R, LEFT_R))
        assert shown(found, "ada", HELD_R) == ["b"]
        assert total(found, "ada", HELD_R) == 1, "one book, however many branches hold it"
        assert world.joins

    run(case)


def test_both_filters_with_a_rule_on_both() -> None:
    async def case(world: World) -> None:
        await world.add_book("p", Genre.POETRY)
        await world.add_shelf("R", "a", rule=("genre", "poetry"))
        await world.add_shelf("S", rule=("label", "p"))
        query = (("held_by", "R"), ("not_held_by", "S"))
        found = await world.same(*shallow_and_deep(query))
        assert shown(found, "ada", query) == ["a", "b"], "R holds a, b, p; S holds p"
        assert world.joins

    run(case)


def test_a_rule_met_only_in_a_hidden_second_graph() -> None:
    async def case(world: World) -> None:
        await world.second_graph("a", "other", label="picked")
        await world.add_shelf("R", rule=("label", "picked"))
        await world.prohibit("other")
        found = await world.same(*shallow_and_deep(HELD_R, LEFT_R), who=("rita", "ada"))
        assert total(found, "rita", HELD_R) == 0, "the graph is hidden: the rule is not met"
        assert total(found, "ada", HELD_R) == 1, "a, met for one who reads the second graph"
        assert world.joins

    run(case)


def test_a_hidden_rule_slot() -> None:
    async def case(world: World) -> None:
        await world.add_shelf("R", "a", rule=("genre", "poetry"))
        world.hide_slot("membership_rule")
        found = await world.same(*shallow_and_deep(HELD_R, LEFT_R), who=("rita", "ada"))
        assert shown(found, "rita", HELD_R) == ["a"], "the named only"
        assert shown(found, "ada", HELD_R) == ["a", "b"]
        assert world.joins

    run(case)


async def refusal(world: World, who: str, query: tuple) -> int:
    """The status both sides refuse the page, the summary and the stream with, one problem type."""
    answers = set()
    for extra, accept in ((), JSON), ((("fields", ""),), JSON), ((), NDJSON):
        headers = {**world.headers(who), "Accept": accept}
        joined = await world.get(query, headers, *extra)
        with member_list():
            listed = await world.get(query, headers, *extra)
        answers |= {(r.status_code, r.json().get("type")) for r in (joined, listed)}
    assert len(answers) == 1, f"{query} as {who}: {answers}"
    return answers.pop()[0]


def test_a_rule_on_a_protected_slot() -> None:
    async def case(world: World) -> None:
        await world.add_shelf("R", "a", rule=("published", "2020-01-01"))
        world.hide_slot("published", "Book")
        for query in shallow_and_deep(HELD_R, LEFT_R):
            assert await refusal(world, "rita", query) == 500, query
            assert (await world.get(query, world.headers("ada"))).status_code == 200, query

    run(case)


# D-4's caller who reads a collection and may not list the tenant never reaches ``held_plan`` here:
# the listing route asks ``read`` on the tenant first. The order of those refusals is held below the
# route by test_member_source.py::test_a_refused_sub_collection_raises_where_members_raises.


@pytest.mark.parametrize("is_deep", ["false", "true"])
def test_a_plain_literal_takes_the_member_list_on_both_sides(is_deep: str) -> None:
    async def case(world: World) -> None:
        await world.set_rule("X", "poetry")
        await world.import_has_part("X", Literal(world.iris["c"]))
        filters = [(*q, ("deep", is_deep)) for q in FILTERS]
        found = await world.same(*filters)
        assert total(found, "ada", filters[0]) == 3, "a, b, and c that the literal spells"
        sources = {s.source_collection for j in world.joins for s in j.join_sources}
        assert world.iris["X"] not in sources, "no join reads X"

    run(case)


def test_deep_on_a_nesting_shelf_with_every_kind_of_sub_shelf() -> None:
    """R names a and sub-shelves: one rita may not read (c), one ruled, one whose has_part is hidden
    from rita (d), and, under the ruled one, one that names R back (e)."""

    async def case(world: World) -> None:
        await world.add_book("d")
        await world.add_book("e")
        await world.add_shelf("banned", "c")
        await world.add_shelf("ruled", rule=("genre", "poetry"))
        await world.add_shelf("closed", "d")
        await world.add_shelf("R", "a", "banned", "ruled", "closed")
        await world.add_shelf("back", "e")
        await world.put_on("ruled", "back")
        # the write path refuses a cycle, so only an import closes one
        await world.import_has_part("back", URIRef(world.iris["R"]))
        await world.prohibit("banned")
        use_roles(world.scene, [*load_role_definitions(ROLES), EDITOR])
        for name in ("R", "ruled", "back"):  # rita reads the has_part of these three only
            await world.grant("rita", target=graph_of(world.iris[name]), role="editor")
        world.hide_slot("has_part", "Shelf", "librarian", "editor")
        held, left = deep(HELD_R), deep(LEFT_R)
        found = await world.same(held, left, who=("rita", "ada"))
        assert shown(found, "ada", held) == ["a", "b", "c", "d", "e"]
        assert shown(found, "rita", held) == ["a", "b", "e"], "not c, not d"
        assert {"c", "d"} <= set(shown(found, "rita", left))
        assert world.joins

    run(case)


def test_deep_on_a_collection_of_collections() -> None:
    async def case(world: World) -> None:
        await world.add_shelf("R", "X", "E", member_class="Shelf")
        found = await world.same(deep(HELD_R), deep(LEFT_R))
        assert shown(found, "ada", deep(HELD_R)) == ["a", "b", "c"], "through X and Y"
        shelves = await world.same(deep(HELD_R), path="shelves")
        assert shown(shelves, "ada", deep(HELD_R)) == ["E", "X"], "Y is X's structure"
        assert world.joins

    run(case)


def test_the_structure_is_not_left_out_of_a_listing_of_the_collections() -> None:
    async def case(world: World) -> None:
        found = await world.same(deep(HELD), deep(LEFT_OUT), path="shelves")
        assert total(found, "ada", deep(HELD)) == 0
        assert shown(found, "ada", deep(LEFT_OUT)) == ["E", "X", "Y"], "Y is never left out"
        assert world.joins

    run(case)
