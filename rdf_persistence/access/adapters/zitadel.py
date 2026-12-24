"""The Zitadel implementation of the ``Identity`` port, over the v2 user API and the management API.

A global role is a role of the configured project, granted to the user (a user grant); the roles
claim of a token carries them (``access-control.adoc#identity``).
"""

import logging
from collections.abc import Callable, Sequence
from http import HTTPMethod, HTTPStatus
from urllib.parse import quote

import httpx
from pydantic import BaseModel, ValidationError

from rdf_persistence.access.adapters.generated.callers.rp_access_callers import AccountSummary
from rdf_persistence.access.adapters.generated.rp_access_adapters import (
    BadRequestMeans,
    ZitadelEmailQuery,
    ZitadelGrantPage,
    ZitadelGrantRequest,
    ZitadelInUserIdsQuery,
    ZitadelOrganisationQuery,
    ZitadelProjectQuery,
    ZitadelQuery,
    ZitadelSearch,
    ZitadelUser,
    ZitadelUserAnswer,
    ZitadelUserGrant,
    ZitadelUserPage,
    ZitadelUserQuery,
    ZitadelUserState,
    ZitadelWindow,
)
from rdf_persistence.access.adapters.generated.settings.rp_access_settings import DirectorySettings
from rdf_persistence.core.adapters._http import HttpAdapter, json_body
from rdf_persistence.core.adapters.generated.rp_core_adapters import HttpSettings, LogContext
from rdf_persistence.core.adapters.telemetry import log_extra
from rdf_persistence.core.domain.exceptions import IdentityUnavailable, NotFound

ORG_HEADER = "x-zitadel-orgid"
USERS = "/v2/users"
MANAGEMENT = "/management/v1"
USER_GRANT_SEARCH = f"{MANAGEMENT}/users/grants/_search"
UNREADABLE = "Zitadel answered with something unreadable"

log = logging.getLogger(__name__)


def zitadel_roles_claim(project_id: str) -> str:
    """The claim that holds a project's roles in a token: Zitadel names it after the project."""
    return f"urn:zitadel:iam:org:project:{project_id}:roles"


def _summary(user: ZitadelUser, roles: list[str]) -> AccountSummary:
    email = user.human.email.email if user.human and user.human.email else None
    return AccountSummary(
        account_id=user.userId,
        user_name=user.username,
        email=email,
        active=user.state == ZitadelUserState.USER_STATE_ACTIVE,
        global_roles=roles or None,
    )


def _display_name(user: ZitadelUser) -> str | None:
    """A person's display name, else a service account's name; never the user name or the email."""
    if user.human and user.human.profile and user.human.profile.displayName:
        return user.human.profile.displayName
    return user.machine.name if user.machine and user.machine.name else None


def _user_path(account_id: str, *rest: str) -> str:
    return "/".join([USERS, quote(account_id, safe=""), *rest])


def _checked(account_id: str) -> str:
    """``account_id`` if it has the shape of an id, else ``NotFound``: nothing is sent for a value that cannot be one."""
    try:
        ZitadelUserQuery(userId=account_id)
    except ValidationError:
        raise NotFound("no such account") from None
    return account_id


def user_grant_path(user_id: str, *rest: str) -> str:
    """The management path of a user's grants, or of one grant."""
    return "/".join([MANAGEMENT, "users", quote(user_id, safe=""), "grants", *rest])


def _users_in(response: httpx.Response) -> list[ZitadelUser]:
    return _read(ZitadelUserPage, response).result or []


def _grants_in(response: httpx.Response) -> list[ZitadelUserGrant]:
    return _read(ZitadelGrantPage, response).result or []


def _read[M: BaseModel](model: type[M], response: httpx.Response) -> M:
    try:
        return model.model_validate_json(response.content)
    except ValidationError as error:
        raise IdentityUnavailable(UNREADABLE) from error


class ZitadelIdentity(HttpAdapter):
    """An ``Identity`` over a Zitadel instance, authenticated with a service token.

    Args:
        issuer: The base URL of the instance.
        service_token: A token of a machine user allowed to administer the organisation.
        organisation_id: The organisation whose accounts are administered.
        project_id: The project whose roles are the global roles.
        http: The client's timeouts; the defaults of ``HttpSettings`` if none.
        directory: How the user directory is paged; the defaults of ``DirectorySettings`` if none.
    """

    service = "Zitadel"
    unavailable = IdentityUnavailable

    def __init__(  # noqa: PLR0913 -- the instance, its organisation and project, and the settings groups
        self,
        issuer: str,
        service_token: str,
        organisation_id: str,
        project_id: str,
        *,
        transport: httpx.AsyncBaseTransport | None = None,
        http: HttpSettings | None = None,
        directory: DirectorySettings | None = None,
    ) -> None:
        super().__init__(
            base_url=issuer,
            headers={"Authorization": f"Bearer {service_token}", ORG_HEADER: organisation_id},
            transport=transport,
            http=http,
        )
        self._organisation_id = organisation_id
        self._project_id = project_id
        self._page_size = (directory or DirectorySettings()).page_size

    async def _send(
        self,
        method: HTTPMethod,
        path: str,
        body: BaseModel | None = None,
        *,
        bad_request: BadRequestMeans = BadRequestMeans.FAILURE,
    ) -> httpx.Response:
        """Send a request and map the failures; ``bad_request`` says what a 400 means to this call."""
        response = await self.request(method, path, **json_body(body))
        status = response.status_code
        if status == HTTPStatus.NOT_FOUND:
            raise NotFound(f"Zitadel answered 404 for {path}")
        if status == HTTPStatus.BAD_REQUEST and bad_request == BadRequestMeans.ALREADY_DONE:
            return response
        if status == HTTPStatus.BAD_REQUEST and bad_request == BadRequestMeans.MISSING_ROLE:
            raise NotFound("the project has no such role")
        if not response.is_success:
            log.debug(
                "the identity provider answered an error",
                extra=log_extra(
                    LogContext(step="identity-error", http_response_status_code=status)
                ),
            )
            raise IdentityUnavailable(f"Zitadel answered {status} for {path}")
        return response

    async def _search_all[T](
        self,
        path: str,
        queries: Sequence[ZitadelQuery],
        items_in: Callable[[httpx.Response], list[T]],
    ) -> list[T]:
        """Every item the search finds, page by page."""
        found: list[T] = []
        while True:
            window = ZitadelWindow(offset=len(found), limit=self._page_size)
            search = ZitadelSearch(query=window, queries=list(queries))
            page = items_in(await self._send(HTTPMethod.POST, path, search))
            found.extend(page)
            if len(page) < self._page_size:
                return found

    def _in_organisation(self, *more: ZitadelQuery) -> list[ZitadelQuery]:
        organisation = ZitadelOrganisationQuery(organizationId=self._organisation_id)
        return [ZitadelQuery(organizationIdQuery=organisation), *more]

    async def _grants(self, account_id: str | None = None) -> list[ZitadelUserGrant]:
        """The grants of the project; of one account, if given (and only that account's, whatever Zitadel returns)."""
        queries = [ZitadelQuery(projectIdQuery=ZitadelProjectQuery(projectId=self._project_id))]
        if account_id is not None:
            queries.append(ZitadelQuery(userIdQuery=ZitadelUserQuery(userId=account_id)))
        found = await self._search_all(USER_GRANT_SEARCH, queries, _grants_in)
        return found if account_id is None else [g for g in found if g.userId == account_id]

    async def display_names(self, account_ids: Sequence[str]) -> dict[str, str]:
        if not account_ids:
            return {}
        by_ids = ZitadelQuery(inUserIdsQuery=ZitadelInUserIdsQuery(userIds=list(account_ids)))
        try:
            users = await self._search_all(USERS, self._in_organisation(by_ids), _users_in)
        except NotFound as error:
            raise IdentityUnavailable("Zitadel answered 404 for the user search") from error
        names = {user.userId: _display_name(user) for user in users}
        return {account: name for account, name in names.items() if name}

    async def find_by_email(self, email: str) -> AccountSummary:
        by_email = ZitadelQuery(emailQuery=ZitadelEmailQuery(emailAddress=email))
        users = await self._search_all(USERS, self._in_organisation(by_email), _users_in)
        if not users:
            raise NotFound("no account with that email")
        grants = await self._grants(users[0].userId)
        return _summary(users[0], [role for grant in grants for role in grant.roleKeys or []])

    async def list_accounts(self) -> list[AccountSummary]:
        users = await self._search_all(USERS, self._in_organisation(), _users_in)
        roles: dict[str, list[str]] = {}
        for grant in await self._grants():
            roles.setdefault(grant.userId, []).extend(grant.roleKeys or [])
        return [_summary(user, roles.get(user.userId, [])) for user in users]

    async def _account(self, account_id: str) -> ZitadelUser:
        """The account, read from Zitadel; ``NotFound`` unless it has the shape of an id and belongs to the organisation."""
        response = await self._send(HTTPMethod.GET, _user_path(_checked(account_id)))
        user = _read(ZitadelUserAnswer, response).user
        if not user.details or user.details.resourceOwner != self._organisation_id:
            raise NotFound("no such account")
        return user

    async def disable(self, account_id: str) -> None:
        await self._set_state(account_id, "deactivate", ZitadelUserState.USER_STATE_INACTIVE)

    async def enable(self, account_id: str) -> None:
        await self._set_state(account_id, "reactivate", ZitadelUserState.USER_STATE_ACTIVE)

    async def _set_state(self, account_id: str, action: str, wanted: ZitadelUserState) -> None:
        """Change the state; a 400 is "already done" only if the account is then in the wanted state."""
        await self._account(account_id)
        response = await self._send(
            HTTPMethod.POST,
            _user_path(account_id, action),
            bad_request=BadRequestMeans.ALREADY_DONE,
        )
        refused = response.status_code == HTTPStatus.BAD_REQUEST
        if refused and (await self._account(account_id)).state != wanted:
            raise IdentityUnavailable("Zitadel refused to change the state of the account")

    async def grant_global_role(self, account_id: str, role: str) -> None:
        await self._account(account_id)
        held = await self._grants(account_id)
        if not held:
            body = ZitadelGrantRequest(projectId=self._project_id, roleKeys=[role])
            await self._send(
                HTTPMethod.POST,
                user_grant_path(account_id),
                body,
                bad_request=BadRequestMeans.MISSING_ROLE,
            )
            return
        roles = held[0].roleKeys or []
        if role not in roles:
            await self._send(
                HTTPMethod.PUT,
                user_grant_path(account_id, held[0].id),
                ZitadelGrantRequest(roleKeys=[*roles, role]),
                bad_request=BadRequestMeans.MISSING_ROLE,
            )

    async def remove_global_role(self, account_id: str, role: str) -> None:
        await self._account(account_id)
        held = await self._grants(account_id)
        roles = held[0].roleKeys or [] if held else []
        if role not in roles:
            return
        remaining = [r for r in roles if r != role]
        path = user_grant_path(account_id, held[0].id)
        if remaining:
            await self._send(HTTPMethod.PUT, path, ZitadelGrantRequest(roleKeys=remaining))
        else:
            await self._send(HTTPMethod.DELETE, path)
