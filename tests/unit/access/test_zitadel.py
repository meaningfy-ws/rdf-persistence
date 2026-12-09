"""ZitadelIdentity request building, answer reading and error mapping, with no network (httpx.MockTransport)."""

import json
import logging
import re
from collections.abc import Callable
from pathlib import Path

import httpx
import pytest

from rdf_persistence.access.adapters import zitadel as zitadel_adapter
from rdf_persistence.access.adapters.generated.settings.rp_access_settings import DirectorySettings
from rdf_persistence.access.adapters.zitadel import ZitadelIdentity
from rdf_persistence.core.domain.exceptions import IdentityUnavailable, NotFound
from rdf_persistence.testkit import zitadel as zitadel_testkit
from tests.logs import attributes, records_of

pytestmark = pytest.mark.spec("rp-identity", "Accounts are administered through the identity port")

ISSUER = "http://zitadel.test"
ORG, PROJECT = "org-1", "prj-1"
JSON = "application/json"


class Recorder:
    """A MockTransport handler that records each request and answers by method and path."""

    def __init__(
        self, routes: dict[tuple[str, str], httpx.Response | Callable[[], httpx.Response]]
    ):
        self.sent: list[httpx.Request] = []
        self._routes = routes

    def __call__(self, request: httpx.Request) -> httpx.Response:
        self.sent.append(request)
        route = self._routes.get((request.method, request.url.path))
        if route is None:
            return httpx.Response(404, text="no route in the test")
        return route() if callable(route) else route

    def body(self, index: int = 0) -> dict:
        return json.loads(self.sent[index].content)

    def calls(self) -> list[str]:
        return [f"{r.method} {r.url.path}" for r in self.sent]


def identity_answering(routes) -> tuple[ZitadelIdentity, Recorder]:
    recorder = Recorder(routes)
    client = ZitadelIdentity(
        ISSUER, "service-token", ORG, PROJECT, transport=httpx.MockTransport(recorder)
    )
    return client, recorder


def answer(text: str = "{}", status: int = 200) -> httpx.Response:
    return httpx.Response(status, text=text, headers={"content-type": JSON})


def human(user_id: str = "u1", email: str = "ann@example.org", state: str = "USER_STATE_ACTIVE"):
    return (
        f'{{"userId":"{user_id}","state":"{state}","username":"{email}",'
        f'"human":{{"email":{{"email":"{email}","isVerified":true}}}}}}'
    )


def machine(user_id: str = "u2", name: str = "bot", state: str = "USER_STATE_ACTIVE"):
    return f'{{"userId":"{user_id}","state":"{state}","username":"{name}","machine":{{"name":"{name}"}}}}'


def users(*found: str) -> httpx.Response:
    return answer(f'{{"result":[{",".join(found)}]}}')


def grant(grant_id: str, user_id: str, *roles: str) -> str:
    keys = ",".join(f'"{r}"' for r in roles)
    return f'{{"id":"{grant_id}","userId":"{user_id}","roleKeys":[{keys}]}}'


def grants(*found: str) -> httpx.Response:
    return answer(f'{{"result":[{",".join(found)}]}}')


def user_answer(
    user_id: str = "u1", owner: str = ORG, state: str = "USER_STATE_ACTIVE"
) -> httpx.Response:
    """The answer to reading one user: the user, with the organisation that owns it."""
    user = {
        "userId": user_id,
        "state": state,
        "username": "ann",
        "details": {"resourceOwner": owner},
    }
    return answer(json.dumps({"user": user}))


def one_after_another(*answers: httpx.Response) -> Callable[[], httpx.Response]:
    queue = iter(answers)
    return lambda: next(queue)


USERS, GRANTS = ("POST", "/v2/users"), ("POST", "/management/v1/users/grants/_search")
USER_1 = ("GET", "/v2/users/u1")
USER_1_GRANTS = ("POST", "/management/v1/users/u1/grants")
DEACTIVATE_1, REACTIVATE_1 = (
    ("POST", "/v2/users/u1/deactivate"),
    ("POST", "/v2/users/u1/reactivate"),
)
GRANT_G1 = ("PUT", "/management/v1/users/u1/grants/g1")
GRANT_G1_GONE = ("DELETE", "/management/v1/users/u1/grants/g1")


# --- reading -----------------------------------------------------------------


async def test_find_by_email_asks_for_the_exact_email_in_the_organisation_with_the_service_token():
    client, recorder = identity_answering({USERS: users(human()), GRANTS: grants()})
    await client.find_by_email("ann@example.org")
    request = recorder.sent[0]
    assert request.headers["authorization"] == "Bearer service-token", "the service token"
    assert request.headers["x-zitadel-orgid"] == ORG, "the organisation"
    queries = recorder.body()["queries"]
    assert {"organizationIdQuery": {"organizationId": ORG}} in queries, "scoped to the organisation"
    assert {
        "emailQuery": {"emailAddress": "ann@example.org", "method": "TEXT_QUERY_METHOD_EQUALS"}
    } in queries, "an exact match"


async def test_find_by_email_returns_the_account_with_its_roles_in_the_project():
    client, recorder = identity_answering(
        {USERS: users(human()), GRANTS: grants(grant("g1", "u1", "admin", "auditor"))}
    )
    account = await client.find_by_email("ann@example.org")
    assert account.account_id == "u1", "the account carries the server's id"
    assert account.user_name == "ann@example.org", "the account carries its user name"
    assert account.email == "ann@example.org", "the account carries its email"
    assert account.active is True, "active"
    assert account.global_roles == ["admin", "auditor"], (
        "the account carries the roles granted in the project"
    )
    grant_queries = recorder.body(1)["queries"]
    assert {"projectIdQuery": {"projectId": PROJECT}} in grant_queries, "this project's grants only"
    assert {"userIdQuery": {"userId": "u1"}} in grant_queries, "this account's grants only"


def named_human(user_id: str, display: str, email: str = "ann@example.org") -> str:
    return (
        f'{{"userId":"{user_id}","state":"USER_STATE_ACTIVE","username":"{email}",'
        f'"human":{{"email":{{"email":"{email}"}},"profile":{{"displayName":"{display}"}}}}}}'
    )


@pytest.mark.spec(
    "rp-identity",
    "Accounts are administered through the identity port",
    "display names in one call",
)
async def test_display_names_is_one_search_by_ids_and_answers_the_profile_or_the_machine_name():
    found = users(named_human("u1", "Ann Smith"), machine("u2", "ci-bot"), human("u3"))
    client, recorder = identity_answering({USERS: found})
    names = await client.display_names(["u1", "u2", "u3", "u4"])
    assert names == {"u1": "Ann Smith", "u2": "ci-bot"}, (
        "a person by display name, a machine by name; no profile name, no machine: left out, "
        "never the user name or the email"
    )
    assert recorder.calls() == ["POST /v2/users"], "one search"
    queries = recorder.body()["queries"]
    assert {"organizationIdQuery": {"organizationId": ORG}} in queries, "in the organisation"
    assert {"inUserIdsQuery": {"userIds": ["u1", "u2", "u3", "u4"]}} in queries, "by the ids"


async def test_display_names_of_no_ids_sends_nothing():
    client, recorder = identity_answering({})
    assert await client.display_names([]) == {}, "no names"
    assert recorder.sent == [], "no request"


async def test_display_names_when_zitadel_is_down_is_identity_unavailable():
    client, _ = identity_answering({USERS: answer(status=500)})
    with pytest.raises(IdentityUnavailable):
        await client.display_names(["u1"])


async def test_display_names_when_the_search_answers_404_is_identity_unavailable():
    client, _ = identity_answering({USERS: answer(status=404)})
    with pytest.raises(IdentityUnavailable):
        await client.display_names(["u1"])


async def test_find_by_email_with_no_match_is_not_found():
    client, _ = identity_answering({USERS: users()})
    with pytest.raises(NotFound):
        await client.find_by_email("nobody@example.org")


@pytest.mark.spec(
    "rp-identity", "Accounts are administered through the identity port", confidence="medium"
)
@pytest.mark.parametrize(
    ("state", "active"),
    # Class: `state is ACTIVE`; INACTIVE and LOCKED stand for every non-active state.
    [
        ("USER_STATE_ACTIVE", True),
        ("USER_STATE_INACTIVE", False),
        ("USER_STATE_LOCKED", False),
    ],
)
async def test_only_an_active_user_is_an_active_account(state, active):
    """TC-32: a state the enum names is read; ``active`` is true for the active one only."""
    client, _ = identity_answering({USERS: users(human(state=state)), GRANTS: grants()})
    assert (await client.find_by_email("ann@example.org")).active is active, (
        "an account is active only when its user is active"
    )


@pytest.mark.spec(
    "rp-identity", "Accounts are administered through the identity port", confidence="medium"
)
async def test_a_state_outside_the_six_is_an_unreadable_answer():
    """TC-32: ``USER_STATE_NEW_ONE`` is not a Zitadel v2 state; the answer is unreadable."""
    client, _ = identity_answering(
        {USERS: users(human(state="USER_STATE_NEW_ONE")), GRANTS: grants()}
    )
    with pytest.raises(IdentityUnavailable, match="unreadable"):
        await client.find_by_email("ann@example.org")


async def test_list_accounts_joins_each_account_with_its_roles_and_has_no_email_for_a_service_account():
    client, recorder = identity_answering(
        {USERS: users(human(), machine()), GRANTS: grants(grant("g1", "u2", "admin"))}
    )
    accounts = await client.list_accounts()
    assert [(a.user_name, a.email, a.global_roles) for a in accounts] == [
        ("ann@example.org", "ann@example.org", None),
        ("bot", None, ["admin"]),
    ], "each account is joined to its roles and a service account has no email"
    assert recorder.calls() == ["POST /v2/users", "POST /management/v1/users/grants/_search"], (
        "the roles are fetched with one search for all accounts"
    )


async def test_list_accounts_reads_every_page():
    page = 100
    pages = iter(
        [
            users(*(human(f"u{n}", f"u{n}@example.org") for n in range(page))),
            users(human("last", "last@example.org")),
        ]
    )
    client, recorder = identity_answering({USERS: lambda: next(pages), GRANTS: grants()})
    accounts = await client.list_accounts()
    assert len(accounts) == page + 1, "both pages"
    assert [recorder.body(i)["query"]["offset"] for i in (0, 1)] == [0, page], "the second page"


@pytest.mark.spec(
    "rp-settings",
    "Deployment values are generated settings with today's defaults",
    confidence="medium",
)
async def test_the_page_size_is_the_directory_settings_page_size():
    """TC-33: a page size of 2 over 5 users: 3 user requests (2, 2, 1), 5 accounts."""
    everyone = [human(f"u{n}", f"u{n}@example.org") for n in range(5)]
    pages = iter([users(*everyone[:2]), users(*everyone[2:4]), users(*everyone[4:])])
    recorder = Recorder({USERS: lambda: next(pages), GRANTS: grants()})
    client = ZitadelIdentity(
        ISSUER,
        "service-token",
        ORG,
        PROJECT,
        directory=DirectorySettings(page_size=2),
        transport=httpx.MockTransport(recorder),
    )
    accounts = await client.list_accounts()
    user_requests = [i for i, call in enumerate(recorder.calls()) if call == "POST /v2/users"]
    assert len(user_requests) == 3, "three requests for five users at two a page"
    assert {recorder.body(i)["query"]["limit"] for i in user_requests} == {2}, "two a page"
    assert len(accounts) == 5, "every user is an account"


# --- changing ----------------------------------------------------------------


@pytest.mark.parametrize(
    ("method", "action"), [("disable", "deactivate"), ("enable", "reactivate")]
)
async def test_disable_and_enable_post_to_the_users_state_endpoints(method, action):
    client, recorder = identity_answering(
        {USER_1: user_answer(), ("POST", f"/v2/users/u1/{action}"): answer()}
    )
    await getattr(client, method)("u1")
    assert recorder.calls() == ["GET /v2/users/u1", f"POST /v2/users/u1/{action}"], (
        "the account is read first, then changed"
    )


@pytest.mark.parametrize(
    ("method", "action"), [("disable", "deactivate"), ("enable", "reactivate")]
)
async def test_disabling_or_enabling_an_account_already_in_that_state_is_harmless(method, action):
    refusal = answer('{"code":9,"message":"already in that state"}', status=400)
    state = "USER_STATE_INACTIVE" if method == "disable" else "USER_STATE_ACTIVE"
    client, _ = identity_answering(
        {
            USER_1: one_after_another(user_answer(), user_answer(state=state)),
            ("POST", f"/v2/users/u1/{action}"): refusal,
        }
    )
    await getattr(client, method)("u1")


@pytest.mark.parametrize("method", ["disable", "enable"])
async def test_disabling_or_enabling_an_unknown_account_is_not_found(method):
    client, _ = identity_answering({})
    with pytest.raises(NotFound):
        await getattr(client, method)("missing")


async def test_the_first_global_role_creates_the_project_grant():
    client, recorder = identity_answering(
        {USER_1: user_answer(), GRANTS: grants(), USER_1_GRANTS: answer()}
    )
    await client.grant_global_role("u1", "admin")
    assert recorder.calls()[-1] == "POST /management/v1/users/u1/grants", (
        "the first role creates a project grant"
    )
    assert recorder.body(-1) == {"projectId": PROJECT, "roleKeys": ["admin"]}, (
        "the grant names the project and the role"
    )


async def test_another_global_role_extends_the_existing_grant():
    client, recorder = identity_answering(
        {USER_1: user_answer(), GRANTS: grants(grant("g1", "u1", "admin")), GRANT_G1: answer()}
    )
    await client.grant_global_role("u1", "auditor")
    assert recorder.body(-1) == {"roleKeys": ["admin", "auditor"]}, (
        "another role extends the existing grant"
    )


async def test_granting_a_role_the_account_holds_changes_nothing():
    client, recorder = identity_answering(
        {USER_1: user_answer(), GRANTS: grants(grant("g1", "u1", "admin"))}
    )
    await client.grant_global_role("u1", "admin")
    assert "PUT" not in {r.method for r in recorder.sent}, "no update"


async def test_granting_a_role_the_project_lacks_is_not_found():
    refusal = answer('{"code":9,"message":"Errors.Project.Role.NotFound"}', status=400)
    client, _ = identity_answering(
        {USER_1: user_answer(), GRANTS: grants(), USER_1_GRANTS: refusal}
    )
    with pytest.raises(NotFound, match="role"):
        await client.grant_global_role("u1", "nosuch")


async def test_removing_one_of_several_roles_keeps_the_others():
    client, recorder = identity_answering(
        {
            USER_1: user_answer(),
            GRANTS: grants(grant("g1", "u1", "admin", "auditor")),
            GRANT_G1: answer(),
        }
    )
    await client.remove_global_role("u1", "admin")
    assert recorder.body(-1) == {"roleKeys": ["auditor"]}, (
        "removing one of several roles keeps the others"
    )


async def test_removing_the_last_role_deletes_the_grant():
    client, recorder = identity_answering(
        {USER_1: user_answer(), GRANTS: grants(grant("g1", "u1", "admin")), GRANT_G1_GONE: answer()}
    )
    await client.remove_global_role("u1", "admin")
    assert recorder.calls()[-1] == "DELETE /management/v1/users/u1/grants/g1", (
        "removing the last role deletes the grant"
    )


@pytest.mark.parametrize("held", [(), ("auditor",)], ids=["no grant", "other role only"])
async def test_removing_a_role_the_account_lacks_changes_nothing(held):
    found = (grant("g1", "u1", *held),) if held else ()
    client, recorder = identity_answering({USER_1: user_answer(), GRANTS: grants(*found)})
    await client.remove_global_role("u1", "admin")
    assert {r.method for r in recorder.sent} == {"GET", "POST"}, "only reads"


@pytest.mark.parametrize("method", ["grant_global_role", "remove_global_role"])
async def test_a_role_change_on_an_unknown_account_is_not_found(method):
    client, _ = identity_answering({})
    with pytest.raises(NotFound):
        await getattr(client, method)("missing", "admin")


@pytest.mark.parametrize(
    ("method", "action", "state"),
    # Class: `state != wanted`, one per direction, since each direction has its own wanted state.
    [
        ("disable", "deactivate", "USER_STATE_ACTIVE"),
        ("enable", "reactivate", "USER_STATE_INACTIVE"),
    ],
)
async def test_a_refused_state_change_that_left_another_state_fails(method, action, state):
    refusal = answer('{"code":9,"message":"Errors.User.NotFound"}', status=400)
    client, _ = identity_answering(
        {
            USER_1: one_after_another(user_answer(), user_answer(state=state)),
            ("POST", f"/v2/users/u1/{action}"): refusal,
        }
    )
    with pytest.raises(IdentityUnavailable):
        await getattr(client, method)("u1")


# --- an account is one of this organisation, with a valid id -----------------

ACCOUNT_CHANGES = {
    "disable": ("u1",),
    "enable": ("u1",),
    "grant_global_role": ("u1", "admin"),
    "remove_global_role": ("u1", "admin"),
}


@pytest.mark.spec(
    "rp-identity", "Accounts are administered through the identity port", confidence="medium"
)
@pytest.mark.parametrize("method", ACCOUNT_CHANGES)
@pytest.mark.parametrize("account_id", ["", " ", "a b", "../x", "u1/grants", "u1?x=1"])
async def test_an_account_id_that_is_not_an_id_is_refused_before_any_request(method, account_id):
    client, recorder = identity_answering({})
    arguments = (account_id, *ACCOUNT_CHANGES[method][1:])
    with pytest.raises(NotFound):
        await getattr(client, method)(*arguments)
    assert recorder.sent == [], "nothing was sent"


@pytest.mark.spec(
    "rp-identity", "Accounts are administered through the identity port", confidence="medium"
)
@pytest.mark.parametrize("method", ACCOUNT_CHANGES)
async def test_an_account_of_another_organisation_is_not_found_and_left_alone(method):
    client, recorder = identity_answering({USER_1: user_answer(owner="other-org")})
    with pytest.raises(NotFound):
        await getattr(client, method)(*ACCOUNT_CHANGES[method])
    assert recorder.calls() == ["GET /v2/users/u1"], "it was read, and that was all"


@pytest.mark.spec(
    "rp-identity", "Accounts are administered through the identity port", confidence="medium"
)
async def test_an_account_whose_owner_is_not_reported_is_not_found():
    client, _ = identity_answering(
        {USER_1: answer('{"user":{"userId":"u1","state":"USER_STATE_ACTIVE","username":"a"}}')}
    )
    with pytest.raises(NotFound):
        await client.disable("u1")


@pytest.mark.spec(
    "rp-identity", "Accounts are administered through the identity port", confidence="medium"
)
async def test_only_the_grants_of_the_account_count():
    victim = grant("g9", "victim", "reader")
    client, recorder = identity_answering(
        {USER_1: user_answer(), GRANTS: grants(victim), USER_1_GRANTS: answer()}
    )
    await client.grant_global_role("u1", "admin")
    assert recorder.calls()[-1] == "POST /management/v1/users/u1/grants", (
        "a grant of another user is not extended"
    )
    client, recorder = identity_answering({USER_1: user_answer(), GRANTS: grants(victim)})
    await client.remove_global_role("u1", "reader")
    assert {r.method for r in recorder.sent} == {"GET", "POST"}, (
        "another user's grant is not touched"
    )


@pytest.mark.spec(
    "rp-identity", "Accounts are administered through the identity port", confidence="medium"
)
async def test_the_listing_of_an_account_ignores_the_grants_of_others():
    client, _ = identity_answering(
        {USERS: users(human()), GRANTS: grants(grant("g9", "victim", "admin"))}
    )
    assert (await client.find_by_email("ann@example.org")).global_roles is None, (
        "the grants of other users are ignored"
    )


# --- the slugs of the test fixtures are not the adapter's ---------------------


@pytest.mark.spec(none="design decision DEC-8")
@pytest.mark.parametrize("name", ["PROJECTS", "MACHINE_USERS", "OWN_ORGANISATION", "TOKEN_PATH"])
def test_the_fixture_slugs_live_in_the_testkit_and_not_in_the_adapters(name):
    """TC-34 (DEC-8): the management paths only the test fixtures use are not in ``adapters/``."""
    adapters = Path(zitadel_adapter.__file__).parent
    holders = [p.name for p in adapters.rglob("*.py") if re.search(rf"\b{name}\b", p.read_text())]
    assert holders == [], f"{name} is still in {holders}"
    assert hasattr(zitadel_testkit, name), f"{name} is not in the testkit"


# --- what stays out of messages and logs ------------------------------------


@pytest.mark.spec(
    "rp-identity", "Accounts are administered through the identity port", confidence="medium"
)
async def test_the_email_is_not_in_the_error():
    client, _ = identity_answering({USERS: users()})
    with pytest.raises(NotFound) as caught:
        await client.find_by_email("nobody@example.org")
    assert "nobody@example.org" not in str(caught.value), "an address is personal data"


@pytest.mark.spec(
    "rp-identity", "Accounts are administered through the identity port", confidence="medium"
)
async def test_a_failure_logs_the_status_and_no_body(caplog):
    client, _ = identity_answering(
        {USERS: answer("body-with-secrets nobody@example.org", status=500)}
    )
    with caplog.at_level(logging.DEBUG), pytest.raises(IdentityUnavailable):
        await client.find_by_email("nobody@example.org")
    [record] = records_of(caplog, "identity-error")  # TC-20
    assert record.levelno == logging.DEBUG
    assert record.getMessage() == "the identity provider answered an error"
    assert attributes(record) == {
        "rp.step": "identity-error",
        "http.response.status_code": 500,
    }, "the status is logged"
    assert "body-with-secrets" not in caplog.text, "the body is in no record"
    assert "body-with-secrets" not in str([vars(r) for r in caplog.records])


# --- failures ----------------------------------------------------------------

CALLS = {
    "find_by_email": ("ann@example.org",),
    "list_accounts": (),
    "disable": ("u1",),
    "enable": ("u1",),
    "grant_global_role": ("u1", "admin"),
    "remove_global_role": ("u1", "admin"),
}


@pytest.mark.spec(
    "rp-identity", "Accounts are administered through the identity port", confidence="medium"
)
@pytest.mark.parametrize("method", CALLS)
# Class: the `not response.is_success` branch of _send; 500 and 401 are the two the name gives.
@pytest.mark.parametrize("status", [500, 401])
async def test_a_server_error_or_a_refused_service_token_is_identity_unavailable(method, status):
    transport = httpx.MockTransport(lambda request: answer(status=status))
    client = ZitadelIdentity(ISSUER, "t", ORG, PROJECT, transport=transport)
    with pytest.raises(IdentityUnavailable):
        await getattr(client, method)(*CALLS[method])


@pytest.mark.spec(
    "rp-identity", "Accounts are administered through the identity port", confidence="medium"
)
@pytest.mark.parametrize("method", CALLS)
async def test_an_unreachable_provider_is_identity_unavailable(method):
    def refuse(request: httpx.Request) -> httpx.Response:
        raise httpx.ConnectError("refused", request=request)

    client = ZitadelIdentity(ISSUER, "t", ORG, PROJECT, transport=httpx.MockTransport(refuse))
    with pytest.raises(IdentityUnavailable):
        await getattr(client, method)(*CALLS[method])


@pytest.mark.spec(
    "rp-identity", "Accounts are administered through the identity port", confidence="medium"
)
@pytest.mark.parametrize("text", ["not json", '{"result":"no"}', '{"result":[{"userId":1}]}'])
async def test_an_unreadable_answer_is_identity_unavailable(text):
    client, _ = identity_answering({USERS: answer(text)})
    with pytest.raises(IdentityUnavailable):
        await client.find_by_email("ann@example.org")


@pytest.mark.spec(
    "rp-identity", "Accounts are administered through the identity port", confidence="medium"
)
async def test_the_service_token_is_not_in_the_error():
    client, _ = identity_answering({USERS: answer(status=401)})
    with pytest.raises(IdentityUnavailable) as caught:
        await client.find_by_email("ann@example.org")
    assert "service-token" not in str(caught.value), "the token stayed out of the message"
