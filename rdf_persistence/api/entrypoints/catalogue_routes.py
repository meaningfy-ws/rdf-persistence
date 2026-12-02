"""The summary branch of an aggregate listing (catalogue-port D-8, D-13, D-16).

``DocumentApi.listing`` calls these when the query string holds ``fields``: the listing is then read
through the Catalogue in ``summary`` projection and answered as plain JSON only.
"""

from fastapi import Response
from linkml_runtime.linkml_model.meta import ClassDefinition

from rdf_persistence.access.services.generated.rp_access_services import (
    CallerAccess,
    VerifiedCaller,
)
from rdf_persistence.api.entrypoints.kit import ServiceKit
from rdf_persistence.api.entrypoints.negotiation import accepted_listing_type
from rdf_persistence.api.entrypoints.responses import page_response
from rdf_persistence.api.services.summaries import checked_fields, checked_sort
from rdf_persistence.core.domain.exceptions import NotAcceptable
from rdf_persistence.core.domain.media import JSON
from rdf_persistence.persistence.services.cursor import next_cursor, position_after
from rdf_persistence.persistence.services.generated.rp_persistence_services import (
    ListPlan,
    ListProjection,
    ListRequest,
    Page,
)
from rdf_persistence.persistence.services.list_parameters import FIELDS


def accepted_aggregate_listing_type(accept: str | None, *, summary: bool) -> str:
    """The representation of an aggregate listing: ``accepted_listing_type``'s, and JSON only for a summary one (D-13).

    Raises:
        NotAcceptable: JSON or JSON-LD is not acceptable; or a summary listing is asked as anything but JSON.
    """
    media_type = accepted_listing_type(accept)
    if summary and media_type != JSON:
        raise NotAcceptable(f"a listing with {FIELDS} is served as {JSON}")
    return media_type


async def summary_listing(  # noqa: PLR0913 - the kit, the class, the caller and its access, what was asked, the plan
    kit: ServiceKit,
    cls: ClassDefinition,
    caller: VerifiedCaller,
    access: CallerAccess,
    asked: ListRequest,
    plan: ListPlan,
) -> Response:
    """The page ``plan`` asks for, each item as a summary: the slots named by ``asked.fields``, or the class's default when none is.

    A page that is not the last carries ``next_cursor``; given ``asked.cursor``, the page starts after
    its position (D-11).

    Raises:
        BadQuery: A name of ``fields`` is not a slot the listing takes and the caller may read; the
            sort is a slot the caller may not read; or the cursor is not one this listing gave.
    """
    readable = kit.rules.readable_slots(caller, access, cls)
    checked_sort(kit.view, cls, asked.sort, readable)
    shown = checked_fields(kit.view, cls, asked.fields or [], readable) or None
    summary = plan.replaced(
        projection=ListProjection.SUMMARY,
        summary_predicates=kit.documents.summary_predicates(cls, shown, readable),
    )
    after = None if asked.cursor is None else position_after(asked.cursor, summary)
    async with kit.session(access.tenant, caller.principal) as session:
        answer = await session.catalogue.page(summary.replaced(after=after))
    assert answer.total is not None, "a summary page counts the whole listing"
    items = await kit.documents.summaries(answer.items, cls, fields=shown, readable=readable)
    page = Page(
        items=items,
        total=answer.total,
        limit=plan.limit,
        offset=answer.offset,
        next_cursor=None if answer.next_after is None else next_cursor(summary, answer.next_after),
    )
    return page_response(kit.context_url, page, JSON)
