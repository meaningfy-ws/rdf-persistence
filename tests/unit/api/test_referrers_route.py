"""The router serves an aggregate's referrers (spec: rp-service-api, PD-6, PD-8).

The fixture is the worked example of design.md: author ``a1``; books ``b1``, ``b2`` and ``b3`` whose
``written_by`` names ``a1``. ``ada`` reads everything; ``rita`` (the reader) stands for Bob and is
prohibited from reading what a test says. The route's OpenAPI contract is task 1.5's.
"""

import asyncio
from dataclasses import dataclass, field
from pathlib import Path

import httpx
import pytest
from hypothesis import HealthCheck, Phase, example, given, settings
from hypothesis import strategies as st
from rdflib import Dataset, URIRef

from rdf_persistence.access.domain.generated.rp_access import Action, Prohibition
from rdf_persistence.api.entrypoints.generated.rp_api_entrypoints import GrantSet, ReferrerPage
from rdf_persistence.collaboration.services.collaboration import Collaboration
from rdf_persistence.collaboration.services.generated.rp_collaboration_services import (
    Referrer,
    ReferrerList,
)
from rdf_persistence.core.domain.media import JSON
from rdf_persistence.schema.services import vocabulary as v
from tests.scene import Scene, everyone_has_a_role
from tests.toy import graph_of
from tests.toy_service import DUNE_BODY, ToyService, assert_problem, principal_of
from tests.unit.api.collection_members_library import (  # noqa: F401  (fixture)
    service_written_schema,
)
from tests.unit.collaboration.collaboration_data import annotation

pytestmark = pytest.mark.spec("rp-service-api", "The router serves an aggregate's referrers")

WRITTEN_BY = "https://example.org/ns/library#writtenBy"
GHOST = "https://example.org/ns/library#Ghost"


@dataclass
class Authored:
    """The author ``a1`` and its books in a scene: ``iris`` by name."""

    scene: Scene
    iris: dict[str, str] = field(default_factory=dict)

    def url(self, name: str, kind: str = "authors") -> str:
        return f"{self.scene.tenant}/{kind}/{self.iris[name].rsplit('/', 1)[1]}/referrers"

    async def read(
        self, name: str = "a1", query: str = "", who: str = "ada", kind: str = "authors"
    ) -> httpx.Response:
        return await self.scene.http.get(
            f"{self.url(name, kind)}?{query}", headers=self.scene.headers(who)
        )

    async def page(self, query: str = "", who: str = "ada") -> ReferrerPage:
        response = await self.read(query=query, who=who)
        assert response.status_code == 200, response.text
        return ReferrerPage.model_validate(response.json())

    async def hide(self, name: str) -> None:
        """Make rita a reader of the tenant who is prohibited from reading ``name``."""
        prohibition = Prohibition(
            assignee=principal_of("rita"), target=graph_of(self.iris[name]), action=Action.READ
        )
        await everyone_has_a_role(self.scene, prohibition)

    def named(self, page: ReferrerPage) -> list[str]:
        by_iri = {iri: name for name, iri in self.iris.items()}
        return [by_iri.get(item.referrer, item.referrer) for item in page.referrers]


@pytest.fixture
async def authored(scene: Scene) -> Authored:
    return await make_authored(scene)


async def make_authored(scene: Scene) -> Authored:
    made = Authored(scene)
    headers = scene.headers("ada")
    author = await scene.http.post(
        f"{scene.tenant}/authors",
        json={"label": "Herbert", "description": "An author."},
        headers=headers,
    )
    assert author.status_code == 201, author.text
    made.iris["a1"] = author.json()["id"]
    for name in ("b1", "b2", "b3"):
        body = {**DUNE_BODY, "label": name, "written_by": made.iris["a1"]}
        book = await scene.http.post(f"{scene.tenant}/books", json=body, headers=headers)
        assert book.status_code == 201, book.text
        made.iris[name] = book.json()["id"]
    return made


def ordered(authored: Authored, *names: str) -> list[str]:
    """``names`` in the order of their IRIs, the order a page lists them in (the IRIs are random)."""
    return sorted(names, key=lambda name: authored.iris[name])


@pytest.mark.spec(
    "rp-service-api", "The router serves an aggregate's referrers", "a readable referrer"
)
async def test_a_readable_referrer_says_where_to_read_it(authored: Authored) -> None:
    page = await authored.page()
    assert authored.named(page) == ordered(authored, "b1", "b2", "b3"), "the three books, by IRI"
    for item in page.referrers:
        book_id = item.referrer.rsplit("/", 1)[1]
        assert (item.referrer_class, item.referrer_slot) == ("Book", "written_by"), "class, slot"
        assert (item.referrer_rp_path, item.referrer_id) == ("books", book_id), "where it is served"
    assert (page.total, page.hidden_count, page.limit, page.offset) == (3, 0, 50, 0), "counts"


@pytest.mark.spec(
    "rp-service-api",
    "The router serves an aggregate's referrers",
    "pages keep their counts",
    part=True,
)
@pytest.mark.parametrize(
    ("who", "query", "window", "total", "hidden"),
    [
        pytest.param("ada", "limit=2&offset=2", slice(2, 4), 3, 0, id="a-page-of-ada"),
        pytest.param("rita", "", slice(0, 50), 2, 1, id="a-hidden-referrer"),
        pytest.param("rita", "limit=1&offset=1", slice(1, 2), 2, 1, id="a-page-after-the-hiding"),
    ],
)
async def test_pages_and_hidden_referrers_keep_their_counts(
    authored: Authored, who: str, query: str, window: slice, total: int, hidden: int
) -> None:
    if who == "rita":
        await authored.hide("b2")
    response = await authored.read(query=query, who=who)
    assert response.status_code == 200, response.text
    page = ReferrerPage.model_validate(response.json())
    readable = ordered(authored, *(("b1", "b3") if who == "rita" else ("b1", "b2", "b3")))
    assert authored.named(page) == readable[window], "the page of what is readable, by IRI"
    assert (page.total, page.hidden_count) == (total, hidden), "the counts are the whole answer's"
    if who == "rita":
        assert authored.iris["b2"] not in response.text, "the hidden book's IRI is nowhere"


@pytest.mark.spec(
    "rp-service-api", "A referrers page builds only its own items", "a middle page", part=True
)
async def test_the_route_asks_for_its_page(
    authored: Authored, monkeypatch: pytest.MonkeyPatch
) -> None:
    asked: list[tuple[int, int]] = []
    real = Collaboration.referrer_page

    async def spy(self, iri, *, offset, limit):
        asked.append((offset, limit))
        return await real(self, iri, offset=offset, limit=limit)

    monkeypatch.setattr(Collaboration, "referrer_page", spy)  # X2
    page = await authored.page("limit=1&offset=2")
    assert asked == [(2, 1)], "the route hands its window to the service"
    assert authored.named(page) == ordered(authored, "b1", "b2", "b3")[2:], "and slices no further"


@pytest.mark.spec("rp-reverse-references", "A session lists the referrers of a resource")
async def test_a_comment_on_the_author_is_neither_listed_nor_counted(authored: Authored) -> None:
    kit = authored.scene.service.kit
    comment = str(kit.iris.mint_aggregate(authored.scene.tenant_iri, "rp-comment", "rp-comments"))
    async with kit.session(authored.scene.tenant_iri, "ada") as session:
        await session.add_graph(
            comment, annotation(comment, (v.HAS_TARGET, URIRef(authored.iris["a1"])))
        )
    page = await authored.page()
    assert (len(page.referrers), page.total, page.hidden_count) == (3, 3, 0), "the books only"


@pytest.mark.spec(
    "rp-service-api", "A referrer says where to read it", "a referrer that cannot be located"
)
async def test_a_referrer_of_an_unserved_class_has_no_address(authored: Authored) -> None:
    kit = authored.scene.service.kit
    ghost = str(kit.iris.mint_aggregate(authored.scene.tenant_iri, "ghost", "ghosts"))
    async with kit.session(authored.scene.tenant_iri, "ada") as session:
        await session.add_graph(
            ghost,
            annotation(
                ghost, (URIRef(WRITTEN_BY), URIRef(authored.iris["a1"])), types=(URIRef(GHOST),)
            ),
        )
    page = await authored.page()
    unplaced = [item for item in page.referrers if item.referrer == ghost]
    assert len(unplaced) == 1, "listed once"
    assert (unplaced[0].referrer_rp_path, unplaced[0].referrer_id) == (None, None), "no address"
    assert page.total == 4, "counted with the books"


@pytest.mark.spec(
    "rp-service-api",
    "The router serves an aggregate's referrers",
    "no aggregate of the route's class",
)
@pytest.mark.parametrize("target", ["nope", "b1"])
async def test_no_aggregate_of_the_route_s_class_is_not_found(
    authored: Authored, target: str
) -> None:
    authored.iris.setdefault("nope", "https://example.org/nope")
    response = await authored.read(target)
    assert_problem(response, 404, "not-found")


@pytest.mark.spec("rp-access", "Tenants without a grant stay hidden", confidence="medium")
@pytest.mark.parametrize("target", ["a1", "missing"])
async def test_a_caller_who_sees_nothing_learns_nothing_of_existence(
    authored: Authored, target: str
) -> None:
    """probe of the matrix row 'Referrers: caller sees nothing of the aggregate' (404 against 403)."""
    authored.iris["missing"] = (
        authored.iris["a1"].rsplit("/", 1)[0] + "/00000000-0000-0000-0000-000000000000"
    )
    response = await authored.read(target, who="omar")
    problem = assert_problem(response, 404, "not-found")
    assert authored.iris["b1"] not in response.text, "no referrer is named"
    assert "total" not in response.json(), f"no counts in the refusal: {problem.type}"


@pytest.mark.spec(
    "rp-service-api",
    "The router serves an aggregate's referrers",
    "a filter is refused",
    confidence="medium",
    part=True,
)
@pytest.mark.parametrize(
    "query",
    [
        pytest.param("slot=written_by", id="a-filter"),
        pytest.param("absent=label", id="absent"),
        pytest.param("sort=label", id="sort"),
        pytest.param("limit=0", id="limit-out-of-range"),
        pytest.param("with=class", id="with-another-value"),
        pytest.param("with=label&with=label", id="with-twice"),
        pytest.param("with=", id="with-empty"),
    ],
)
async def test_refused_queries(authored: Authored, query: str) -> None:
    assert_problem(await authored.read(query=query), 400, "bad-query")


@pytest.mark.parametrize(
    ("label", "dumped"),
    [("Dune", {"referrer_label": "Dune"}), (None, {})],
    ids=["labelled", "unlabelled"],
)
def test_a_referrer_dumps_its_label_only_when_it_has_one(
    label: str | None, dumped: dict[str, str]
) -> None:
    """T1 (D-1): ``referrer_label`` is optional and absent from the dump unless set."""
    item = Referrer(
        referrer="https://example.org/b1",
        referrer_class="Book",
        referrer_slot="written_by",
        referrer_label=label,
    )
    labels = {k: v for k, v in item.model_dump(exclude_none=True).items() if k == "referrer_label"}
    assert labels == dumped, "the label is dumped when set, and only then"


async def test_the_read_right_on_the_aggregate(authored: Authored) -> None:
    await authored.hide("a1")
    assert_problem(await authored.read(who="rita"), 403, "forbidden")


# --- registration: which classes get the route ---------------------------------------------------


async def test_a_book_has_the_route_and_nothing_refers_to_it(authored: Authored) -> None:
    response = await authored.read("b1", kind="books")
    assert response.status_code == 200, response.text
    page = ReferrerPage.model_validate(response.json())
    assert (page.referrers, page.total, page.hidden_count) == ([], 0, 0), "an empty page"


def test_a_service_written_class_has_the_route_and_no_writes(service_written_schema: Path) -> None:  # noqa: F811
    paths = ToyService(schema=service_written_schema).app.openapi()["paths"]
    assert "/libraries/{t}/book-collections/{aggregate_id}/referrers" in paths, "the route"
    assert set(paths["/libraries/{t}/book-collections"]) == {"get"}, (
        "its generic writes are not served"
    )


# --- every page is a slice of the full answer (listing-query-cost INV-3, INV-2) ------------------


class Referring:
    """``a1``'s referrers under writes: ``written`` is each book's author, ``banned`` what rita may
    not read. After every step a banned book is first by IRI, so a page cut before the judgement
    shifts."""

    def __init__(self, authored: Authored) -> None:
        self.authored = authored
        self.scene = authored.scene
        self.iris = authored.iris
        self.written = {name: "a1" for name in ("b1", "b2", "b3")}
        self.banned: set[str] = set()
        self.made = 0

    def of_a1(self) -> list[str]:
        """The books that refer to ``a1``, by IRI."""
        return ordered(self.authored, *(n for n, a in self.written.items() if a == "a1"))

    def readable(self) -> list[str]:
        return [n for n in self.of_a1() if n not in self.banned]

    def hidden(self) -> list[str]:
        return [n for n in self.of_a1() if n in self.banned]

    def url(self, name: str) -> str:
        return f"{self.scene.tenant}/books/{self.iris[name].rsplit('/', 1)[1]}"

    async def set_up(self) -> "Referring":
        author = await self.scene.http.post(
            f"{self.scene.tenant}/authors",
            json={"label": "Other", "description": "Another."},
            headers=self.scene.headers("ada"),
        )
        assert author.status_code == 201, author.text
        self.iris["a2"] = author.json()["id"]
        await everyone_has_a_role(self.scene)
        await self.keep_one_hidden_first()
        return self

    async def add(self) -> None:
        self.made += 1
        name = f"n{self.made}"
        body = {**DUNE_BODY, "label": name, "written_by": self.iris["a1"]}
        made = await self.scene.http.post(
            f"{self.scene.tenant}/books", json=body, headers=self.scene.headers("ada")
        )
        assert made.status_code == 201, made.text
        self.iris[name], self.written[name] = made.json()["id"], "a1"

    async def change(self, name: str, **slots: str) -> None:
        headers = self.scene.headers("ada")
        current = await self.scene.http.get(self.url(name), headers=headers)
        put = await self.scene.http.put(
            self.url(name),
            json={**current.json(), **slots},
            headers={**headers, "If-Match": current.headers["etag"]},
        )
        assert put.status_code == 200, put.text

    async def delete(self, name: str) -> None:
        headers = self.scene.headers("ada")
        current = await self.scene.http.get(self.url(name), headers=headers)
        gone = await self.scene.http.delete(
            self.url(name), headers={**headers, "If-Match": current.headers["etag"]}
        )
        assert gone.status_code == 204, gone.text
        del self.written[name]
        self.banned.discard(name)

    async def import_copy(self, source: str) -> str:
        """A copy of ``source`` loaded by ``import_quads``, its IRI sorting before every minted one."""
        self.made += 1
        name = f"i{self.made}"
        old = self.iris[source]
        new = f"{old.rsplit('/', 1)[0]}/00000000-0000-4000-8000-{self.made:012d}"
        kit = self.scene.service.kit
        database = await kit.bucket_of(self.scene.tenant_iri)
        registry = URIRef(str(kit.iris.registry(self.scene.tenant_iri)))
        stored, added = Dataset(), Dataset()
        stored.parse(data=await self.scene.service.store.export_quads(database), format="nquads")

        def moved(term):
            return URIRef(str(term).replace(old, new)) if isinstance(term, URIRef) else term

        for s, p, o, g in stored.quads():
            if g == URIRef(graph_of(old)) or (g == registry and str(s).startswith(graph_of(old))):
                graph = registry if g == registry else URIRef(graph_of(new))
                added.add((moved(s), p, moved(o), added.graph(graph)))
        assert len(added), "the source was found in the export"
        await self.scene.service.store.import_quads(
            database, added.serialize(format="nquads").encode()
        )
        self.iris[name], self.written[name] = new, "a1"
        return name

    async def ban(self, name: str) -> None:
        self.banned.add(name)
        url, headers = f"{self.scene.tenant}/grants", self.scene.headers("ada")
        current = await self.scene.http.get(url, headers=headers)
        bans = [
            Prohibition(
                assignee=principal_of("rita"), target=graph_of(self.iris[n]), action=Action.READ
            )
            for n in sorted(self.banned)
        ]
        grants = GrantSet.model_validate(current.json()).grants
        put = await self.scene.http.put(
            url,
            content=GrantSet(grants=grants, prohibitions=bans).model_dump_json(exclude_none=True),
            headers={**headers, "If-Match": current.headers["etag"], "Content-Type": JSON},
        )
        assert put.status_code == 200, put.text

    async def keep_one_hidden_first(self) -> None:
        while len(self.readable()) < 3:
            await self.add()
        if (first := self.of_a1()[0]) not in self.banned:
            await self.ban(first)

    async def full(self, who: str) -> ReferrerList:
        """``Collaboration.referrers`` of ``a1`` as ``who``: the answer every page is a slice of."""
        kit = self.scene.service.kit
        authorised = await kit.require(
            self.scene.headers(who)["Authorization"],
            self.scene.tenant.rsplit("/", 1)[1],
            Action.READ,
        )
        async with kit.collaboration(authorised) as collaboration:
            whole = await collaboration.referrers(self.iris["a1"])
            for narrow in ({"slot": "written_by"}, {"class_name": "Shelf"}):
                page, total = await collaboration.referrer_page(
                    self.iris["a1"], offset=1, limit=2, **narrow
                )
                narrowed = [] if "class_name" in narrow else (whole.referrers or [])
                assert (page.referrers or []) == narrowed[1:3], f"the slice of {narrow} as {who}"
                assert (total, page.hidden_count) == (len(narrowed), whole.hidden_count), (
                    f"narrowing by {narrow} moves no hidden count"
                )
        return whole

    async def every_page_is_a_slice(self, after: list[str]) -> None:
        for who in ("rita", "ada"):
            hidden = self.hidden() if who == "rita" else []
            shown = [n for n in self.of_a1() if n not in hidden]
            whole = await self.full(who)
            items = whole.referrers or []
            assert [i.referrer for i in items] == [self.iris[n] for n in shown], f"{who} {after}"
            assert whole.hidden_count == len(hidden), f"{who} {after}"
            for limit in (1, 2, len(items) + 1):
                for offset in range(len(items) + 2):
                    response = await self.authored.read(
                        query=f"limit={limit}&offset={offset}", who=who
                    )
                    assert response.status_code == 200, response.text
                    page = ReferrerPage.model_validate(response.json())
                    at = f"{who} limit={limit} offset={offset} after {after}"
                    assert [i.model_dump() for i in page.referrers] == [
                        i.model_dump() for i in items[offset : offset + limit]
                    ], f"the slice: {at}"
                    assert (page.total, page.hidden_count) == (len(items), len(hidden)), at
                    assert not [n for n in hidden if self.iris[n] in response.text], at


async def add_referrer(world: Referring) -> None:  # create
    await world.add()


async def repoint_referrer(world: Referring) -> None:  # update
    name = world.readable()[0]
    await world.change(name, written_by=world.iris["a2"])
    world.written[name] = "a2"


async def replace_referrer(world: Referring) -> None:  # replace: a hidden one, which stays hidden
    name = world.hidden()[0]
    await world.change(name, label=f"{name} replaced")


async def delete_referrer(world: Referring) -> None:  # delete: a hidden one and a readable one
    await world.delete(world.hidden()[0])
    await world.delete(world.readable()[0])


async def import_referrers(world: Referring) -> None:  # bulk or import: one hidden, one readable
    source = world.readable()[0]
    await world.ban(await world.import_copy(source))
    await world.import_copy(source)


PAGE_STEPS = (
    add_referrer,
    repoint_referrer,
    replace_referrer,
    delete_referrer,
    import_referrers,
)


@pytest.mark.slow
@pytest.mark.timeout(300)  # an example is a whole tenant and every window after every step
@pytest.mark.spec(
    "rp-service-api",
    "The router serves an aggregate's referrers",
    "pages keep their counts",
    part=True,
)
@settings(
    max_examples=1,
    deadline=None,
    derandomize=True,
    phases=(Phase.explicit, Phase.generate),
    suppress_health_check=[HealthCheck.too_slow],
)
@example(steps=list(PAGE_STEPS))
@given(steps=st.lists(st.sampled_from(PAGE_STEPS), min_size=1, max_size=3))
def test_every_page_is_a_slice_of_the_full_answer(steps) -> None:
    async def main() -> None:
        service = ToyService()
        async with service.app.router.lifespan_context(service.app), service.client() as http:
            authored = await make_authored(await Scene.set_up(service, http))
            world = await Referring(authored).set_up()
            await world.every_page_is_a_slice([])
            done: list[str] = []
            for step in steps:
                done.append(step.__name__)
                await step(world)
                await world.keep_one_hidden_first()
                await world.every_page_is_a_slice(done)

    asyncio.run(main())
