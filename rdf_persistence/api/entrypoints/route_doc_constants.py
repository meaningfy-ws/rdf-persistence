"""The constants the pieces of the OpenAPI document share: names, notes, body lists and problem sets.

They sit below ``route_docs`` (the builders of the fragments), which the tenant and aggregate
routes' documents and the components all read (split-the-api-kit D-3, D-4).
"""

from rdf_persistence.access.adapters.generated.callers.rp_access_callers import GrantSet
from rdf_persistence.api.entrypoints import problems
from rdf_persistence.api.entrypoints.generated.rp_api_entrypoints import (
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
CASCADE_DESCRIPTION = "With ?cascade=members, removes its members too, all or nothing."

# What an aggregate listing says of its filters beyond the one parameter per slot (no parameter is added).
PATH_FILTER_DESCRIPTION = (
    f"A filter may go through up to {MAX_HOPS} references: "
    f"`<reference>{PATH}<slot>=<value>` or `<reference>{PATH}<slot>{CONTAINS}=<text>`."
)

# The problems of each kind of route, in the order of the status codes (the error matrix).
AUTHENTICATED = (problems.INVALID_TOKEN, problems.UNAVAILABLE)
IN_A_TENANT = (problems.FORBIDDEN, problems.NOT_FOUND)
READS = (*AUTHENTICATED, *IN_A_TENANT, problems.NOT_ACCEPTABLE)
WRITES = (*AUTHENTICATED, *IN_A_TENANT, problems.CONFLICT)
BODY = (problems.PAYLOAD_TOO_LARGE, problems.UNSUPPORTED_MEDIA_TYPE, problems.INVALID_BODY)
