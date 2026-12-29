"""The identity port: administering the accounts of the identity provider.

Every method is async. An account is named by the provider's id (``AccountSummary.account_id``).
Signing in is not here: the provider's own flows do that (D-10), and ``TokenVerifier`` checks the
result.
"""

import logging
import re
from collections.abc import Mapping, Sequence
from typing import Protocol

from rdf_persistence.access.adapters.generated.callers.rp_access_callers import AccountSummary
from rdf_persistence.core.adapters.generated.rp_core_adapters import LogContext
from rdf_persistence.core.adapters.telemetry import error_type, log_extra
from rdf_persistence.core.domain.exceptions import IdentityNotWired, IdentityUnavailable
from rdf_persistence.iris.services.iris import Iris

log = logging.getLogger(__name__)

ACCOUNT_ID = re.compile(r"[A-Za-z0-9_-]+")


class Identity(Protocol):
    """Find, list, disable and enable accounts, and grant and remove their global roles."""

    async def display_names(self, account_ids: Sequence[str]) -> dict[str, str]:
        """The display name of each account that has one, in one call; an unknown id is left out.

        The name is the person's display name or the service account's name: never the user name
        or the email. No ids, no call.

        Raises:
            IdentityUnavailable: The provider is unreachable or failed.
        """
        ...

    async def find_by_email(self, email: str) -> AccountSummary:
        """The account whose email is exactly ``email``.

        Raises:
            NotFound: No account has that email.
            IdentityUnavailable: The provider is unreachable or failed.
        """
        ...

    async def list_accounts(self) -> list[AccountSummary]:
        """Every account; raises ``IdentityUnavailable`` as ``find_by_email`` does."""
        ...

    async def disable(self, account_id: str) -> None:
        """Refuse the account new tokens. Disabling a disabled account is harmless.

        Raises:
            NotFound: No such account.
            IdentityUnavailable: The provider is unreachable or failed.
        """
        ...

    async def enable(self, account_id: str) -> None:
        """Undo ``disable``; raises as ``disable`` does."""
        ...

    async def grant_global_role(self, account_id: str, role: str) -> None:
        """Give the account a global role. Granting a held role is harmless.

        Raises:
            NotFound: No such account, or the provider has no such role.
            IdentityUnavailable: The provider is unreachable or failed.
        """
        ...

    async def remove_global_role(self, account_id: str, role: str) -> None:
        """Take a global role from the account; a role it does not hold is harmless. Raises as ``disable`` does."""
        ...


class NoIdentity:
    """The identity of a kit built without one: each method raises ``IdentityNotWired``.

    It holds no state and has no ``aclose``. The message names the method and says how to wire an
    identity, so a route that calls it by mistake fails at once, not as an ``AttributeError`` on ``None``.
    """

    @staticmethod
    def _not_wired(method: str) -> IdentityNotWired:
        return IdentityNotWired(
            f"{method}: the kit has no identity; pass identity= to ServiceKit or install_service"
        )

    async def display_names(self, account_ids: Sequence[str]) -> dict[str, str]:
        """Raises ``IdentityNotWired``."""
        raise self._not_wired("display_names")

    async def find_by_email(self, email: str) -> AccountSummary:
        """Raises ``IdentityNotWired``."""
        raise self._not_wired("find_by_email")

    async def list_accounts(self) -> list[AccountSummary]:
        """Raises ``IdentityNotWired``."""
        raise self._not_wired("list_accounts")

    async def disable(self, account_id: str) -> None:
        """Raises ``IdentityNotWired``."""
        raise self._not_wired("disable")

    async def enable(self, account_id: str) -> None:
        """Raises ``IdentityNotWired``."""
        raise self._not_wired("enable")

    async def grant_global_role(self, account_id: str, role: str) -> None:
        """Raises ``IdentityNotWired``."""
        raise self._not_wired("grant_global_role")

    async def remove_global_role(self, account_id: str, role: str) -> None:
        """Raises ``IdentityNotWired``."""
        raise self._not_wired("remove_global_role")


def _warn_without_names(error: str) -> None:
    log.warning(
        "display names are not available; answering without them",
        extra=log_extra(LogContext(step="display-names", error_type=error)),
    )


async def _names_of(identity: Identity, accounts: list[str]) -> Mapping[str, str] | None:
    """The identity's names for ``accounts``; ``None``, with one warning, when it cannot answer a mapping."""
    lookup = getattr(identity, Identity.display_names.__name__, None)
    try:
        names = await lookup(accounts) if lookup is not None else None
    except (IdentityUnavailable, IdentityNotWired) as error:
        _warn_without_names(error_type(error))
        return None
    if not isinstance(names, Mapping):
        _warn_without_names("MissingDisplayNames")
        return None
    return names


async def named_principals(
    identity: Identity, iris: Iris, principals: Sequence[str]
) -> tuple[dict[str, str], bool]:
    """The display name of each principal the identity provider knows, by principal IRI, in one call; and whether they were read.

    A principal whose ``sub`` is not an account id (a foreign issuer's) is not named; with none left,
    the port is not called, and the names count as read when an identity is wired. Answers no names,
    not read, with one warning, when the identity is not wired, is unavailable, or has no
    ``display_names`` (a consumer's older adapter): names are a courtesy, never a reason to fail the
    page.
    """
    by_account: dict[str, list[str]] = {}
    for principal in principals:
        account = iris.account_of(principal)
        if account is not None and ACCOUNT_ID.fullmatch(account):
            by_account.setdefault(account, []).append(principal)
    if not by_account:
        return {}, not isinstance(identity, NoIdentity)
    names = await _names_of(identity, list(by_account))
    if names is None:
        return {}, False
    named = {
        principal: names[account]
        for account, held in by_account.items()
        if account in names
        for principal in held
    }
    return named, True
