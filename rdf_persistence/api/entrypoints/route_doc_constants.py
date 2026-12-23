"""The constants the pieces of the OpenAPI document share: names, notes, body lists and problem sets.

They sit below ``route_docs`` (the builders of the fragments), which the tenant and aggregate
routes' documents and the components all read (split-the-api-kit D-3, D-4).
"""

from rdf_persistence.access.adapters.generated.callers.rp_access_callers import GrantSet
from rdf_persistence.api.entrypoints import problem_kinds
from rdf_persistence.api.entrypoints.generated.rp_api_entrypoints import (
    HistoryPage,
    LabelUpdate,
    LookupItem,
    LookupPage,
    PrefixDeclarationBody,
    PrefixProblem,
    Problem,
    SearchPage,
    TenantCreate,
    WriteBatch,
    WriteBatchResult,
    WriteOperation,
    WriteResult,
)
from rdf_persistence.collaboration.services.generated.rp_collaboration_services import (
    PrefixEntry,
    PrefixList,
)
from rdf_persistence.persistence.services.generated.rp_persistence_services import (
    ListRequest,
    Page,
    PagePosition,
)
from rdf_persistence.persistence.services.list_request import CONTAINS, MAX_HOPS, PATH
from rdf_persistence.tenancy.services.generated.rp_tenancy_services import TenantSummary

BEARER_AUTH = "bearerAuth"
DEEP = "deep"  # the query parameter that reads a collection's members through its nested ones
WITH = "with"  # the query parameter that adds to a listed item what it names
WITH_LABEL = "label"
# the query parameter that deletes a collection's members too, and its one value
CASCADE, MEMBERS = "cascade", "members"
CASCADE_NOTE = (
    "Also delete the members it names or its rule selects, all or nothing; "
    "the members of the collections among them stay."
)
# The toolkit's own bodies, by the class of rp_api_entrypoints.yaml; every route that has one names it here.
TOOLKIT_BODIES = tuple(
    cls.__name__
    for cls in (
        HistoryPage,
        Page,
        PagePosition,
        Problem,
        TenantCreate,
        TenantSummary,
        LabelUpdate,
        LookupItem,
        LookupPage,
        SearchPage,
        GrantSet,
        ListRequest,
        WriteBatch,
        WriteOperation,
        WriteResult,
        WriteBatchResult,
    )
)
# The bodies of the prefix routes, which only a schema that imports ``rp_prefixes`` mounts (D-5).
PREFIX_BODIES = tuple(
    cls.__name__ for cls in (PrefixDeclarationBody, PrefixEntry, PrefixList, PrefixProblem)
)
DEFAULT = "default"
CURIE_NOTE = "A compact IRI with one of the schema's prefixes is read as the full IRI."
# What FastAPI is given beside the answers and the status of a route: the rest of its operation.
OPERATION_PARTS = ("parameters", "requestBody", "security")

# What the operations served on the collection classes only say after their ``Needs:`` sentence.
SERVED_ON_COLLECTIONS = "Served on the classes that mix in ReferenceCollection."
CASCADE_DESCRIPTION = (
    "With ?cascade=members, needs delete on each member too and removes them, all or nothing."
)

# What the operations say after their ``Needs:`` sentence that the generated routes table does not
# show (docs-generated-reference 2.2): a sentence of these never opens with ``Served on`` or ``With ?``.
CREATOR_ROLES = (
    'The caller gets the creator role. A `tenant_creator_roles` of `["*"]` lets any verified caller '
    "create one; empty, the default, answers 403."
)
RESTORER_ROLES = (
    'The caller is the new tenant\'s creator. A `tenant_restorer_roles` of `["*"]` lets any verified '
    "caller restore one; empty, the default, answers 403. Answers 201 with the `TenantSummary`."
)
ROOT_REPLACE = "Replaces the root object only, not its label (`PUT …/label` renames the tenant)."
DUMP_DECLINE = "Not mounted when `declined_routes` names `tenant-dump`."
TRANSACTION_ANSWER = (
    "The `WriteBatchResult`: `results`, each with `status`, `iri`, `rp_path`, `id` and `version`"
)
ALL_OR_NOTHING = "The operations are written in one transaction, all or nothing."
LOOKUP_ANSWER = "Best match first, as a `LookupPage`, JSON only."
REFERRER_LABEL = (
    "Also each referrer's label, read for this page: `referrer_label` on each item, when its "
    "root states one."
)
REFERRERS_DESCRIPTION = (
    "Lists what refers to it, those the caller may read, with the count of those it may not."
)
COLLECTIONS_DESCRIPTION = (
    "Lists the collections that hold it, by name or by rule, those the caller may read, with the "
    "count of those it may not. On every root, service-written ones included, when some served "
    "class mixes in `ReferenceCollection`."
)
TRANSITION_DESCRIPTION = (
    "Moves it along its workflow to the body's state, with `If-Match`. On every class under a "
    "workflow, service-written ones included."
)
TRANSITIONS_DESCRIPTION = "Its recorded moves, oldest first. On every class under a workflow."
HISTORY_DESCRIPTION = (
    "The PROV-O activities that changed it, oldest first, as a `HistoryPage`, JSON only. On every "
    "root; `declined_routes` cannot decline it."
)
THREAD_DESCRIPTION = (
    "Oldest first, as a `ThreadPage`, JSON only. On every root when the schema imports "
    "`rp_discussion`, unless `declined_routes` names `comments`."
)
COMMENT_DESCRIPTION = (
    "The aggregate is not written. On every root when the schema imports `rp_discussion`, unless "
    "`declined_routes` names `comments`."
)
TARGET_THREAD_DESCRIPTION = (
    "The `ThreadPage` of the aggregate at the `target` IRI, whatever its class, as its own "
    "`comments` route answers it. A missing or repeated `target` is a bad query; an IRI that is no "
    "aggregate of the tenant, is not stored, has no served class or is unseen is not found, with "
    "one body. Mounted when the member `comments` routes are, so declining `comments` declines it."
)
TARGET_COMMENT_DESCRIPTION = (
    "The `Location` is the target's own `comments` path; the check comes before the body is read. "
    "Mounted when the member `comments` routes are, so declining `comments` declines it."
)
ASSIGNMENTS_DESCRIPTION = (
    "Oldest first, as an `AssignmentPage`, JSON only. On every class under a workflow, unless "
    "`declined_routes` names `assignees`."
)
SERVED_ON_FILES = "Served on the classes with `StoredFile`."
FILES_DECLINE = "Not mounted when `declined_routes` names `files`."
UPLOAD_DESCRIPTION = (
    "In place of the generic create: a `multipart/form-data` body of a `file` and a `document` part. "
    f"Answers 201 with `Location` and `ETag`. {SERVED_ON_FILES} {FILES_DECLINE}"
)
CONTENT_DESCRIPTION = f"{SERVED_ON_FILES} {FILES_DECLINE}"
CONTENT_REPLACE = (
    "Replaces the file and the document, with `If-Match` and the multipart body of an upload. "
    f"{SERVED_ON_FILES} {FILES_DECLINE}"
)
FILE_REMOVE = (
    "Removes it and the blobs only it names, with `If-Match`; answers 204. "
    f"{SERVED_ON_FILES} {FILES_DECLINE}"
)
PREFIX_LIST = "Ordered by prefix. Mounted when the schema imports `rp_prefixes`."
PREFIX_DECLARE = (
    "Answers 201 with the entry; a refused declaration answers 422 `invalid-prefix-declaration` or "
    "409 `prefix-taken`, each with the `field` at fault. Mounted when the schema imports `rp_prefixes`."
)
# What each public file says after its ``Needs:`` sentence, by the file's name.
PUBLIC_FILES = {
    "context.jsonld": "The generated JSON-LD context.",
    "shapes.ttl": "The generated SHACL shapes the service validates with, as Turtle.",
    "workflows.json": (
        "The workflows, and for each class that follows one whether its moves are served "
        "(`followed_by`), as JSON."
    ),
}

# What an aggregate listing says of its filters through references, which it also declares one parameter each for.
PATH_FILTER_DESCRIPTION = (
    f"A filter may go through up to {MAX_HOPS} references: "
    f"`<reference>{PATH}<slot>=<value>` or `<reference>{PATH}<slot>{CONTAINS}=<text>`."
)

# The problems of each kind of route, in the order of the status codes (the error matrix).
AUTHENTICATED = (problem_kinds.INVALID_TOKEN, problem_kinds.UNAVAILABLE)
IN_A_TENANT = (problem_kinds.FORBIDDEN, problem_kinds.NOT_FOUND)
READS = (*AUTHENTICATED, *IN_A_TENANT, problem_kinds.NOT_ACCEPTABLE)
WRITES = (*AUTHENTICATED, *IN_A_TENANT, problem_kinds.CONFLICT)
BODY = (
    problem_kinds.PAYLOAD_TOO_LARGE,
    problem_kinds.UNSUPPORTED_MEDIA_TYPE,
    problem_kinds.INVALID_BODY,
)
TAKES_A_KEY = (problem_kinds.KEY_CONFLICT, problem_kinds.NOT_ACCEPTABLE)
