"""The kit's access checks for a consumer's own route (split-the-api-kit D-2, DD-9).

``ServiceKit`` keeps each public name as a delegate. ``guard``, ``checked_session`` and ``caller_session``
stay on the face: the part calls ``guard`` through the kit. It reads the kit's public attributes at each call.
"""

import warnings
from collections.abc import Callable
from typing import TYPE_CHECKING

from rdf_persistence.access.adapters.generated.callers.rp_access_callers import (
    CallerAccess,
    VerifiedCaller,
)
from rdf_persistence.access.domain.generated.rp_access import Action
from rdf_persistence.api.entrypoints.generated.rp_api_entrypoints import Authorised

if TYPE_CHECKING:  # the kit builds this part, so it cannot be imported here at run time
    from rdf_persistence.api.entrypoints.kit import ServiceKit


class KitAccess:
    """The token and access checks a route makes through the kit; reads the kit at each call."""

    def __init__(self, kit: "ServiceKit") -> None:
        self._kit = kit

    def tenant_iri(self, tenant_id: str) -> str:
        """The IRI of the tenant whose id is ``tenant_id`` in a path.

        Raises:
            NotFound: ``tenant_id`` is not an id the IRI policy mints, so no tenant has it.
        """
        return str(self._kit.iris.tenant(tenant_id))

    async def require(
        self, authorization: str | None, tenant_id: str, action: Action
    ) -> Authorised:
        """The caller's principal and access to the tenant, once its token is verified and it may take
        ``action`` there; ``checked_target`` is the tenant IRI.

        ``authorization`` is the ``Authorization`` header of the request; ``tenant_id`` is the tenant's
        id in the path.

        Raises:
            InvalidToken: No bearer token, or one the verifier refuses.
            NotFound: The tenant is not a tenant, or not visible to the caller.
            Forbidden: The caller may see the tenant but not take ``action`` in it.
        """
        gate = self._kit.gate
        caller = await gate.caller(authorization)
        access = await gate.tenant_access(caller, tenant_id, action)
        return gate.authorised(caller, access, access.tenant)

    async def require_principal(
        self, tenant: str, principal: str, action: Action, *, agent: str | None
    ) -> Authorised:
        """The access of ``principal`` to the tenant, once it may take ``action`` there, without a request.

        For trusted code that acts for a principal, such as a background job. No token is verified:
        the caller is trusted to name a principal (and agent) that a verified request gave it, never
        one read from an incoming message. The grants are read at the call, and no global role
        counts. ``checked_target`` is the tenant IRI.

        Args:
            tenant: The IRI of the tenant.
            principal: The IRI of the principal to act for.
            action: What the principal means to do there.
            agent: Required keyword: the agent the job acts through (``caller_of(request).agent``),
                which holds it to the ceiling; ``None``: the job acts for the user alone.

        Raises:
            NotFound: The tenant has no access record, is not active, is not a tenant IRI, or the
                principal sees nothing of it.
            Forbidden: A Prohibition of ``action`` on the tenant, ``action`` is not permitted, or
                the agent is unnamed by the policy or its ceiling lacks ``action``.
        """
        gate = self._kit.gate
        caller = VerifiedCaller(principal=principal, global_roles=[], agent=agent)
        access = await gate.check(caller, tenant, tenant, action)
        return gate.authorised(caller, access, tenant)

    async def require_aggregate(
        self,
        authorization: str | None,
        tenant_id: str,
        rp_path: str,
        aggregate_id: str,
        action: Action,
    ) -> Authorised:
        """Like ``require``, for ``action`` on one aggregate, whose rules (a Prohibition on it) apply too.

        The answer holds the IRI of the aggregate that was checked, to act on.

        Raises:
            InvalidToken: No bearer token, or one the verifier refuses.
            NotFound: The tenant or the aggregate id is not one, or not visible to the caller.
            Forbidden: The caller may see the aggregate but not take ``action`` on it.
        """
        gate = self._kit.gate
        caller = await gate.caller(authorization)
        return await gate.aggregate_access(caller, tenant_id, rp_path, aggregate_id, action)

    def authorise(self, checked: Authorised, iri: str, action: Action) -> Authorised:
        """Like ``require_aggregate``, for a further aggregate known by its IRI, from the access already held.

        ``checked`` is what ``require`` or ``require_aggregate`` answered: its principal, global roles
        and access to the tenant are used as they are. No store is read and no token is verified, so a
        grant revoked since ``checked`` was answered still counts. The answer holds ``iri`` as
        ``checked_target``. It does not count a role that holds only for the aggregate's assignees;
        use ``authorise_related``.

        Args:
            checked: An authorisation on a tenant or on one of its aggregates.
            iri: The IRI of the tenant or of one of its aggregates.
            action: What the caller means to do there.

        Returns:
            The same principal, global roles and tenant access as ``checked``, with ``iri`` as the
            target that was checked.

        Raises:
            ValueError: ``checked`` was answered by ``require_application``, which is no tenant
                authorisation; use ``require_application`` again for application data.
            NotFound: ``iri`` is not the tenant or one of its aggregates, or the caller can see
                nothing of it.
            Forbidden: A Prohibition forbids ``action`` on ``iri``, or the caller may see it but not
                take ``action``.
        """
        warnings.warn(
            "ServiceKit.authorise is deprecated and will be removed in a later major release: "
            "it cannot count a role held only for assignees; use authorise_related",
            DeprecationWarning,
            stacklevel=3,  # the caller of ``ServiceKit.authorise``
        )
        kit = self._kit
        caller = self._tenant_caller(checked, "authorise")
        kit.policy.decide(caller, checked.caller_access, iri, action)
        return kit.gate.authorised(caller, checked.caller_access, iri)

    async def authorise_related(self, checked: Authorised, iri: str, action: Action) -> Authorised:
        """Like ``authorise``, deciding with the caller's relations to ``iri``: a role held only for assignees counts for an assignee.

        Reads the aggregate's assignees when a grant of the caller names a relation role; the rest is
        as ``authorise``: ``checked`` and its access are used as they are, no token is verified.

        Args:
            checked: An authorisation on a tenant or on one of its aggregates.
            iri: The IRI of the tenant or of one of its aggregates.
            action: What the caller means to do there.

        Returns:
            The same principal, global roles and tenant access as ``checked``, with ``iri`` as the
            target that was checked.

        Raises:
            ValueError: ``checked`` was answered by ``require_application``, which is no tenant
                authorisation; use ``require_application`` again for application data.
            NotFound: ``iri`` is not the tenant or one of its aggregates, or the caller can see
                nothing of it.
            Forbidden: A Prohibition forbids ``action`` on ``iri``, or the caller may see it but not
                take ``action``.
        """
        kit = self._kit
        caller = self._tenant_caller(checked, "authorise_related")
        await kit.guard(caller, checked.caller_access).decide(action, iri)
        return kit.gate.authorised(caller, checked.caller_access, iri)

    def _tenant_caller(self, checked: Authorised, name: str) -> VerifiedCaller:
        """The caller of ``checked``, which must be a tenant authorisation; ``name`` is the method in the error."""
        kit = self._kit
        if checked.caller_access.tenant == str(kit.iris.application):
            raise ValueError(
                f"{name} needs an authorisation on a tenant; "
                "an application authorisation comes from require_application"
            )
        return kit.caller_of(checked)

    def readable_by(self, caller: VerifiedCaller, access: CallerAccess) -> Callable[[str], bool]:
        """Whether ``caller``, holding ``access``, may read an aggregate IRI: ``guard(caller, access).may_read``."""
        return self._kit.guard(caller, access).may_read

    @staticmethod
    def caller_of(checked: Authorised) -> VerifiedCaller:
        """The verified caller ``checked`` was answered for: its principal, global roles and agent (D-3)."""
        return VerifiedCaller(
            principal=checked.principal, global_roles=checked.global_roles, agent=checked.agent
        )

    def require_tenant_creator(self, caller: VerifiedCaller) -> None:
        """Raise unless the caller may create a tenant: by ``settings.tenant_creator_roles``, then its agent's ceiling.

        The check of ``POST /{tenant_segment}``, for a consumer's own route that creates a tenant, such as one
        that calls ``restore_tenant``. An unset setting means nobody may create.

        Raises:
            Forbidden: No global role of the caller is in the setting, or its agent lacks ``modify``.
        """
        kit = self._kit
        kit.policy.decide_tenant_creation(caller, kit.settings.tenant_creator_roles or ())

    def require_tenant_restorer(self, caller: VerifiedCaller) -> None:
        """Raise unless the caller may restore a tenant: by ``settings.tenant_restorer_roles``, then its agent's ceiling.

        Raises:
            Forbidden: No global role of the caller is in the setting, or its agent lacks ``modify``.
        """
        kit = self._kit
        kit.policy.decide_tenant_creation(caller, kit.settings.tenant_restorer_roles or ())
