"""Steps of ``protected_slots_read.feature``: a protected slot is hidden on every read path (rp-access).

One toy service on the fakes, under the slot policy file, one event loop per scenario. Every read
runs twice: over REST, and through ``kit.caller_session`` (with the kit's own parts for what a route
adds: summaries, the lookup, the collaboration's referrers and members). Ada is the library's
librarian, Rita its reader.
"""

import asyncio
import json
from collections.abc import Iterator
from pathlib import Path

import httpx
import pytest
from pytest_bdd import given, parsers, scenarios, then, when
from rdflib import RDF, Graph, URIRef

from rdf_persistence import load_role_definitions
from rdf_persistence.access.adapters.generated.callers.rp_access_callers import VerifiedCaller
from rdf_persistence.access.domain.generated.rp_access import Action, SlotRule
from rdf_persistence.access.services.policy import AccessPolicy
from rdf_persistence.access.services.policy_file import load_policy
from rdf_persistence.api.services.summaries import checked_fields
from rdf_persistence.core.domain.exceptions import BadQuery
from rdf_persistence.core.domain.media import JSON, JSON_LD, TURTLE
from rdf_persistence.persistence.services.generated.rp_persistence_services import (
    Filter,
    ListProjection,
    ListRequest,
)
from tests.scene import Scene
from tests.toy import ROLES
from tests.toy_service import ADA, DUNE_BODY, RITA, ToyService, body_of, nesting_shelf, principal_of

SLOTS_POLICY = Path(__file__).parents[1] / "fixtures" / "library" / "library.slots.policy.yaml"
SPEC = ("rp-access", "Protected slots are hidden from callers without access")
SPEC_SCENARIOS = {
    "A reader's answer holds no value of a protected slot": pytest.mark.spec(
        *SPEC, "a reader cannot see a protected slot"
    ),
    "A librarian is shown the protected slot": pytest.mark.spec(
        *SPEC, "a reader cannot see a protected slot"
    ),
    "A hidden slot takes its owned parts with it": pytest.mark.spec(
        *SPEC, "a hidden slot takes its owned parts with it"
    ),
    "A filter or a sort on a protected slot is refused": pytest.mark.spec(
        *SPEC, "a filter would reveal a protected value"
    ),
    "A referrer through a protected slot is not listed": pytest.mark.spec(
        *SPEC, "a referrer through a protected slot"
    ),
}

scenarios("protected_slots_read.feature")

PUBLISHED_ON = "2020-01-01"
NOTE_TYPE = URIRef("https://example.org/ns/library#Note")
GRAPH_FORMATS = {
    "the book as JSON": ("nt", JSON),
    "the book as JSON-LD": ("json-ld", JSON_LD),
    "the book as Turtle": ("turtle", TURTLE),
}
WHO = {"Ada": ADA, "Rita": RITA}


def policy_with(slot: str) -> AccessPolicy:
    """The slot policy file's policy, with a rule for ``Book.<slot>`` added when the file has none."""
    document = load_policy(SLOTS_POLICY)
    # the toy scene needs the toy roles (its librarian administers); the file's other roles come on top
    toy = load_role_definitions(ROLES)
    known = {role.role for role in toy}
    roles = [*toy, *(role for role in document.roles if role.role not in known)]
    document = document.model_copy(update={"roles": roles})
    if all(rule.slot_name != slot for rule in document.slots or []):
        extra = SlotRule(
            class_name="Book",
            slot_name=slot,
            reader_roles=["cataloguer"],
            modifier_roles=["librarian"],
        )
        document = document.model_copy(update={"slots": [*(document.slots or []), extra]})
    return AccessPolicy.from_document(document)  # the kit resolves its slot rules (kit_wiring)


class World:
    """One service, its library and the last answer."""

    def __init__(self, policy: AccessPolicy) -> None:
        self.loop = asyncio.new_event_loop()
        self.service = ToyService(rules=policy)
        self.lifespan = self.service.app.router.lifespan_context(self.service.app)
        self.http: httpx.AsyncClient = self.service.client()
        self.loop.run_until_complete(self.lifespan.__aenter__())
        self.scene = self.loop.run_until_complete(Scene.set_up(self.service, self.http))
        self.kit = self.service.kit
        self.iris: dict[str, str] = {}
        self.answer = ""
        self.refused = False

    def run(self, coroutine):
        return self.loop.run_until_complete(coroutine)

    def close(self) -> None:
        self.run(self.http.aclose())
        self.run(self.lifespan.__aexit__(None, None, None))
        self.loop.close()

    @property
    def tenant_id(self) -> str:
        return self.scene.tenant_iri.rsplit("/", 1)[-1]

    def path_of(self, kind: str, name: str) -> str:
        return f"{self.scene.tenant}/{kind}/{self.iris[name].rsplit('/', 1)[1]}"

    async def make(self, kind: str, name: str, body: dict) -> None:
        made = await self.http.post(
            f"{self.scene.tenant}/{kind}", json=body, headers=self.scene.headers(ADA)
        )
        assert made.status_code == 201, made.text
        self.iris[name] = made.json()["id"]

    # --- REST ---------------------------------------------------------------------------------------

    async def rest(self, who: str, path: str) -> str:
        tenant, headers = self.scene.tenant, self.scene.headers(WHO[who])
        if path in GRAPH_FORMATS:
            url, accept = self.path_of("books", "b1"), GRAPH_FORMATS[path][1]
        else:
            url, accept = {
                "the full listing": (f"{tenant}/books", JSON),
                "the summaries": (f"{tenant}/books?fields=label,published", JSON),
                "the lookup": (f"{tenant}/rp-lookup?text=Dune", JSON),
                "the author's referrers": (f"{self.path_of('authors', 'a1')}/referrers", JSON),
                "the shelf's members": (f"{self.path_of('shelves', 's1')}/members", JSON),
            }[path]
        sent = await self.http.get(url, headers={**headers, "Accept": accept})
        assert sent.status_code in (200, 400), f"{path} answered {sent.status_code}: {sent.text}"
        return sent.text

    # --- the checked session ------------------------------------------------------------------------

    async def session(self, who: str, path: str) -> str:
        kit, caller = self.kit, VerifiedCaller(principal=principal_of(WHO[who]), global_roles=None)
        if path in GRAPH_FORMATS:
            async with kit.caller_session(caller, self.tenant_id) as session:
                graph, _, _ = await session.get_graph(self.iris["b1"])
            return graph.serialize(format=GRAPH_FORMATS[path][0])
        if path == "the full listing":
            plan = kit.listings.plan(kit.listings.served_root("Book"), ListRequest())
            async with kit.caller_session(caller, self.tenant_id) as session:
                page = await session.catalogue.page(plan)
            return "".join(graph.serialize(format="nt") for _, graph in page.items)
        if path == "the summaries":
            return await self.summaries(caller)
        if path == "the lookup":
            return (await kit.lookup(self.tenant_id, caller, "Dune")).model_dump_json()
        authorised = await kit.require_principal(
            self.scene.tenant_iri, principal_of(WHO[who]), Action.READ, agent=None
        )
        async with kit.collaboration(authorised) as collaboration:
            if path == "the author's referrers":
                return (await collaboration.referrers(self.iris["a1"])).model_dump_json()
            return (await collaboration.members(self.iris["s1"])).model_dump_json()

    async def summaries(self, caller: VerifiedCaller) -> str:
        """A summary page as the listing route reads it: the fields the caller may read, then the page."""
        kit = self.kit
        root = kit.listings.served_root("Book")
        access = await kit.gate.tenant_access(caller, self.tenant_id, Action.READ)
        readable = kit.policy.readable_slots(caller, access, root)
        try:
            shown = checked_fields(kit.view, root, ["label", "published"], readable)
        except BadQuery as refusal:
            return str(refusal)
        plan = kit.listings.plan(root, ListRequest(fields=shown)).replaced(
            projection=ListProjection.SUMMARY,
            summary_predicates=kit.documents.summary_predicates(root, shown, readable),
        )
        async with kit.checked_session(caller, access) as session:
            page = await session.catalogue.page(plan)
        items = await kit.documents.summaries(page.items, root, fields=shown, readable=readable)
        return json.dumps(items, default=str)

    async def listing(self, who: str, asked: str, surface: str) -> bool:
        """Whether a listing of books ``asked`` for is refused as a bad query."""
        slot, value = ("published", PUBLISHED_ON)
        if surface == "REST":
            query = {
                "filtered on published": f"{slot}={value}",
                "sorted by published": "sort=published",
            }
            query = query.get(asked, "sort=label")
            sent = await self.http.get(
                f"{self.scene.tenant}/books?{query}", headers=self.scene.headers(WHO[who])
            )
            assert sent.status_code in (200, 400), f"the listing answered {sent.status_code}"
            return sent.status_code == 400
        request = {
            "filtered on published": ListRequest(filters=[Filter(slot=slot, value=value)]),
            "sorted by published": ListRequest(sort=slot),
            "sorted by label": ListRequest(sort="label"),
        }[asked]
        plan = self.kit.listings.plan(self.kit.listings.served_root("Book"), request)
        caller = VerifiedCaller(principal=principal_of(WHO[who]), global_roles=None)
        try:
            async with self.kit.caller_session(caller, self.tenant_id) as session:
                await session.catalogue.page(plan)
        except BadQuery:
            return True
        return False


@pytest.fixture
def worlds() -> Iterator[list[World]]:
    made: list[World] = []
    yield made
    for world in made:
        world.close()


# --- given ---------------------------------------------------------------------------------------


@given(
    parsers.re(
        r"a library under the slot policy file, where Book\.(?P<slot>\w+) is for cataloguers$"
    ),
    target_fixture="world",
)
def _library(worlds: list[World], slot: str) -> World:
    worlds.append(World(policy_with(slot)))
    return worlds[0]


@given(
    parsers.re(
        r'the book "b1" published on "(?P<day>[^"]+)", written by the author "a1" and held by the shelf "s1"$'
    )
)
def _stored(world: World, day: str) -> None:
    world.run(world.make("authors", "a1", {"label": "Herbert", "description": "An author."}))
    book = {**DUNE_BODY, "published": day, "written_by": world.iris["a1"]}
    world.run(world.make("books", "b1", book))
    shelf = body_of(nesting_shelf("s1", [world.iris["b1"]]))
    world.run(world.make("shelves", "s1", shelf))


# --- when ----------------------------------------------------------------------------------------

SURFACE = r"(?P<surface>REST|a checked session)"


@when(parsers.re(rf"(?P<who>Rita|Ada) reads (?P<path>.+) through {SURFACE}$"))
def _reads(world: World, who: str, path: str, surface: str) -> None:
    read = world.rest if surface == "REST" else world.session
    world.answer = world.run(read(who, path))


@when(parsers.re(rf"(?P<who>Rita|Ada) lists the books (?P<asked>.+) through {SURFACE}$"))
def _lists(world: World, who: str, asked: str, surface: str) -> None:
    world.refused = world.run(world.listing(who, asked, surface))


# --- then ----------------------------------------------------------------------------------------


@then(parsers.re(r'the answer holds no published value of the book "b1"$'))
def _holds_no_value(world: World) -> None:
    assert PUBLISHED_ON not in world.answer, f"the answer leaks the value: {world.answer[:300]}"


@then(parsers.re(r'the answer holds the published value of the book "b1"$'))
def _holds_the_value(world: World) -> None:
    assert PUBLISHED_ON in world.answer, f"the answer shows the value: {world.answer[:300]}"


@then(parsers.re(r"the answer holds (?P<notes>nothing|some) about notes$"))
def _notes(world: World, notes: str) -> None:
    graph = Graph().parse(data=world.answer, format="turtle")
    typed = set(graph.subjects(RDF.type, NOTE_TYPE))
    linked = {p for p in graph.predicates() if str(p).endswith("#note")}
    assert (not typed and not linked) is (notes == "nothing"), (
        f"the notes in the answer: parts {sorted(typed)}, links {sorted(linked)}"
    )


@then(parsers.re(r"the listing is (?P<outcome>refused|answered)$"))
def _outcome(world: World, outcome: str) -> None:
    assert world.refused is (outcome == "refused"), f"the listing was {outcome}"


@then(parsers.re(r'the book "b1" is (?P<listed>listed|not listed) among them$'))
def _listed(world: World, listed: str) -> None:
    assert (world.iris["b1"] in world.answer) is (listed == "listed"), (
        f"b1 {listed} in the referrers: {world.answer[:300]}"
    )
