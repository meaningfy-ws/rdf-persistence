"""What the callers of an aggregate say about it, shared by REST's handlers and the query surfaces (graphql-rest-coverage D-9, D-63).

As the reads of ``surface_around``: REST's handler passes the ``access`` its route's dependency gave
and the ``cls`` of its route, but for ``rp-comments``, whose route has no class: it passes the
``access`` only. A surface without a route passes neither.
"""

from collections.abc import Iterable

from linkml_runtime.linkml_model.meta import ClassDefinition

from rdf_persistence.access.adapters.generated.callers.rp_access_callers import (
    CallerAccess,
    VerifiedCaller,
)
from rdf_persistence.access.domain.generated.rp_access import Action, RoleLevel
from rdf_persistence.access.services.identity import named_principals
from rdf_persistence.api.entrypoints.auth import Gate
from rdf_persistence.api.entrypoints.generated.rp_api_entrypoints import PersonName, ThreadPage
from rdf_persistence.api.entrypoints.kit import ServiceKit
from rdf_persistence.api.entrypoints.surface_around import every_served, stored_for
from rdf_persistence.api.services.paging import page_request

# what the comments ask of the caller, on the aggregate; the route's need is built from it
THREAD_ACTION = Action.READ
THREAD_REFUSAL = (
    "the comments of an aggregate are listed oldest first; only limit and offset are taken"
)


async def thread_of(  # noqa: PLR0913 -- plain arguments (graphql-rest-coverage D-9)
    kit: ServiceKit,
    caller: VerifiedCaller,
    tenant: str,
    iri: str,
    asked: Iterable[tuple[str, str]],
    access: CallerAccess | None = None,
    cls: ClassDefinition | None = None,
) -> ThreadPage:
    """One page of the comments on ``iri``, oldest first.

    The comments and their order are ``Collaboration.thread``'s own, audience filter included;
    ``total`` counts all of them, taken before the page is cut. The arguments and the refusals are
    ``surface_around.transitions_of``'s.
    """
    if access is None:
        access = await kit.gate.check(caller, kit.tenant_iri(tenant), iri, THREAD_ACTION)
    paging = page_request(asked, THREAD_REFUSAL)
    async with kit.collaboration(Gate.authorised(caller, access, iri)) as collaboration:
        await stored_for(kit, collaboration.session, iri, cls, every_served)
        comments = await collaboration.thread(iri)
        held = await collaboration.roles_held(iri)
    shown = comments[paging.offset : paging.offset + paging.limit]
    names = await named_principals(
        kit.identity, kit.iris, sorted({c.creator for c in shown if c.creator})
    )
    return ThreadPage(
        comments=shown,
        total=len(comments),
        limit=paging.limit,
        offset=paging.offset,
        authors=[PersonName(principal=p, display_name=n) for p, n in sorted(names.items())],
        audience_roles=kit.policy.roles_at(RoleLevel.TENANT, RoleLevel.AGGREGATE),
        caller_roles=sorted(held),
    )
