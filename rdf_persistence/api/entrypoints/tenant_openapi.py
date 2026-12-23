"""What the OpenAPI document says about the tenant routes, whose bodies the router reads by hand (PD-13)."""

from http import HTTPStatus

from fastapi.openapi.models import Header, ParameterInType, RequestBody, Response, Schema
from fastapi.sse import EventSourceResponse
from linkml_runtime.linkml_model.meta import ClassDefinition
from linkml_runtime.utils.schemaview import SchemaView

from rdf_persistence.access.adapters.generated.callers.rp_access_callers import GrantSet
from rdf_persistence.api.entrypoints import problem_kinds
from rdf_persistence.api.entrypoints import route_doc_constants as notes
from rdf_persistence.api.entrypoints.catalogue_openapi import (
    lookup_media,
    lookup_parameters,
    search_media,
    search_parameters,
)
from rdf_persistence.api.entrypoints.generated.rp_api_entrypoints import (
    LabelUpdate,
    TenantCreate,
    WriteBatch,
    WriteBatchResult,
)
from rdf_persistence.api.entrypoints.need import Need
from rdf_persistence.api.entrypoints.negotiation import LAST_EVENT_ID, LINK, RECORD_ETAG
from rdf_persistence.api.entrypoints.responses import CONTENT_DISPOSITION
from rdf_persistence.api.entrypoints.route_doc_constants import (
    AUTHENTICATED,
    BODY,
    IN_A_TENANT,
    READS,
    WRITES,
)
from rdf_persistence.api.entrypoints.route_docs import (
    EXPECTED_VERSION,
    PAGING,
    RouteDocs,
    body,
    document_media,
    media,
    page_of,
    parameter,
    query,
    ref,
    route_options,
    server_sent_event,
    success,
    with_caller_headers,
)
from rdf_persistence.core.domain.media import GZIP, JSON
from rdf_persistence.schema.services.served_structure import refusing_classes
from rdf_persistence.tenancy.services.generated.rp_tenancy_services import TenantSummary

ARCHIVE = Schema(type="string", format="binary")


class TenantOpenApi:
    """What the document says about each tenant route (PD-13); ``root`` is the tenant root's class."""

    TAG = "tenants"

    def __init__(self, root: ClassDefinition, view: SchemaView | None = None) -> None:
        self._root = ref(root.name)
        self._view = view

    def listing(self, need: Need) -> RouteDocs:
        page = success(media(page_of(ref(TenantSummary.__name__)), JSON))
        kinds = (*AUTHENTICATED, problem_kinds.BAD_QUERY, problem_kinds.NOT_ACCEPTABLE)
        return route_options(
            "List the tenants the caller may read",
            self.TAG,
            (HTTPStatus.OK, page),
            kinds,
            need=need,
            parameters=PAGING,
        )

    def create(self, need: Need) -> RouteDocs:
        created = success(media(ref(TenantSummary.__name__), JSON), located=True)
        return route_options(
            "Create a tenant",
            self.TAG,
            (HTTPStatus.CREATED, created),
            (*AUTHENTICATED, *BODY),
            need=need,
            request=body(ref(TenantCreate.__name__)),
            description=notes.CREATOR_ROLES,
        )

    def read_root(self, need: Need) -> RouteDocs:
        read = with_caller_headers(success(document_media(self._root), versioned=True))
        read.headers = {
            **(read.headers or {}),
            RECORD_ETAG: Header(
                description="the access record's version; send it as `If-Match` to rename the tenant",
                schema=Schema(type="string"),
            ),
        }
        return route_options(
            "Read the root object of a tenant", self.TAG, (HTTPStatus.OK, read), READS, need=need
        )

    def replace_root(self, need: Need) -> RouteDocs:
        replaced = success(document_media(self._root), versioned=True)
        kinds = (*WRITES, problem_kinds.NOT_ACCEPTABLE, *BODY, problem_kinds.PRECONDITION_REQUIRED)
        return route_options(
            "Replace the root object of a tenant",
            self.TAG,
            (HTTPStatus.OK, replaced),
            kinds,
            need=need,
            parameters=[EXPECTED_VERSION],
            request=body(self._root, documents=True),
            description=notes.ROOT_REPLACE,
        )

    def delete(self, need: Need) -> RouteDocs:
        deleted = (HTTPStatus.NO_CONTENT, success(description="Deleted"))
        kinds = (*WRITES, problem_kinds.PRECONDITION_REQUIRED)
        return route_options(
            "Delete a tenant and everything in it",
            self.TAG,
            deleted,
            kinds,
            need=need,
            parameters=[EXPECTED_VERSION],
        )

    def grants(self, need: Need) -> RouteDocs:
        read = success(media(ref(GrantSet.__name__), JSON), versioned=True)
        return route_options(
            "Read the grants and prohibitions of a tenant",
            self.TAG,
            (HTTPStatus.OK, read),
            (*AUTHENTICATED, *IN_A_TENANT),
            need=need,
        )

    def events(self, need: Need) -> RouteDocs:
        """The stream of a tenant's activities: server-sent events, resumed with ``Last-Event-ID``."""
        stream = Response(
            description="The activities of the tenant, as server-sent events, until the client leaves",
            headers={LINK: Header(description="The JSON-LD context", schema=Schema(type="string"))},
            content=media(server_sent_event(), EventSourceResponse.media_type),
        )
        resume = parameter(
            LAST_EVENT_ID,
            ParameterInType.header,
            Schema(type="string"),
            required=False,
            description="The IRI of the last activity received: the stream continues after it.",
        )
        return route_options(
            "Follow the activities of a tenant",
            self.TAG,
            (HTTPStatus.OK, stream),
            (*AUTHENTICATED, *IN_A_TENANT),
            need=need,
            parameters=[resume],
        )

    def lookup(self, need: Need) -> RouteDocs:
        """The aggregates of any served type that a text finds, as JSON only (catalogue-port D-14)."""
        found = success(lookup_media())
        return route_options(
            "Look up aggregates across types by text",
            self.TAG,
            (HTTPStatus.OK, found),
            (*AUTHENTICATED, *IN_A_TENANT, problem_kinds.BAD_QUERY, problem_kinds.NOT_ACCEPTABLE),
            need=need,
            parameters=lookup_parameters(),
            description=notes.LOOKUP_ANSWER,
        )

    def search(self, need: Need) -> RouteDocs:
        """The aggregates holding every word of a text, a page, as JSON only (search D-6)."""
        found = success(search_media())
        return route_options(
            "Search aggregates across types by the words of a text",
            self.TAG,
            (HTTPStatus.OK, found),
            (*AUTHENTICATED, *IN_A_TENANT, problem_kinds.BAD_QUERY, problem_kinds.NOT_ACCEPTABLE),
            need=need,
            parameters=search_parameters(),
        )

    def transactions(self, need: Need) -> RouteDocs:
        """Several aggregates written in one transaction, all or none (PD-14)."""
        written = success(
            media(ref(WriteBatchResult.__name__), JSON), description=notes.TRANSACTION_ANSWER
        )
        kinds = [
            *AUTHENTICATED,
            *IN_A_TENANT,
            problem_kinds.CONFLICT,
            problem_kinds.KEY_CONFLICT,
            problem_kinds.REFUSED,
            problem_kinds.PRECONDITION_REQUIRED,
            *BODY,
        ]
        if self._view is not None and refusing_classes(self._view):
            kinds.append(problem_kinds.IN_USE)
        return route_options(
            "Write several aggregates in one transaction",
            self.TAG,
            (HTTPStatus.OK, written),
            kinds,
            need=need,
            request=body(ref(WriteBatch.__name__)),
            description=notes.ALL_OR_NOTHING,
            indexed=True,
        )

    def dump(self, need: Need) -> RouteDocs:
        """The archive ``ServiceKit.dump_tenant`` writes, as a gzipped tar download (D-10)."""
        archive = success(
            media(ARCHIVE, GZIP),
            description="The tenant's graphs and blobs as one gzipped tar archive",
        )
        archive.headers = {
            CONTENT_DISPOSITION: Header(
                description="`attachment`, naming the archive as RFC 6266 and RFC 8187 do",
                schema=Schema(type="string"),
            )
        }
        return route_options(
            "Dump a tenant into an archive",
            self.TAG,
            (HTTPStatus.OK, archive),
            (*AUTHENTICATED, *IN_A_TENANT, problem_kinds.CONFLICT),
            need=need,
            description=f"A tenant being deleted is a conflict and nothing is sent. {notes.DUMP_DECLINE}",
        )

    def restore(self, need: Need) -> RouteDocs:
        """A dump restored as a new tenant, whose creator is the caller; closed unless the caller's global roles allow it (DEC-15)."""
        created = success(media(ref(TenantSummary.__name__), JSON), located=True)
        wired = query(
            "store", Schema(type="string"), "The wired store of the new tenant's database."
        )
        return route_options(
            "Restore a dump as a new tenant",
            self.TAG,
            (HTTPStatus.CREATED, created),
            (
                *AUTHENTICATED,
                problem_kinds.FORBIDDEN,
                problem_kinds.PAYLOAD_TOO_LARGE,
                problem_kinds.INVALID_BODY,
            ),
            need=need,
            parameters=[wired],
            request=RequestBody(required=True, content=media(ARCHIVE, GZIP)),
            description=(
                "The body is an archive `GET …/dump` answered, at most `max_restore_bytes` compressed; "
                "a refused restore leaves no tenant. Restore only an archive you trust: its objects are not checked against their shapes. "
                + notes.RESTORER_ROLES
            ),
        )

    def set_grants(self, need: Need) -> RouteDocs:
        replaced = success(media(ref(GrantSet.__name__), JSON), versioned=True)
        return route_options(
            "Replace the grants and prohibitions of a tenant",
            self.TAG,
            (HTTPStatus.OK, replaced),
            (*WRITES, *BODY, problem_kinds.PRECONDITION_REQUIRED),
            need=need,
            parameters=[EXPECTED_VERSION],
            request=body(ref(GrantSet.__name__)),
        )

    def set_label(self, need: Need) -> RouteDocs:
        renamed = success(media(ref(TenantSummary.__name__), JSON), versioned=True)
        return route_options(
            "Rename a tenant",
            self.TAG,
            (HTTPStatus.OK, renamed),
            (*WRITES, *BODY, problem_kinds.PRECONDITION_REQUIRED),
            need=need,
            parameters=[EXPECTED_VERSION],
            request=body(ref(LabelUpdate.__name__)),
        )
