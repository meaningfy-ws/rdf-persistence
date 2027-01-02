from __future__ import annotations

import re
import sys
from datetime import (
    date,
    datetime,
    time
)
from decimal import Decimal as _Decimal
from enum import Enum as _Enum
from typing import (
    Any as _Any,
    ClassVar as _ClassVar,
    Literal as _Literal,
    Optional as _Optional,
    Union as _Union
)

from pydantic import (
    BaseModel as _BaseModel,
    ConfigDict as _ConfigDict,
    Field as _Field,
    RootModel as _RootModel,
    SerializationInfo as _SerializationInfo,
    SerializerFunctionWrapHandler as _SerializerFunctionWrapHandler,
    field_validator,
    model_serializer
)
from rdf_persistence.access.adapters.generated.callers.rp_access_callers import (
    AccountSummary,
    CallerAccess,
    GrantSet,
    VerifiedCaller,
    Visibility
)
from rdf_persistence.access.domain.generated.rp_access import (
    Action,
    AgentCeiling,
    Grant,
    Policy,
    PolicyDocument,
    Prohibition,
    RelationCondition,
    RoleDefinition,
    RoleLevel,
    Rule,
    SlotRule
)
from rdf_persistence.access.domain.generated.rp_tenancy import (
    TenantAccess,
    TenantLabelled,
    TenantState,
    TenantSweepReport
)
from rdf_persistence.collaboration.services.generated.rp_collaboration_services import (
    History,
    Referrer,
    ReferrerList
)
from rdf_persistence.core.domain.generated.rp_annotations import (
    Described,
    Tracked
)
from rdf_persistence.core.domain.generated.rp_core import (
    AggregateKey,
    AggregateRoot,
    CommitMarker,
    DatabaseKind,
    DependenceLink,
    GraphKind,
    KeyDuplicate,
    ModuleKind,
    OnReferencedDelete,
    PendingLoad,
    Principal,
    RegistryEntry,
    RegistryKind,
    RpAnnotation,
    UniqueScope,
    WritesKind
)
from rdf_persistence.discussion.domain.generated.rp_discussion import (
    Anchor,
    Comment,
    Motivation,
    PostComment,
    PostReply,
    Selector,
    TextPositionSelector,
    TextQuoteSelector
)
from rdf_persistence.persistence.services.generated.rp_persistence_services import (
    AggregateHead,
    ChangeKind,
    CommitChange,
    Condition,
    Contains,
    Filter,
    KeysetPosition,
    ListCursor,
    ListPlan,
    ListProjection,
    ListRequest,
    LookupKind,
    LookupPlan,
    LookupRow,
    MemberJoin,
    MemberSource,
    Page,
    PagePosition,
    PlannedWrite,
    SearchHits,
    SearchPlan,
    WriteMethod
)
from rdf_persistence.prefixes.domain.generated.rp_prefixes import PrefixDeclaration
from rdf_persistence.provenance.domain.generated.rp_provenance import (
    Activity,
    Add,
    Generation,
    Invalidation,
    Provenanced,
    Remove,
    Replace
)
from rdf_persistence.workflow.domain.generated.rp_workflow import (
    Assignment,
    Transition,
    UnderWorkflow,
    Workflow,
    WorkflowTransition
)


metamodel_version = "1.12.0"
version = "None"


from rdf_persistence.core.domain.base import RpModel as ConfiguredBaseModel

linkml_meta = None

class FileChange(str, _Enum):
    "The change of a stored file that an ``after_commit`` or ``after_removal`` callback is told of."
    UPLOAD = "upload"
    "A new file aggregate was created from a multipart body."
    REPLACE = "replace"
    "The bytes and the document of a file aggregate were replaced."
    DOCUMENT = "document"
    "The document of a file aggregate was changed, its bytes kept."
    REMOVE = "remove"
    "The file aggregate was removed. Given to ``after_removal`` callbacks only."


class BodyMediaType(str, _Enum):
    "The media types a write body of a batch operation is sent in."
    APPLICATIONSOLIDUSJSON = "application/json"
    "Plain JSON, as a read answers it."
    APPLICATIONSOLIDUSLDPLUS_SIGNJSON = "application/ld+json"
    "JSON-LD with its own `@context`."


class ProblemSlug(str, _Enum):
    "The kinds of problem the toolkit answers with, by the last segment of their problem type IRI, with the underscores written as hyphens."
    INVALID_TOKEN = "invalid_token"
    "No bearer token, or one the service refuses."
    FORBIDDEN = "forbidden"
    "The caller may see the thing but is not allowed the action."
    NOT_FOUND = "not_found"
    "There is no such thing, or the caller cannot see it."
    CONFLICT = "conflict"
    "The write lost a race, or the thing to create already exists."
    KEY_CONFLICT = "key_conflict"
    "The write would give an aggregate a key value that another aggregate of its class holds."
    PREFIX_TAKEN = "prefix_taken"
    "The tenant already declares the prefix the declaration sends; the answer names the field."
    INVALID_PREFIX_DECLARATION = "invalid_prefix_declaration"
    "The prefix or the namespace of a declaration breaks its rule of form; the answer names the field."
    REFUSED = "refused"
    "A delete rule of the application refuses the removal; the answer carries the rule\u0027s message."
    IN_USE = "in_use"
    "The delete would leave other aggregates pointing at a class that refuses it; the answer names the referrers the caller may read, up to a limit, and counts the rest."
    PRECONDITION_REQUIRED = "precondition_required"
    "An update or a delete came without the version it expects."
    INVALID_BODY = "invalid_body"
    "The body is not a valid representation for its route."
    NOT_ACCEPTABLE = "not_acceptable"
    "The service produces nothing the client accepts."
    UNSUPPORTED_MEDIA_TYPE = "unsupported_media_type"
    "The route does not take the media type of the body."
    BAD_QUERY = "bad_query"
    "The query string is not one the route takes."
    UNAVAILABLE = "unavailable"
    "A store, the identity provider or the role definitions are not usable."
    TENANT_BEHIND = "tenant_behind"
    "The tenant\u0027s data follows an older schema version than the service runs; it is not served until migrated."
    PAYLOAD_TOO_LARGE = "payload_too_large"
    "The body is larger than the service takes."
    METHOD_NOT_ALLOWED = "method_not_allowed"
    "The route has no such method."
    INTERNAL_ERROR = "internal_error"
    "The service failed; the answer says no more."



class TenantCreate(TenantLabelled):
    "The body that creates a tenant, its label and the slots of the tenant\u0027s root object."
    root: _Any = _Field(default=..., title="Root", description="The slots of the tenant\u0027s root object, as the application\u0027s schema defines them.")
    store: _Optional[str] = _Field(default=None, title="Store", description="The name of the wired store that holds the tenant\u0027s database; absent means `default`. A name that is not wired is refused.")
    label: str = _Field(default=..., title="Label", description="The preferred label of the object.")

    @field_validator("label")
    def pattern_label(cls, v):
        pattern=re.compile("^\\S(?:.{0,198}\\S)?$")
        if isinstance(v, list):
            for element in v:
                if isinstance(element, str) and not pattern.fullmatch(element):
                    err_msg = "Invalid label format: " + str(element)
                    raise ValueError(err_msg)
        elif isinstance(v, str) and not pattern.fullmatch(v):
            err_msg = "Invalid label format: " + str(v)
            raise ValueError(err_msg)
        return v


class LabelUpdate(TenantLabelled):
    "The body that replaces the label of a tenant."
    label: str = _Field(default=..., title="Label", description="The preferred label of the object.")

    @field_validator("label")
    def pattern_label(cls, v):
        pattern=re.compile("^\\S(?:.{0,198}\\S)?$")
        if isinstance(v, list):
            for element in v:
                if isinstance(element, str) and not pattern.fullmatch(element):
                    err_msg = "Invalid label format: " + str(element)
                    raise ValueError(err_msg)
        elif isinstance(v, str) and not pattern.fullmatch(v):
            err_msg = "Invalid label format: " + str(v)
            raise ValueError(err_msg)
        return v


class FileCommit(ConfiguredBaseModel):
    "What a file commit tells an ``after_commit`` or ``after_removal`` callback: the tenant, the IRI and the version of the aggregate, the principal that stored or removed it, which change it was, and the aggregate as it was before."
    tenant: str = _Field(default=..., title="Tenant", description="The id of the tenant the file was stored in.")
    aggregate: str = _Field(default=..., title="Aggregate", description="The IRI of the file aggregate.")
    version: str = _Field(default=..., title="Version", description="The version token the aggregate was committed at, as the answer\u0027s ``ETag`` holds it; for a removal, the version the aggregate was removed at.")
    principal: str = _Field(default=..., title="Principal", description="The id of the principal that stored or removed the file.")
    change: FileChange = _Field(default=..., title="Change", description="Which change was committed.")
    previous: _Optional[_Any] = _Field(default=None, title="Previous", description="The file aggregate as it was before the change, as the model of its stored class; absent after an upload, and when the earlier aggregate does not decode.")


class Authorised(ConfiguredBaseModel):
    "What a route\u0027s access check settled: the caller\u0027s principal, its access to the tenant, and the IRI of the tenant or aggregate it was checked on, which the route then acts on, and the global roles the token granted the caller."
    principal: str = _Field(default=..., title="Principal", description="The user account the token identifies.")
    agent: _Optional[str] = _Field(default=None, title="Agent", description="The principal IRI of a service agent: the one a ceiling applies to, or the one acting for a caller\u0027s principal (from the token\u0027s `act` claim, absent when the principal acts for itself).")
    caller_access: CallerAccess = _Field(default=..., title="Caller access", description="The caller\u0027s access to the tenant, as the access check loaded it.")
    checked_target: str = _Field(default=..., title="Checked target", description="The IRI of the tenant or aggregate the access check was made on, which the route acts on.")
    global_roles: _Optional[list[str]] = _Field(default=None, title="Global roles", description="The system-level roles the token grants the principal.")


class Problem(ConfiguredBaseModel):
    "An RFC 9457 problem detail, the body of every error answer of the service."
    type: str = _Field(default=..., title="Problem type", description="The IRI that identifies the kind of problem.")
    title: str = _Field(default=..., title="Problem title", description="A short, fixed summary of the kind of problem.")
    status: int = _Field(default=..., title="Problem status", description="The HTTP status code of the answer.")
    detail: _Optional[str] = _Field(default=None, title="Problem detail", description="An explanation of this occurrence of the problem.")
    instance: _Optional[str] = _Field(default=None, title="Problem instance", description="The IRI that identifies this occurrence of the problem.")


class InUseProblem(Problem):
    "The problem detail of a delete refused because other aggregates still point at the resource: it names up to the configured number of referrers the caller may read, and counts the rest."
    referrers: _Optional[list[Referrer]] = _Field(default=None, title="Referrers", description="The aggregates that point at the resource, ordered by IRI and slot.")
    hidden_count: _Optional[int] = _Field(default=None, title="Hidden count", description="The number of referrers or members the caller may not read, so are not listed.", ge=0)
    more_count: _Optional[int] = _Field(default=None, title="More count", description="The number of referrers the caller may read but the answer does not name, past the limit.", ge=0)
    type: str = _Field(default=..., title="Problem type", description="The IRI that identifies the kind of problem.")
    title: str = _Field(default=..., title="Problem title", description="A short, fixed summary of the kind of problem.")
    status: int = _Field(default=..., title="Problem status", description="The HTTP status code of the answer.")
    detail: _Optional[str] = _Field(default=None, title="Problem detail", description="An explanation of this occurrence of the problem.")
    instance: _Optional[str] = _Field(default=None, title="Problem instance", description="The IRI that identifies this occurrence of the problem.")


class PrefixDeclarationBody(ConfiguredBaseModel):
    "The body that declares or replaces a prefix of the tenant. It carries no pattern: a prefix or a namespace of the wrong form is the service\u0027s refusal, naming the field, not the parser\u0027s (tenant-prefix-registry D-2)."
    prefix_name: str = _Field(default=..., title="Prefix name", description="The prefix a tenant declares, as written before the colon of a compact IRI.")
    namespace_iri: str = _Field(default=..., title="Namespace IRI", description="The namespace IRI a prefix stands for.")


class PrefixProblem(Problem):
    "The problem detail of a prefix declaration refused for its form or because the tenant already declares the prefix: it names the field at fault."
    field: str = _Field(default=..., title="Problem field", description="The name of the field of the body the problem is about.")
    type: str = _Field(default=..., title="Problem type", description="The IRI that identifies the kind of problem.")
    title: str = _Field(default=..., title="Problem title", description="A short, fixed summary of the kind of problem.")
    status: int = _Field(default=..., title="Problem status", description="The HTTP status code of the answer.")
    detail: _Optional[str] = _Field(default=None, title="Problem detail", description="An explanation of this occurrence of the problem.")
    instance: _Optional[str] = _Field(default=None, title="Problem instance", description="The IRI that identifies this occurrence of the problem.")


class MemberPage(ConfiguredBaseModel):
    "One page of the members of a collection that the caller may read, and the number of members left out because the caller may not read them. It pages by offset, so it carries no cursor."
    items: list[_Any] = _Field(default=..., title="Items", description="The objects of the page; framed aggregates, aggregate summaries, or tenant summaries.")
    total: int = _Field(default=..., title="Total", description="The number of objects in the whole listing.", ge=0)
    limit: int = _Field(default=..., title="Limit", description="The most objects the page can hold.", ge=1, le=200)
    offset: int = _Field(default=..., title="Offset", description="The position of the page\u0027s first object in the whole listing.", ge=0, le=9007199254740991)
    hidden_count: int = _Field(default=..., title="Hidden count", description="The number of referrers or members the caller may not read, so are not listed.", ge=0)


class ReferrerPage(ConfiguredBaseModel):
    "One page of the aggregates that refer to one aggregate and that the caller may read, and the number of referrer aggregates left out because the caller may not read them."
    referrers: list[Referrer] = _Field(default=..., title="Referrers", description="The aggregates that point at the resource, ordered by IRI and slot.")
    total: int = _Field(default=..., title="Total", description="The number of objects in the whole listing.", ge=0)
    limit: int = _Field(default=..., title="Limit", description="The most objects the page can hold.", ge=1, le=200)
    offset: int = _Field(default=..., title="Offset", description="The position of the page\u0027s first object in the whole listing.", ge=0, le=9007199254740991)
    hidden_count: int = _Field(default=..., title="Hidden count", description="The number of referrers or members the caller may not read, so are not listed.", ge=0)


class CollectionRef(ConfiguredBaseModel):
    "One collection that holds an aggregate: its IRI, its schema class, the address it is served at, and whether it holds the aggregate only by its rule."
    collection: str = _Field(default=..., title="Collection", description="The IRI of the collection.")
    collection_class: str = _Field(default=..., title="Collection class", description="The name of the schema class of the collection.")
    collection_rp_path: _Optional[str] = _Field(default=None, title="Collection path", description="The path the service serves the collection\u0027s class at, with ``collection_id`` the address of the collection; set together with ``collection_id``, and absent when the class is not served.")
    collection_id: _Optional[str] = _Field(default=None, title="Collection id", description="The id of the collection in its path, set together with ``collection_rp_path`` and absent when that is.")
    by_rule: bool = _Field(default=..., title="By rule", description="True when the collection holds the aggregate by its rule only; false when it names it, whether or not its rule also selects it.")


class CollectionPage(ConfiguredBaseModel):
    "One page of the collections that hold an aggregate, by name or by rule, and that the caller may read, and the number of holding collections left out because the caller may not read them."
    collections: list[CollectionRef] = _Field(default=..., title="Collections", description="The collections that hold the aggregate on this page, ordered by IRI.")
    total: int = _Field(default=..., title="Total", description="The number of objects in the whole listing.", ge=0)
    limit: int = _Field(default=..., title="Limit", description="The most objects the page can hold.", ge=1, le=200)
    offset: int = _Field(default=..., title="Offset", description="The position of the page\u0027s first object in the whole listing.", ge=0, le=9007199254740991)
    hidden_count: int = _Field(default=..., title="Hidden count", description="The number of referrers or members the caller may not read, so are not listed.", ge=0)


class LookupItem(ConfiguredBaseModel):
    "One aggregate a lookup found: its IRI, the class name and path it is served at, its id in the path, and its label as the label rule shows it (none when it has no label value)."
    iri: str = _Field(default=..., title="Result IRI", description="The IRI of the aggregate written.")
    type: str = _Field(default=..., title="Problem type", description="The name of the most specific served class of the aggregate.")
    rp_path: str = _Field(default=..., title="Result path", description="The path the service serves the aggregate\u0027s class at.")
    id: str = _Field(default=..., title="Result id", description="The id of the aggregate in its path.")
    label: _Optional[_Any] = _Field(default=None, title="Label", description="The aggregate\u0027s label as the label rule shows it: a value, or a list of values, a language string\u0027s values as value and language objects; absent when there is none.")


class LookupPage(ConfiguredBaseModel):
    "The aggregates a lookup found, best match first; it counts nothing."
    items: list[LookupItem] = _Field(default=..., title="Items", description="The objects of the page; framed aggregates, aggregate summaries, or tenant summaries.")


class SearchPage(ConfiguredBaseModel):
    "The aggregates a search found, best match first; it counts nothing."
    items: list[LookupItem] = _Field(default=..., title="Items", description="The objects of the page; framed aggregates, aggregate summaries, or tenant summaries.")
    next_offset: _Optional[int] = _Field(default=None, title="Next offset", description="The offset of the page that follows; absent on the last page.", ge=1)


class GraphqlRequest(ConfiguredBaseModel):
    "The body of a GraphQL request (GraphQL over HTTP)."
    query: str = _Field(default=..., title="Query", description="The GraphQL document.")
    variables: _Optional[_Any] = _Field(default=None, title="Variables", description="The values of the document\u0027s variables, a JSON object.")
    operationName: _Optional[str] = _Field(default=None, title="Operation name", description="Which operation of the document to run; its JSON key is ``operationName``.")


class TransitionRequest(ConfiguredBaseModel):
    "The body of a move of an aggregate along its workflow."
    target_state: str = _Field(default=..., title="Target state", description="The name of the state the aggregate moves to.")
    comment: _Optional[str] = _Field(default=None, title="Comment", description="A comment posted with the move; blank is none.")

    @field_validator("target_state")
    def pattern_target_state(cls, v):
        pattern=re.compile("^[a-z][a-z0-9_-]*$")
        if isinstance(v, list):
            for element in v:
                if isinstance(element, str) and not pattern.fullmatch(element):
                    err_msg = "Invalid target_state format: " + str(element)
                    raise ValueError(err_msg)
        elif isinstance(v, str) and not pattern.fullmatch(v):
            err_msg = "Invalid target_state format: " + str(v)
            raise ValueError(err_msg)
        return v


class TransitionPage(ConfiguredBaseModel):
    "One page of the recorded moves of an aggregate, oldest first."
    transitions: list[Transition] = _Field(default=..., title="Transitions", description="The recorded moves of the aggregate on this page, oldest first.")
    total: int = _Field(default=..., title="Total", description="The number of objects in the whole listing.", ge=0)
    limit: int = _Field(default=..., title="Limit", description="The most objects the page can hold.", ge=1, le=200)
    offset: int = _Field(default=..., title="Offset", description="The position of the page\u0027s first object in the whole listing.", ge=0, le=9007199254740991)


class CommentRequest(ConfiguredBaseModel):
    "The body of a comment on an aggregate: the text, the roles that may see it, the aggregates it points to and, for a reply, the comment it answers, or else the part of the aggregate it is about."
    body_value: str = _Field(default=..., title="Body value", description="The text of the comment.")
    comment_audience: _Optional[list[str]] = _Field(default=None, title="Comment audience", description="The names of the roles that may see the comment; none means everyone who may read the aggregate.")
    comment_references: _Optional[list[str]] = _Field(default=None, title="Comment references", description="The IRIs of other aggregates the comment points to.")
    replies_to: _Optional[str] = _Field(default=None, title="Replies to", description="The IRI of the comment this one answers.")
    anchor: _Optional[Anchor] = _Field(default=None, title="Anchor", description="The part of the target the comment is about; none means the target as a whole.")
    fields: _Optional[_Any] = _Field(default=None, title="Fields", description="The values of the slots the schema\u0027s declared extension of the comment adds, as a JSON object; a key the extension does not add is refused.")


class ThreadPage(ConfiguredBaseModel):
    "One page of the comments on an aggregate, oldest first."
    comments: list[Comment] = _Field(default=..., title="Comments", description="The comments on the aggregate on this page, oldest first.")
    total: int = _Field(default=..., title="Total", description="The number of objects in the whole listing.", ge=0)
    limit: int = _Field(default=..., title="Limit", description="The most objects the page can hold.", ge=1, le=200)
    offset: int = _Field(default=..., title="Offset", description="The position of the page\u0027s first object in the whole listing.", ge=0, le=9007199254740991)
    authors: _Optional[list[PersonName]] = _Field(default=None, title="Authors", description="The principals that wrote the comments on this page and that the identity provider names, sorted by principal; empty when it names none.")
    audience_roles: _Optional[list[str]] = _Field(default=None, title="Audience roles", description="The sorted names of the roles a comment may address, defined at tenant or aggregate level.")
    caller_roles: _Optional[list[str]] = _Field(default=None, title="Caller roles", description="The sorted names of the roles the caller holds on the aggregate.")
    caller: _Optional[str] = _Field(default=None, title="Caller", description="The IRI of the principal who asks, whether or not this page lists it.")
    names_read: _Optional[bool] = _Field(default=None, title="Names read", description="Whether the identity provider could be asked for the names on this page. When true, a principal without a name is one the provider does not name; when false, nothing is known of the names.")


class HistoryPage(ConfiguredBaseModel):
    "One page of the history of an aggregate, oldest first: the activities that generated or invalidated a version of it, each dumped as its own activity class (model-extension D-6)."
    items: list[_Any] = _Field(default=..., title="Items", description="The objects of the page; framed aggregates, aggregate summaries, or tenant summaries.")
    limit: int = _Field(default=..., title="Limit", description="The most objects the page can hold.", ge=1, le=200)
    offset: int = _Field(default=..., title="Offset", description="The position of the page\u0027s first object in the whole listing.", ge=0, le=9007199254740991)
    next_offset: _Optional[int] = _Field(default=None, title="Next offset", description="The offset of the page that follows; absent on the last page.", ge=1)


class AssigneesRequest(ConfiguredBaseModel):
    "The body that replaces the assignees of an aggregate: the principals it is assigned to; an empty list clears them, a body without the list is refused."
    assigned_to: list[str] = _Field(default=..., title="Assigned to", description="The principals the aggregate is assigned to, each one who may read it. The toolkit owns the slot: only an assignment or a clearing transition changes it.")


class AssignmentPage(ConfiguredBaseModel):
    "One page of the changes of the assignees of an aggregate, oldest first."
    assignments: list[Assignment] = _Field(default=..., title="Assignments", description="The changes of the aggregate\u0027s assignees on this page, oldest first.")
    total: int = _Field(default=..., title="Total", description="The number of objects in the whole listing.", ge=0)
    limit: int = _Field(default=..., title="Limit", description="The most objects the page can hold.", ge=1, le=200)
    offset: int = _Field(default=..., title="Offset", description="The position of the page\u0027s first object in the whole listing.", ge=0, le=9007199254740991)


class PersonName(ConfiguredBaseModel):
    "A principal and the name it is shown with, when the identity provider names it. It carries no email and no username."
    principal: str = _Field(default=..., title="Principal", description="The principal\u0027s IRI.")
    display_name: _Optional[str] = _Field(default=None, title="Display name", description="The name the identity provider shows for the principal; absent when unknown.")


class AssignablePrincipal(ConfiguredBaseModel):
    "A principal of the tenant who may be assigned, with the roles it holds on the tenant."
    principal: str = _Field(default=..., title="Principal", description="The principal\u0027s IRI.")
    display_name: _Optional[str] = _Field(default=None, title="Display name", description="The name the identity provider shows for the principal; absent when unknown.")
    tenant_roles: _Optional[list[str]] = _Field(default=None, title="Tenant roles", description="The sorted names of the roles the principal holds on the tenant.")


class AssignablePage(ConfiguredBaseModel):
    "One page of the principals of a tenant who may be assigned, sorted by principal."
    principals: list[AssignablePrincipal] = _Field(default=..., title="Principals", description="The assignable principals on this page, sorted by principal.")
    total: int = _Field(default=..., title="Total", description="The number of objects in the whole listing.", ge=0)
    limit: int = _Field(default=..., title="Limit", description="The most objects the page can hold.", ge=1, le=200)
    offset: int = _Field(default=..., title="Offset", description="The position of the page\u0027s first object in the whole listing.", ge=0, le=9007199254740991)
    caller: _Optional[str] = _Field(default=None, title="Caller", description="The IRI of the principal who asks, whether or not this page lists it.")
    names_read: _Optional[bool] = _Field(default=None, title="Names read", description="Whether the identity provider could be asked for the names on this page. When true, a principal without a name is one the provider does not name; when false, nothing is known of the names.")


class WriteOperation(ConfiguredBaseModel):
    "One write of a transaction a client asks for: the method, the path of the aggregate\u0027s class, the id of the aggregate it replaces or deletes, the version it expects and the body it writes."
    method: WriteMethod = _Field(default=..., title="Operation method", description="`POST` creates, `PUT` replaces and `DELETE` deletes the aggregate.")
    rp_path: str = _Field(default=..., title="Operation path", description="The path the service serves the aggregate\u0027s class at.")
    id: _Optional[str] = _Field(default=None, title="Operation id", description="The id of the aggregate a `PUT` replaces or a `DELETE` deletes; none for a `POST`.")
    if_match: _Optional[str] = _Field(default=None, title="Operation If-Match", description="The version a `PUT` or a `DELETE` expects, written as the `If-Match` header of its own route.")
    body: _Optional[_Any] = _Field(default=None, title="Operation body", description="The JSON body of a `POST` or a `PUT`, as its own route takes it; none for a `DELETE`.")
    content_type: _Optional[BodyMediaType] = _Field(default=None, title="Operation content type", description="The media type of `body`, as the `Content-Type` of its own route; plain JSON when absent.")


class WriteBatch(ConfiguredBaseModel):
    "The writes a client asks the service to apply in one transaction, all or none."
    operations: list[WriteOperation] = _Field(default=..., title="Operations", description="The writes of the transaction, applied in this order.", min_length=1)


class WriteResult(ConfiguredBaseModel):
    "What one write of a transaction did: the HTTP status its own route would answer, the IRI and address of the aggregate and its new version, none for a delete."
    status: int = _Field(default=..., title="Result status", description="The HTTP status the write\u0027s own route answers on success (201, 200 or 204).")
    iri: str = _Field(default=..., title="Result IRI", description="The IRI of the aggregate written.")
    rp_path: str = _Field(default=..., title="Result path", description="The path the service serves the aggregate\u0027s class at.")
    id: str = _Field(default=..., title="Result id", description="The id of the aggregate in its path.")
    version: _Optional[str] = _Field(default=None, title="Result version", description="The new version of the aggregate; none for a delete.")


class WriteBatchResult(ConfiguredBaseModel):
    "The result of each write of a transaction, in the order the client sent them."
    results: list[WriteResult] = _Field(default=..., title="Results", description="One result per write, in the order of the operations.")


class ProblemKind(ConfiguredBaseModel):
    "A kind of problem the service answers with: the slug that ends its problem type IRI, its fixed title and the HTTP status it comes with."
    slug: str = _Field(default=..., title="Problem slug", description="The last segment of the problem type IRI, lower case words joined by hyphens.")
    title: str = _Field(default=..., title="Problem title", description="A short, fixed summary of the kind of problem.")
    status: int = _Field(default=..., title="Problem status", description="The HTTP status code of the answer.")

    @field_validator("slug")
    def pattern_slug(cls, v):
        pattern=re.compile("^[a-z]+(?:-[a-z]+)*$")
        if isinstance(v, list):
            for element in v:
                if isinstance(element, str) and not pattern.fullmatch(element):
                    err_msg = "Invalid slug format: " + str(element)
                    raise ValueError(err_msg)
        elif isinstance(v, str) and not pattern.fullmatch(v):
            err_msg = "Invalid slug format: " + str(v)
            raise ValueError(err_msg)
        return v


class ServedWorkflowClass(ConfiguredBaseModel):
    "A served root class that follows a workflow, with the workflow\u0027s name."
    class_name: str = _Field(default=..., title="Class name", description="The name of the schema class.")
    workflow_name: str = _Field(default=..., title="Workflow name", description="The name the workflow goes by, which the workflow annotation of a class refers to.")
    moves_served: bool = _Field(default=..., title="Moves served", description="Whether the route that moves an aggregate of the class between states is mounted; false when the service declined it for the class.")

    @field_validator("workflow_name")
    def pattern_workflow_name(cls, v):
        pattern=re.compile("^[a-z][a-z0-9-]*$")
        if isinstance(v, list):
            for element in v:
                if isinstance(element, str) and not pattern.fullmatch(element):
                    err_msg = "Invalid workflow_name format: " + str(element)
                    raise ValueError(err_msg)
        elif isinstance(v, str) and not pattern.fullmatch(v):
            err_msg = "Invalid workflow_name format: " + str(v)
            raise ValueError(err_msg)
        return v


class ServedWorkflows(ConfiguredBaseModel):
    "The workflows of the service, as the files define them, and the served root classes that follow each, sorted by class name; published at ``workflows.json`` beside the context."
    workflows: _Optional[list[Workflow]] = _Field(default=None, title="Workflows", description="The workflows of the service, one per name.")
    followed_by: _Optional[list[ServedWorkflowClass]] = _Field(default=None, title="Followed by", description="The served root classes that follow a workflow, sorted by class name.")


class ProtectedResourceMetadata(ConfiguredBaseModel):
    "The RFC 9728 document that tells an MCP client which issuers give tokens for the endpoint."
    resource: str = _Field(default=..., title="Metadata resource", description="The canonical URI of the MCP endpoint, the audience its tokens name.")
    authorization_servers: list[str] = _Field(default=..., title="Metadata authorization servers", description="The issuers a client gets tokens from.")
    bearer_methods_supported: _Optional[list[str]] = _Field(default=None, title="Bearer methods supported", description="The ways the endpoint takes a bearer token, such as `header`.")


class QueryParameter(ConfiguredBaseModel):
    "One name and value pair of the query of a listing."
    name: str = _Field(default=..., title="Parameter name", description="The name of the query parameter.")
    value: str = _Field(default=..., title="Parameter value", description="The value of the query parameter, as text.")


class TenantPageArguments(ConfiguredBaseModel):
    "The arguments of the tool that lists the tenants the caller may see."
    limit: _Optional[int] = _Field(default=None, title="Limit", description="The most objects the page can hold.", ge=1, le=200)
    offset: _Optional[int] = _Field(default=None, title="Offset", description="The position of the page\u0027s first object in the whole listing.", ge=0, le=9007199254740991)


class ClassArguments(ConfiguredBaseModel):
    "The arguments of the tool that describes one served class."
    class_name: str = _Field(default=..., title="Class name", description="The name of the schema class.")


class ListArguments(ConfiguredBaseModel):
    "The arguments of the tool that lists the aggregates of one class of a tenant."
    tenant: str = _Field(default=..., title="Tenant id", description="The tenant\u0027s id, as in a REST path.")
    class_name: str = _Field(default=..., title="Class name", description="The name of the schema class.")
    query: _Optional[list[QueryParameter]] = _Field(default=None, title="List query", description="The name and value pairs that filter, sort or search the listing, as the REST query takes them.")
    limit: _Optional[int] = _Field(default=None, title="Limit", description="The most objects the page can hold.", ge=1, le=200)
    offset: _Optional[int] = _Field(default=None, title="Offset", description="The position of the page\u0027s first object in the whole listing.", ge=0, le=9007199254740991)


class ReadArguments(ConfiguredBaseModel):
    "The arguments of the tool that reads one aggregate."
    tenant: str = _Field(default=..., title="Tenant id", description="The tenant\u0027s id, as in a REST path.")
    iri: str = _Field(default=..., title="Result IRI", description="The IRI of the aggregate to read.")


class LookupArguments(ConfiguredBaseModel):
    "The arguments of the tool that looks aggregates up by their label."
    tenant: str = _Field(default=..., title="Tenant id", description="The tenant\u0027s id, as in a REST path.")
    text: str = _Field(default=..., title="Lookup text", description="The text to find in the labels of the aggregates.")
    class_names: _Optional[list[str]] = _Field(default=None, title="Class names", description="The names of the served classes the lookup is limited to; absent means all.")
    limit: _Optional[int] = _Field(default=None, title="Limit", description="The most objects the page can hold.", ge=1, le=200)


class CreateArguments(ConfiguredBaseModel):
    "The arguments of the tool that creates an aggregate."
    tenant: str = _Field(default=..., title="Tenant id", description="The tenant\u0027s id, as in a REST path.")
    class_name: str = _Field(default=..., title="Class name", description="The name of the schema class.")
    document: _Any = _Field(default=..., title="Document", description="The aggregate\u0027s body as a JSON object, as its REST route takes and answers it.")


class ReplaceArguments(ConfiguredBaseModel):
    "The arguments of the tool that replaces an aggregate at the version the caller read."
    tenant: str = _Field(default=..., title="Tenant id", description="The tenant\u0027s id, as in a REST path.")
    iri: str = _Field(default=..., title="Result IRI", description="The IRI of the aggregate to replace.")
    version: str = _Field(default=..., title="Result version", description="The version the caller read, which the replace expects.")
    document: _Any = _Field(default=..., title="Document", description="The aggregate\u0027s body as a JSON object, as its REST route takes and answers it.")


class MoveArguments(ConfiguredBaseModel):
    "The arguments of the tool that moves an aggregate along its workflow."
    tenant: str = _Field(default=..., title="Tenant id", description="The tenant\u0027s id, as in a REST path.")
    iri: str = _Field(default=..., title="Result IRI", description="The IRI of the aggregate to move.")
    version: str = _Field(default=..., title="Result version", description="The version the caller read, which the move expects.")
    target_state: str = _Field(default=..., title="Target state", description="The name of the state the aggregate moves to.")
    comment: _Optional[str] = _Field(default=None, title="Comment", description="A comment posted with the move; blank is none.")

    @field_validator("target_state")
    def pattern_target_state(cls, v):
        pattern=re.compile("^[a-z][a-z0-9_-]*$")
        if isinstance(v, list):
            for element in v:
                if isinstance(element, str) and not pattern.fullmatch(element):
                    err_msg = "Invalid target_state format: " + str(element)
                    raise ValueError(err_msg)
        elif isinstance(v, str) and not pattern.fullmatch(v):
            err_msg = "Invalid target_state format: " + str(v)
            raise ValueError(err_msg)
        return v


class DeleteArguments(ConfiguredBaseModel):
    "The arguments of the tool that deletes an aggregate at the version the caller read."
    tenant: str = _Field(default=..., title="Tenant id", description="The tenant\u0027s id, as in a REST path.")
    iri: str = _Field(default=..., title="Result IRI", description="The IRI of the aggregate to delete.")
    version: str = _Field(default=..., title="Result version", description="The version the caller read, which the delete expects.")


class ClassDescription(ConfiguredBaseModel):
    "What a served class is, as the describe tool answers it: its description, whether it is writable, its workflow states and its body\u0027s JSON Schema."
    class_name: str = _Field(default=..., title="Class name", description="The name of the schema class.")
    description: _Optional[str] = _Field(default=None, title="Class description", description="What the served class is for, as its schema describes it.")
    writable: bool = _Field(default=..., title="Writable", description="Whether the caller\u0027s surface may create, replace or delete aggregates of the class.")
    workflow_states: _Optional[list[str]] = _Field(default=None, title="Workflow states", description="The names of the states, lower case, starting with a letter, with digits, hyphens and underscores. The IRI of a state is the workflow\u0027s identifier, a slash and its name.")
    body_schema: _Any = _Field(default=..., title="Body schema", description="The JSON Schema of the class\u0027s body, as a JSON object.")

    @field_validator("workflow_states")
    def pattern_workflow_states(cls, v):
        pattern=re.compile("^[a-z][a-z0-9_-]*$")
        if isinstance(v, list):
            for element in v:
                if isinstance(element, str) and not pattern.fullmatch(element):
                    err_msg = "Invalid workflow_states format: " + str(element)
                    raise ValueError(err_msg)
        elif isinstance(v, str) and not pattern.fullmatch(v):
            err_msg = "Invalid workflow_states format: " + str(v)
            raise ValueError(err_msg)
        return v


class AggregateRead(ConfiguredBaseModel):
    "One aggregate as a tool answers it, with its IRI, class, version, the actions the caller may take and its document."
    iri: str = _Field(default=..., title="Result IRI", description="The IRI of the aggregate.")
    class_name: str = _Field(default=..., title="Class name", description="The name of the schema class.")
    version: str = _Field(default=..., title="Result version", description="The current version of the aggregate.")
    allowed_actions: _Optional[list[Action]] = _Field(default=None, title="Aggregate actions", description="The actions the caller may take on the aggregate, in the order read, modify, delete, administer.")
    document: _Any = _Field(default=..., title="Document", description="The aggregate\u0027s body as a JSON object, as its REST route takes and answers it.")


class AggregatePage(ConfiguredBaseModel):
    "One page of the aggregates of a class, as the list tool answers it."
    items: _Optional[list[_Any]] = _Field(default=None, title="Items", description="The objects of the page; framed aggregates, aggregate summaries, or tenant summaries.")
    total: int = _Field(default=..., title="Total", description="The number of objects in the whole listing.", ge=0)
    limit: int = _Field(default=..., title="Limit", description="The most objects the page can hold.", ge=1, le=200)
    offset: int = _Field(default=..., title="Offset", description="The position of the page\u0027s first object in the whole listing.", ge=0, le=9007199254740991)


class Deleted(ConfiguredBaseModel):
    "The answer of the tool that deleted an aggregate."
    iri: str = _Field(default=..., title="Result IRI", description="The IRI of the aggregate that was deleted.")


# Model rebuild
# see https://pydantic-docs.helpmanual.io/usage/models/#rebuilding-a-model
TenantCreate.model_rebuild()
LabelUpdate.model_rebuild()
FileCommit.model_rebuild()
Authorised.model_rebuild()
Problem.model_rebuild()
InUseProblem.model_rebuild()
PrefixDeclarationBody.model_rebuild()
PrefixProblem.model_rebuild()
MemberPage.model_rebuild()
ReferrerPage.model_rebuild()
CollectionRef.model_rebuild()
CollectionPage.model_rebuild()
LookupItem.model_rebuild()
LookupPage.model_rebuild()
SearchPage.model_rebuild()
GraphqlRequest.model_rebuild()
TransitionRequest.model_rebuild()
TransitionPage.model_rebuild()
CommentRequest.model_rebuild()
ThreadPage.model_rebuild()
HistoryPage.model_rebuild()
AssigneesRequest.model_rebuild()
AssignmentPage.model_rebuild()
PersonName.model_rebuild()
AssignablePrincipal.model_rebuild()
AssignablePage.model_rebuild()
WriteOperation.model_rebuild()
WriteBatch.model_rebuild()
WriteResult.model_rebuild()
WriteBatchResult.model_rebuild()
ProblemKind.model_rebuild()
ServedWorkflowClass.model_rebuild()
ServedWorkflows.model_rebuild()
ProtectedResourceMetadata.model_rebuild()
QueryParameter.model_rebuild()
TenantPageArguments.model_rebuild()
ClassArguments.model_rebuild()
ListArguments.model_rebuild()
ReadArguments.model_rebuild()
LookupArguments.model_rebuild()
CreateArguments.model_rebuild()
ReplaceArguments.model_rebuild()
MoveArguments.model_rebuild()
DeleteArguments.model_rebuild()
ClassDescription.model_rebuild()
AggregateRead.model_rebuild()
AggregatePage.model_rebuild()
Deleted.model_rebuild()
