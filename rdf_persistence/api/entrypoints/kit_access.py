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

        It does not count a role that holds only for the aggregate's assignees; use ``authorise_related``.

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

        Raises:
            ValueError: ``checked`` was answered by ``require_application``.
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
