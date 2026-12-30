"""The rows of ``graphql_parity.feature`` that comment and hand over work (graphql-rest-coverage D-16, INV-3).

A comment, a reply, an assign, a take, a drop, and who can be assigned. Each scenario that writes works
in two tenants of its own, so it changes nothing another row reads. ``tests.parity_world`` names this
module in ``STEP_MODULES``; its steps compare what the writes left and the refusals, and
``tests.parity_around`` has the step that compares a page.
"""

import json
from dataclasses import dataclass, field
from typing import Any

import pytest
from pytest_bdd import parsers, when
from rdflib.namespace import RDF

from rdf_persistence.access.adapters.generated.callers.rp_access_callers import AccountSummary
from rdf_persistence.schema.services import vocabulary as v
from rdf_persistence.testkit import FakeIdentity
from tests.parity_acts import SELECTED
from tests.parity_around import Asked
from tests.parity_data import Library
from tests.parity_runner import Outcome, Parity, bare
from tests.parity_writes import Left, _answered, _as_graph, _named, _statements
from tests.scene import Scene, grant_role
from tests.toy_service import ADA, RITA, principal_of
from tests.unit.api.graphql_writes import post
from tests.unit.api.transition_scene import assign

CAPABILITY = "rp-graphql-surface"
WRITES = "GraphQL writes comments and assignments"
SPEC_SCENARIOS = {
    "the same comments and assignments": [
        pytest.mark.spec(CAPABILITY, WRITES, "a comment is the HTTP API's comment"),
        pytest.mark.spec(CAPABILITY, WRITES, "take and drop"),
    ],
    "the same refusals of comments and assignments": [
        pytest.mark.spec(CAPABILITY, WRITES, "an assignment on an old version"),
        pytest.mark.spec(
            CAPABILITY,
            "A refused mutation carries the HTTP API's problem",
            "a refusal is the HTTP API's refusal",
        ),
    ],
    "who can be assigned": pytest.mark.spec(CAPABILITY, WRITES, "who can be assigned"),
    "who can be assigned is refused alike": pytest.mark.spec(
        CAPABILITY, WRITES, "who can be assigned"
    ),
}

CALLERS = {
    "a librarian": ADA,
    "a reader": RITA,
    "an assignee of a book": "pat",  # of dune, and a reviewer only as such
    "an editor with a Prohibition on a book": "ed",  # on dune
    "a caller with a right on one book only": "mia",  # on ulysses
}


@dataclass(frozen=True)
class Shared:
    """A write on the book dune: GraphQL's ``field``, and what REST's route of the same act is sent."""

    field: str
    sent: dict[str, Any] = field(default_factory=dict)
    problem: str = ""  # the slug, of a refused one
    outdated: bool = False

    @property
    def route(self) -> tuple[str, str]:
        """REST's method and the end of its path."""
        return {
            "rpComment": ("POST", "comments"),
            "rpAssign": ("PUT", "assignees"),
            "rpTake": ("POST", "assignees/self"),
            "rpDrop": ("DELETE", "assignees/self"),
        }[self.field]


_FOR_REVIEWERS = {"comment_audience": ["reviewer"]}
_TO_TWO = {"assigned_to": [principal_of(RITA), principal_of("wil")]}
DONE = {
    "a comment for reviewers": Shared(
        "rpComment",
        {"body_value": "See dune", "comment_references": ["<ulysses>"]} | _FOR_REVIEWERS,
    ),
    "a reply": Shared("rpComment", {"body_value": "Checked", "replies_to": "<question>"}),
    "an assignment to two others": Shared("rpAssign", _TO_TWO),
    "a take": Shared("rpTake"),
    "a drop": Shared("rpDrop"),
}
REFUSED = {
    "a comment": Shared("rpComment", {"body_value": "Mine"}, "forbidden"),
    "a reply to a comment for others": Shared(
        "rpComment", {"body_value": "Me too", "replies_to": "<question>"}, "not-found"
    ),
    "an assignment": Shared("rpAssign", _TO_TWO, "forbidden"),
    "an assignment with an old version": Shared("rpAssign", _TO_TWO, "conflict", outdated=True),
    "a take": Shared("rpTake", problem="forbidden"),
    "a drop": Shared("rpDrop", problem="forbidden"),
}
_COMMENT = (
    "id created creator has_target body_value motivated_by comment_audience comment_references"
    " replies_to from_state_iri to_state_iri fields"
)


# --- the tenants ------------------------------------------------------------------------------------


async def _two_tenants(parity: Parity) -> Parity:
    """Two new tenants of ``parity``'s service, whose book dune is assigned to pat and has a comment for reviewers."""
    libraries = []
    for _ in range(2):
        scene = await Scene.set_up(parity.service, parity.http)
        library = Library(scene, {"dune": scene.book_iri})
        await library.fill()
        await library.grant()
        for role in ("reader", "reviewer"):  # a reviewer annotates as an assignee only
            await grant_role(scene, "pat", role)
        assigned = await assign(scene, ADA, [principal_of("pat")], scene.book_etag)
        assert assigned.status_code == 200, assigned.text
        path = f"books/{scene.book_iri.rsplit('/', 1)[1]}/comments"
        await library.make("question", path, body_value="Is it so?", **_FOR_REVIEWERS)
        libraries.append(library)
    world = Parity(parity.service, parity.http, libraries)
    world.run = parity.run
    return world


# --- the writes -------------------------------------------------------------------------------------

_Said = tuple[dict[str, Any] | None, dict[str, Any] | None]


async def _by_rest(scene: Scene, who: str, act: Shared, sent: Any, version: str) -> _Said:
    method, path = act.route
    match = {"If-Match": f'"{version}"'} if act.field == "rpAssign" else {}
    answer = await scene.http.request(
        method, f"{scene.book}/{path}", json=sent or None, headers=scene.headers(who, **match)
    )
    return (answer.json(), None) if answer.is_success else (None, answer.json())


async def _by_graphql(scene: Scene, who: str, act: Shared, sent: Any, version: str) -> _Said:
    """The answer without ``version``, which is checked here, or the problem."""
    variables, declared = {"id": scene.book_iri}, "$id: ID!"
    if act.field == "rpComment":
        variables["input"], declared = sent, f"{declared}, $input: RpCommentRequest!"
    if act.field == "rpAssign":
        variables |= {"version": version, **sent}
        declared += ", $version: String!, $assigned_to: [ID!]!"
    args = ", ".join(f"{name}: ${name}" for name in variables)
    keys = (
        _COMMENT
        if act.field == "rpComment"
        else f"version ... on Book {{ {SELECTED['books'][1]} }}"
    )
    query = f"mutation({declared}) {{ {act.field}({args}) {{ {keys} }} }}"
    answer = await post(scene, query, headers=scene.headers(who), **variables)
    found = answer["data"][act.field]
    if found is None:
        (error,) = answer["errors"]
        assert error["path"] == [act.field], error
        return None, error["extensions"]["problem"]
    assert "errors" not in answer, answer
    if act.field != "rpComment":
        now = await scene.http.get(scene.book, headers=scene.headers(ADA))
        assert found.pop("version") == now.headers["etag"].strip('"'), "the version it left"
    return found, None


async def _written(parity: Parity, who: str, act: Shared) -> tuple[Shared, Left, Left]:
    """``act`` over the HTTP API in one new tenant, and over GraphQL in another."""
    world = await _two_tenants(parity)
    both = []
    for library, write in ((world.first, _by_rest), (world.second, _by_graphql)):
        scene = library.scene
        book = await scene.http.get(scene.book, headers=scene.headers(ADA))
        version = scene.book_etag if act.outdated else book.headers["etag"]
        sent = json.loads(world.filled(library, json.dumps(act.sent)))
        before = await _statements(world, library)
        answer, problem = await write(scene, who, act, sent, version.strip('"'))
        after = await _statements(world, library)
        added = after - before
        started = {row[1] for row in added if row[2] == v.ACTIVITY_STARTED}
        if problem:
            problem.pop("instance", None)
        both.append(
            Left(
                answer and _answered(world, answer),
                problem and json.loads(_named(world, json.dumps(problem))),
                _as_graph(world, added),
                _as_graph(world, before - after),
                sorted(
                    tuple(sorted(str(o) for _, s, p, o in added if s == node and p == RDF.type))
                    for node in started
                ),
            )
        )
    return act, both[0], both[1]


@when(
    parsers.re(rf"(?P<caller>{'|'.join(CALLERS)}) makes (?P<act>.+) on a book over both surfaces$"),
    target_fixture="written",
)
def _makes(parity: Parity, caller: str, act: str) -> tuple[Shared, Left, Left]:
    return parity.run(_written(parity, CALLERS[caller], DONE[act]))


@when(
    parsers.re(
        rf"(?P<caller>{'|'.join(CALLERS)}) attempts (?P<act>.+) on a book over both surfaces$"
    ),
    target_fixture="written",
)
def _attempts(parity: Parity, caller: str, act: str) -> tuple[Shared, Left, Left]:
    return parity.run(_written(parity, CALLERS[caller], REFUSED[act]))


# --- who can be assigned ----------------------------------------------------------------------------


async def _assignable(world: Parity, who: str) -> tuple[Outcome, Outcome]:
    """The page in either tenant of the parity world, which no row here changes."""

    def said(page: dict[str, Any]) -> Outcome:
        found = world.named(page)
        items = [bare(item) for item in found.pop("principals")]
        return Outcome(items=items, pages=[bare(found)])

    def refused(problem: dict[str, Any]) -> Outcome:
        return Outcome(problem=world.named({k: v for k, v in problem.items() if k != "instance"}))

    by_http = await world.get(world.first, who, "rp-assignable")
    rest = (said if by_http.is_success else refused)(by_http.json())
    keys = "principals { principal display_name tenant_roles } total limit offset caller names_read"
    answer = await world.post(world.second, who, f"{{ rpAssignable {{ {keys} }} }}")
    page = answer["data"]["rpAssignable"]
    if page is None:
        (error,) = answer["errors"]
        return rest, refused(error["extensions"]["problem"])
    assert "errors" not in answer, answer
    return rest, said(page)


@when(
    parsers.re(rf"(?P<caller>{'|'.join(CALLERS)}) asks both surfaces who can be assigned$"),
    target_fixture="asked",
)
def _asks_who(parity: Parity, caller: str, monkeypatch: pytest.MonkeyPatch) -> Asked:
    ada = AccountSummary(account_id=ADA, user_name=ADA, active=True)
    named = FakeIdentity([ada], names={ADA: "Ada Lovelace"})
    monkeypatch.setattr(parity.service.kit, "identity", named)
    rest, graphql = parity.run(_assignable(parity, CALLERS[caller]))
    return Asked(rest, graphql, found=(4, None))  # ada, ed, rita and wil read the tenant
