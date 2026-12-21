"""RDF Persistence.

The domain and the generated classes are imported at once. The adapters and the services are loaded
on first use (``__getattr__``), so importing ``rdf_persistence.core.domain``, as every consumer's
generated module does, loads no HTTP client or service (PD-8c).
"""

from importlib import import_module
from importlib.metadata import version
from types import ModuleType
from typing import TYPE_CHECKING, Any

from rdf_persistence.access.domain.generated.rp_access import (
    Action as Action,
)
from rdf_persistence.access.domain.generated.rp_access import (
    AgentCeiling as AgentCeiling,
)
from rdf_persistence.access.domain.generated.rp_access import (
    Grant as Grant,
)
from rdf_persistence.access.domain.generated.rp_access import (
    Policy as Policy,
)
from rdf_persistence.access.domain.generated.rp_access import (
    PolicyDocument as PolicyDocument,
)
from rdf_persistence.access.domain.generated.rp_access import (
    Prohibition as Prohibition,
)
from rdf_persistence.access.domain.generated.rp_access import (
    RelationCondition as RelationCondition,
)
from rdf_persistence.access.domain.generated.rp_access import (
    RoleDefinition as RoleDefinition,
)
from rdf_persistence.access.domain.generated.rp_access import (
    RoleLevel as RoleLevel,
)
from rdf_persistence.access.domain.generated.rp_access import (
    Rule as Rule,
)
from rdf_persistence.access.domain.generated.rp_access import (
    SlotRule as SlotRule,
)
from rdf_persistence.access.domain.generated.rp_tenancy import (
    TenantAccess as TenantAccess,
)
from rdf_persistence.access.domain.generated.rp_tenancy import (
    TenantLabelled as TenantLabelled,
)
from rdf_persistence.access.domain.generated.rp_tenancy import (
    TenantState as TenantState,
)
from rdf_persistence.access.domain.generated.rp_tenancy import (
    TenantSweepReport as TenantSweepReport,
)
from rdf_persistence.collaboration.domain.generated.rp_collections import (
    MembershipRule as MembershipRule,
)
from rdf_persistence.collaboration.domain.generated.rp_collections import (
    ReferenceCollection as ReferenceCollection,
)
from rdf_persistence.collaboration.domain.generated.rp_collections import (
    SlotEquality as SlotEquality,
)
from rdf_persistence.collaboration.domain.generated.rp_discussion import (
    Anchor as Anchor,
)
from rdf_persistence.collaboration.domain.generated.rp_discussion import (
    Comment as Comment,
)
from rdf_persistence.collaboration.domain.generated.rp_discussion import (
    Motivation as Motivation,
)
from rdf_persistence.collaboration.domain.generated.rp_discussion import (
    PostComment as PostComment,
)
from rdf_persistence.collaboration.domain.generated.rp_discussion import (
    PostReply as PostReply,
)
from rdf_persistence.collaboration.domain.generated.rp_discussion import (
    Selector as Selector,
)
from rdf_persistence.collaboration.domain.generated.rp_discussion import (
    TextPositionSelector as TextPositionSelector,
)
from rdf_persistence.collaboration.domain.generated.rp_discussion import (
    TextQuoteSelector as TextQuoteSelector,
)
from rdf_persistence.collaboration.domain.generated.rp_prefixes import (
    PrefixDeclaration as PrefixDeclaration,
)
from rdf_persistence.collaboration.domain.generated.rp_workflow import (
    Assignment as Assignment,
)
from rdf_persistence.collaboration.domain.generated.rp_workflow import (
    Transition as Transition,
)
from rdf_persistence.collaboration.domain.generated.rp_workflow import (
    UnderWorkflow as UnderWorkflow,
)
from rdf_persistence.collaboration.domain.generated.rp_workflow import (
    Workflow as Workflow,
)
from rdf_persistence.collaboration.domain.generated.rp_workflow import (
    WorkflowTransition as WorkflowTransition,
)
from rdf_persistence.core.domain.base import RpModel as RpModel
from rdf_persistence.core.domain.exceptions import (
    BadQuery as BadQuery,
)
from rdf_persistence.core.domain.exceptions import (
    CommitTooLarge as CommitTooLarge,
)
from rdf_persistence.core.domain.exceptions import (
    Conflict as Conflict,
)
from rdf_persistence.core.domain.exceptions import (
    DatabaseGone as DatabaseGone,
)
from rdf_persistence.core.domain.exceptions import (
    Forbidden as Forbidden,
)
from rdf_persistence.core.domain.exceptions import (
    IdentityNotWired as IdentityNotWired,
)
from rdf_persistence.core.domain.exceptions import (
    IdentityUnavailable as IdentityUnavailable,
)
from rdf_persistence.core.domain.exceptions import (
    InUse as InUse,
)
from rdf_persistence.core.domain.exceptions import (
    InvalidBody as InvalidBody,
)
from rdf_persistence.core.domain.exceptions import (
    InvalidGrant as InvalidGrant,
)
from rdf_persistence.core.domain.exceptions import (
    InvalidGraph as InvalidGraph,
)
from rdf_persistence.core.domain.exceptions import (
    InvalidIri as InvalidIri,
)
from rdf_persistence.core.domain.exceptions import (
    InvalidMigration as InvalidMigration,
)
from rdf_persistence.core.domain.exceptions import (
    InvalidPrefixDeclaration as InvalidPrefixDeclaration,
)
from rdf_persistence.core.domain.exceptions import (
    InvalidRoleDefinition as InvalidRoleDefinition,
)
from rdf_persistence.core.domain.exceptions import (
    InvalidToken as InvalidToken,
)
from rdf_persistence.core.domain.exceptions import (
    InvalidWorkflow as InvalidWorkflow,
)
from rdf_persistence.core.domain.exceptions import (
    KeyConflict as KeyConflict,
)
from rdf_persistence.core.domain.exceptions import (
    MessageLimitExceeded as MessageLimitExceeded,
)
from rdf_persistence.core.domain.exceptions import (
    MigrationFailed as MigrationFailed,
)
from rdf_persistence.core.domain.exceptions import (
    NotAcceptable as NotAcceptable,
)
from rdf_persistence.core.domain.exceptions import (
    NotFound as NotFound,
)
from rdf_persistence.core.domain.exceptions import (
    PayloadTooLarge as PayloadTooLarge,
)
from rdf_persistence.core.domain.exceptions import (
    PersistenceError as PersistenceError,
)
from rdf_persistence.core.domain.exceptions import (
    PreconditionRequired as PreconditionRequired,
)
from rdf_persistence.core.domain.exceptions import (
    PrefixTaken as PrefixTaken,
)
from rdf_persistence.core.domain.exceptions import (
    Refused as Refused,
)
from rdf_persistence.core.domain.exceptions import (
    RuleRefusal as RuleRefusal,
)
from rdf_persistence.core.domain.exceptions import (
    StoredDataInvalid as StoredDataInvalid,
)
from rdf_persistence.core.domain.exceptions import (
    StoreNotWired as StoreNotWired,
)
from rdf_persistence.core.domain.exceptions import (
    StoreUnavailable as StoreUnavailable,
)
from rdf_persistence.core.domain.exceptions import (
    TenantBehind as TenantBehind,
)
from rdf_persistence.core.domain.exceptions import (
    TenantGone as TenantGone,
)
from rdf_persistence.core.domain.exceptions import (
    UnknownRole as UnknownRole,
)
from rdf_persistence.core.domain.exceptions import (
    UnsupportedMediaType as UnsupportedMediaType,
)
from rdf_persistence.core.domain.generated.rp_annotations import (
    Described as Described,
)
from rdf_persistence.core.domain.generated.rp_annotations import (
    Tracked as Tracked,
)
from rdf_persistence.core.domain.generated.rp_core import (
    AggregateKey as AggregateKey,
)
from rdf_persistence.core.domain.generated.rp_core import (
    AggregateRoot as AggregateRoot,
)
from rdf_persistence.core.domain.generated.rp_core import (
    CommitMarker as CommitMarker,
)
from rdf_persistence.core.domain.generated.rp_core import (
    DatabaseKind as DatabaseKind,
)
from rdf_persistence.core.domain.generated.rp_core import (
    DependenceLink as DependenceLink,
)
from rdf_persistence.core.domain.generated.rp_core import (
    GraphKind as GraphKind,
)
from rdf_persistence.core.domain.generated.rp_core import (
    KeyDuplicate as KeyDuplicate,
)
from rdf_persistence.core.domain.generated.rp_core import (
    ModuleKind as ModuleKind,
)
from rdf_persistence.core.domain.generated.rp_core import (
    OnReferencedDelete as OnReferencedDelete,
)
from rdf_persistence.core.domain.generated.rp_core import (
    PendingLoad as PendingLoad,
)
from rdf_persistence.core.domain.generated.rp_core import (
    Principal as Principal,
)
from rdf_persistence.core.domain.generated.rp_core import (
    RegistryEntry as RegistryEntry,
)
from rdf_persistence.core.domain.generated.rp_core import (
    RegistryKind as RegistryKind,
)
from rdf_persistence.core.domain.generated.rp_core import (
    RpAnnotation as RpAnnotation,
)
from rdf_persistence.core.domain.generated.rp_core import (
    UniqueScope as UniqueScope,
)
from rdf_persistence.core.domain.generated.rp_core import (
    WritesKind as WritesKind,
)
from rdf_persistence.core.domain.lang_string import LangString as LangString
from rdf_persistence.files.domain.generated.rp_files import (
    BlobEntry as BlobEntry,
)
from rdf_persistence.files.domain.generated.rp_files import (
    DeleteFile as DeleteFile,
)
from rdf_persistence.files.domain.generated.rp_files import (
    RdfFormat as RdfFormat,
)
from rdf_persistence.files.domain.generated.rp_files import (
    StoredFile as StoredFile,
)
from rdf_persistence.provenance.domain.generated.rp_provenance import (
    Activity as Activity,
)
from rdf_persistence.provenance.domain.generated.rp_provenance import (
    Add as Add,
)
from rdf_persistence.provenance.domain.generated.rp_provenance import (
    Generation as Generation,
)
from rdf_persistence.provenance.domain.generated.rp_provenance import (
    Invalidation as Invalidation,
)
from rdf_persistence.provenance.domain.generated.rp_provenance import (
    Provenanced as Provenanced,
)
from rdf_persistence.provenance.domain.generated.rp_provenance import (
    Remove as Remove,
)
from rdf_persistence.provenance.domain.generated.rp_provenance import (
    Replace as Replace,
)

if TYPE_CHECKING:  # what the lazy names are, for type checkers and editors
    from rdf_persistence.access.adapters.generated.callers.rp_access_callers import (
        AccountSummary as AccountSummary,
    )
    from rdf_persistence.access.adapters.generated.callers.rp_access_callers import (
        CallerAccess as CallerAccess,
    )
    from rdf_persistence.access.adapters.generated.callers.rp_access_callers import (
        GrantSet as GrantSet,
    )
    from rdf_persistence.access.adapters.generated.callers.rp_access_callers import (
        VerifiedCaller as VerifiedCaller,
    )
    from rdf_persistence.access.adapters.generated.callers.rp_access_callers import (
        Visibility as Visibility,
    )
    from rdf_persistence.access.adapters.generated.settings.rp_access_settings import (
        DirectorySettings as DirectorySettings,
    )
    from rdf_persistence.access.adapters.generated.settings.rp_access_settings import (
        JwksSettings as JwksSettings,
    )
    from rdf_persistence.access.adapters.jwks import JwksTokenVerifier as JwksTokenVerifier
    from rdf_persistence.access.adapters.ports import PrincipalIris as PrincipalIris
    from rdf_persistence.access.adapters.zitadel import (
        ZitadelIdentity as ZitadelIdentity,
    )
    from rdf_persistence.access.adapters.zitadel import (
        zitadel_roles_claim as zitadel_roles_claim,
    )
    from rdf_persistence.access.services.access import AccessRules as AccessRules
    from rdf_persistence.access.services.caller_access import (
        load_caller_access as load_caller_access,
    )
    from rdf_persistence.access.services.identity import (
        Identity as Identity,
    )
    from rdf_persistence.access.services.identity import (
        NoIdentity as NoIdentity,
    )
    from rdf_persistence.access.services.policy import AccessPolicy as AccessPolicy
    from rdf_persistence.access.services.policy_file import (
        load_role_definitions as load_role_definitions,
    )
    from rdf_persistence.access.services.tokens import TokenVerifier as TokenVerifier
    from rdf_persistence.api.entrypoints.environment import settings_from_env as settings_from_env
    from rdf_persistence.api.entrypoints.file_commit import AfterCommit as AfterCommit
    from rdf_persistence.api.entrypoints.generated.rp_api_entrypoints import (
        Authorised as Authorised,
    )
    from rdf_persistence.api.entrypoints.generated.rp_api_entrypoints import (
        FileChange as FileChange,
    )
    from rdf_persistence.api.entrypoints.generated.rp_api_entrypoints import (
        FileCommit as FileCommit,
    )
    from rdf_persistence.api.entrypoints.generated.rp_api_entrypoints import (
        LabelUpdate as LabelUpdate,
    )
    from rdf_persistence.api.entrypoints.generated.rp_api_entrypoints import (
        MemberPage as MemberPage,
    )
    from rdf_persistence.api.entrypoints.generated.rp_api_entrypoints import (
        Problem as Problem,
    )
    from rdf_persistence.api.entrypoints.generated.rp_api_entrypoints import (
        ProblemKind as ProblemKind,
    )
    from rdf_persistence.api.entrypoints.generated.rp_api_entrypoints import (
        ReferrerPage as ReferrerPage,
    )
    from rdf_persistence.api.entrypoints.generated.rp_api_entrypoints import (
        TenantCreate as TenantCreate,
    )
    from rdf_persistence.api.entrypoints.generated.rp_api_entrypoints import (
        WriteBatch as WriteBatch,
    )
    from rdf_persistence.api.entrypoints.generated.rp_api_entrypoints import (
        WriteBatchResult as WriteBatchResult,
    )
    from rdf_persistence.api.entrypoints.generated.rp_api_entrypoints import (
        WriteOperation as WriteOperation,
    )
    from rdf_persistence.api.entrypoints.generated.rp_api_entrypoints import (
        WriteResult as WriteResult,
    )
    from rdf_persistence.api.entrypoints.generated.settings.rp_api_settings import (
        SseSettings as SseSettings,
    )
    from rdf_persistence.api.entrypoints.generated.settings.rp_api_settings import (
        ToolkitSettings as ToolkitSettings,
    )
    from rdf_persistence.api.entrypoints.kit import ServiceKit as ServiceKit
    from rdf_persistence.api.entrypoints.mcp_server import install_mcp as install_mcp
    from rdf_persistence.api.entrypoints.negotiation import (
        expected_version as expected_version,
    )
    from rdf_persistence.api.entrypoints.negotiation import (
        matched_version as matched_version,
    )
    from rdf_persistence.api.entrypoints.router import limited_body as limited_body
    from rdf_persistence.api.entrypoints.service import install_service as install_service
    from rdf_persistence.api.services.file_hooks import FileValidator as FileValidator
    from rdf_persistence.api.services.file_removal import remove_with_files as remove_with_files
    from rdf_persistence.collaboration.services.aggregate_validators import (
        aggregate_rules as aggregate_rules,
    )
    from rdf_persistence.collaboration.services.aggregate_validators import (
        delete_rules as delete_rules,
    )
    from rdf_persistence.collaboration.services.collaboration import Collaboration as Collaboration
    from rdf_persistence.collaboration.services.generated.rp_collaboration_services import (
        MemberList as MemberList,
    )
    from rdf_persistence.collaboration.services.generated.rp_collaboration_services import (
        PrefixEntry as PrefixEntry,
    )
    from rdf_persistence.collaboration.services.generated.rp_collaboration_services import (
        PrefixList as PrefixList,
    )
    from rdf_persistence.collaboration.services.generated.rp_collaboration_services import (
        Referrer as Referrer,
    )
    from rdf_persistence.collaboration.services.generated.rp_collaboration_services import (
        ReferrerList as ReferrerList,
    )
    from rdf_persistence.collaboration.services.rule_types import (
        AggregateReader as AggregateReader,
    )
    from rdf_persistence.collaboration.services.rule_types import (
        AggregateValidator as AggregateValidator,
    )
    from rdf_persistence.collaboration.services.rule_types import (
        DeleteValidator as DeleteValidator,
    )
    from rdf_persistence.collaboration.services.rule_types import (
        WriteTransformer as WriteTransformer,
    )
    from rdf_persistence.collaboration.services.schema_sessions import (
        open_schema_session as open_schema_session,
    )
    from rdf_persistence.collaboration.services.schema_sessions import (
        schema_invariants as schema_invariants,
    )
    from rdf_persistence.collaboration.services.workflow_states import (
        state_iri as state_iri,
    )
    from rdf_persistence.collaboration.services.workflow_states import (
        state_name as state_name,
    )
    from rdf_persistence.collaboration.services.workflows import Workflows as Workflows
    from rdf_persistence.core.adapters.generated.rp_core_adapters import (
        HttpSettings as HttpSettings,
    )
    from rdf_persistence.events.adapters.generated.rp_events_adapters import (
        EventEnvelope as EventEnvelope,
    )
    from rdf_persistence.events.adapters.generated.settings.rp_events_settings import (
        EventSettings as EventSettings,
    )
    from rdf_persistence.events.adapters.ports import Receive as Receive
    from rdf_persistence.events.services.events import (
        EventBus as EventBus,
    )
    from rdf_persistence.events.services.events import (
        context_link as context_link,
    )
    from rdf_persistence.files.adapters.s3 import S3FileStore as S3FileStore
    from rdf_persistence.files.services.files import FileStore as FileStore
    from rdf_persistence.iris.services.generated.rp_iris_services import (
        IdKind as IdKind,
    )
    from rdf_persistence.iris.services.generated.rp_iris_services import (
        IdSpec as IdSpec,
    )
    from rdf_persistence.iris.services.generated.rp_iris_services import (
        IriPolicy as IriPolicy,
    )
    from rdf_persistence.iris.services.generated.rp_iris_services import (
        ServiceSettings as ServiceSettings,
    )
    from rdf_persistence.iris.services.iri_policy import IdSource as IdSource
    from rdf_persistence.iris.services.iris import DEFAULT_IRIS as DEFAULT_IRIS
    from rdf_persistence.iris.services.iris import Iris as Iris
    from rdf_persistence.messaging.services.bus_work import Work as Work
    from rdf_persistence.messaging.services.messagebus import (
        MessageBus as MessageBus,
    )
    from rdf_persistence.messaging.services.messagebus import (
        bootstrap as bootstrap,
    )
    from rdf_persistence.messaging.services.messagebus import (
        command as command,
    )
    from rdf_persistence.persistence.adapters.fuseki import FusekiStore as FusekiStore
    from rdf_persistence.persistence.services.generated.rp_persistence_services import (
        Contains as Contains,
    )
    from rdf_persistence.persistence.services.generated.rp_persistence_services import (
        Page as Page,
    )
    from rdf_persistence.persistence.services.generated.settings.rp_persistence_settings import (
        LimitSettings as LimitSettings,
    )
    from rdf_persistence.persistence.services.listing import Listings as Listings
    from rdf_persistence.persistence.services.mapper import (
        Mapper as Mapper,
    )
    from rdf_persistence.persistence.services.mapper import (
        generated_models as generated_models,
    )
    from rdf_persistence.persistence.services.mapper import (
        new_part as new_part,
    )
    from rdf_persistence.persistence.services.session import (
        Session as Session,
    )
    from rdf_persistence.persistence.services.session import (
        open_session as open_session,
    )
    from rdf_persistence.persistence.services.session_scope import (
        SessionInvariants as SessionInvariants,
    )
    from rdf_persistence.persistence.services.store import Store as Store
    from rdf_persistence.persistence.services.unit_of_work import UnitOfWork as UnitOfWork
    from rdf_persistence.schema.services.schema import load_schema as load_schema
    from rdf_persistence.schema.services.served_structure import (
        aggregate_keys as aggregate_keys,
    )
    from rdf_persistence.schema.services.served_structure import (
        iri_types as iri_types,
    )
    from rdf_persistence.schema.services.service_views import service_view as service_view
    from rdf_persistence.tenancy.services.generated.rp_tenancy_services import (
        TenantDump as TenantDump,
    )
    from rdf_persistence.tenancy.services.generated.rp_tenancy_services import (
        TenantSummary as TenantSummary,
    )
    from rdf_persistence.tenancy.services.sweep import sweep as sweep
    from rdf_persistence.tenancy.services.tenancy import (
        GrantValidator as GrantValidator,
    )
    from rdf_persistence.tenancy.services.tenancy import (
        RootValidator as RootValidator,
    )
    from rdf_persistence.tenancy.services.tenancy import (
        Tenancy as Tenancy,
    )
    from rdf_persistence.tenancy.services.tenant_sessions import (
        TenantSessionOptions as TenantSessionOptions,
    )
    from rdf_persistence.tenancy.services.tenant_sweep import sweep_tenant as sweep_tenant

_STDLIB = {"TYPE_CHECKING", "Any", "ModuleType", "import_module", "version"}
# The eager names: what the imports above bound, less the standard library and the subpackages
# the imports bind on the package (access, core, ...).
_EAGER = [
    name
    for name, value in globals().items()
    if not name.startswith("_") and name not in _STDLIB and not isinstance(value, ModuleType)
]

__version__ = version("rdf-persistence")

_API_SERVICES = "rdf_persistence.api.services"
_EVENTS = "rdf_persistence.events.services"
_EVENTS_MODELS = "rdf_persistence.events.adapters.generated.rp_events_adapters"
_EVENTS_SETTINGS_MODELS = "rdf_persistence.events.adapters.generated.settings.rp_events_settings"
_COLLABORATION = "rdf_persistence.collaboration.services"
_COLLABORATION_MODELS = f"{_COLLABORATION}.generated.rp_collaboration_services"
_MESSAGING = "rdf_persistence.messaging.services"
_API_ENTRYPOINTS = "rdf_persistence.api.entrypoints"
_ACCESS = "rdf_persistence.access.services"
_ACCESS_ADAPTERS = "rdf_persistence.access.adapters"
_ACCESS_MODELS = f"{_ACCESS_ADAPTERS}.generated.callers.rp_access_callers"
_ACCESS_SETTINGS_MODELS = f"{_ACCESS_ADAPTERS}.generated.settings.rp_access_settings"
_TENANCY = "rdf_persistence.tenancy.services"
_TENANCY_MODELS = f"{_TENANCY}.generated.rp_tenancy_services"
_IRIS_MODELS = "rdf_persistence.iris.services.generated.rp_iris_services"
_IRIS = "rdf_persistence.iris.services.iris"
_IRI_POLICY = "rdf_persistence.iris.services.iri_policy"
_FILES = "rdf_persistence.files.services.files"
_S3 = "rdf_persistence.files.adapters.s3"
_SCHEMA = "rdf_persistence.schema.services.schema"
_SERVED_STRUCTURE = "rdf_persistence.schema.services.served_structure"
_SERVICE_VIEWS = "rdf_persistence.schema.services.service_views"
_API_MODELS = f"{_API_ENTRYPOINTS}.generated.rp_api_entrypoints"
_API_SETTINGS_MODELS = f"{_API_ENTRYPOINTS}.generated.settings.rp_api_settings"
_PERSISTENCE = "rdf_persistence.persistence.services"
_PERSISTENCE_MODELS = f"{_PERSISTENCE}.generated.rp_persistence_services"
_LIMIT_MODELS = f"{_PERSISTENCE}.generated.settings.rp_persistence_settings"
_LAZY_MODULES = {
    "HttpSettings": "rdf_persistence.core.adapters.generated.rp_core_adapters",
    "LimitSettings": _LIMIT_MODELS,
    **dict.fromkeys(("DirectorySettings", "JwksSettings"), _ACCESS_SETTINGS_MODELS),
    "EventSettings": _EVENTS_SETTINGS_MODELS,
    **dict.fromkeys(("SseSettings", "ToolkitSettings"), _API_SETTINGS_MODELS),
    "settings_from_env": f"{_API_ENTRYPOINTS}.environment",
    **dict.fromkeys(
        ("AccountSummary", "CallerAccess", "GrantSet", "VerifiedCaller", "Visibility"),
        _ACCESS_MODELS,
    ),
    **dict.fromkeys(("TenantDump", "TenantSummary"), _TENANCY_MODELS),
    **dict.fromkeys(
        (
            "Authorised",
            "FileChange",
            "FileCommit",
            "LabelUpdate",
            "MemberPage",
            "Problem",
            "ProblemKind",
            "ReferrerPage",
            "TenantCreate",
            "WriteBatch",
            "WriteBatchResult",
            "WriteOperation",
            "WriteResult",
        ),
        _API_MODELS,
    ),
    "EventEnvelope": _EVENTS_MODELS,
    **dict.fromkeys(
        ("MemberList", "PrefixEntry", "PrefixList", "Referrer", "ReferrerList"),
        _COLLABORATION_MODELS,
    ),
    **dict.fromkeys(("IdKind", "IdSpec", "IriPolicy", "ServiceSettings"), _IRIS_MODELS),
    **dict.fromkeys(("Contains", "Page"), _PERSISTENCE_MODELS),
    "FusekiStore": "rdf_persistence.persistence.adapters.fuseki",
    "JwksTokenVerifier": f"{_ACCESS_ADAPTERS}.jwks",
    "PrincipalIris": f"{_ACCESS_ADAPTERS}.ports",
    "S3FileStore": _S3,
    "ZitadelIdentity": f"{_ACCESS_ADAPTERS}.zitadel",
    "zitadel_roles_claim": f"{_ACCESS_ADAPTERS}.zitadel",
    "install_mcp": f"{_API_ENTRYPOINTS}.mcp_server",
    "install_service": f"{_API_ENTRYPOINTS}.service",
    "ServiceKit": f"{_API_ENTRYPOINTS}.kit",
    "limited_body": f"{_API_ENTRYPOINTS}.router",
    **dict.fromkeys(("expected_version", "matched_version"), f"{_API_ENTRYPOINTS}.negotiation"),
    **dict.fromkeys(("Identity", "NoIdentity"), f"{_ACCESS}.identity"),
    **dict.fromkeys(("DEFAULT_IRIS", "Iris"), _IRIS),
    "IdSource": _IRI_POLICY,
    "EventBus": f"{_EVENTS}.events",
    "Receive": "rdf_persistence.events.adapters.ports",
    "context_link": f"{_EVENTS}.events",
    "AccessRules": f"{_ACCESS}.access",
    "AccessPolicy": f"{_ACCESS}.policy",
    "load_caller_access": f"{_ACCESS}.caller_access",
    "load_role_definitions": f"{_ACCESS}.policy_file",
    "TokenVerifier": f"{_ACCESS}.tokens",
    "FileStore": _FILES,
    "Mapper": f"{_PERSISTENCE}.mapper",
    "UnitOfWork": f"{_PERSISTENCE}.unit_of_work",
    "generated_models": f"{_PERSISTENCE}.mapper",
    "new_part": f"{_PERSISTENCE}.mapper",
    "Listings": f"{_PERSISTENCE}.listing",
    "load_schema": _SCHEMA,
    "service_view": _SERVICE_VIEWS,
    **dict.fromkeys(("aggregate_keys", "iri_types"), _SERVED_STRUCTURE),
    "Session": f"{_PERSISTENCE}.session",
    "open_session": f"{_PERSISTENCE}.session",
    "Store": f"{_PERSISTENCE}.store",
    "sweep": f"{_TENANCY}.sweep",
    "sweep_tenant": f"{_TENANCY}.tenant_sweep",
    "AfterCommit": f"{_API_ENTRYPOINTS}.file_commit",
    "FileValidator": f"{_API_SERVICES}.file_hooks",
    "remove_with_files": f"{_API_SERVICES}.file_removal",
    "Tenancy": f"{_TENANCY}.tenancy",
    "GrantValidator": f"{_TENANCY}.tenancy",
    "RootValidator": f"{_TENANCY}.tenancy",
    "Collaboration": f"{_COLLABORATION}.collaboration",
    "AggregateReader": f"{_COLLABORATION}.rule_types",
    "AggregateValidator": f"{_COLLABORATION}.rule_types",
    "DeleteValidator": f"{_COLLABORATION}.rule_types",
    "WriteTransformer": f"{_COLLABORATION}.rule_types",
    **dict.fromkeys(
        ("open_schema_session", "schema_invariants"), f"{_COLLABORATION}.schema_sessions"
    ),
    "SessionInvariants": f"{_PERSISTENCE}.session_scope",
    "TenantSessionOptions": f"{_TENANCY}.tenant_sessions",
    "Workflows": f"{_COLLABORATION}.workflows",
    "state_iri": f"{_COLLABORATION}.workflow_states",
    "state_name": f"{_COLLABORATION}.workflow_states",
    "aggregate_rules": f"{_COLLABORATION}.aggregate_validators",
    "delete_rules": f"{_COLLABORATION}.aggregate_validators",
    "MessageBus": f"{_MESSAGING}.messagebus",
    "Work": f"{_MESSAGING}.bus_work",
    "command": f"{_MESSAGING}.messagebus",
    "bootstrap": f"{_MESSAGING}.messagebus",
}


def __getattr__(name: str) -> Any:
    """Load an adapter or service name on first use, then keep it."""
    if name not in _LAZY_MODULES:
        raise AttributeError(f"module {__name__!r} has no attribute {name!r}")
    value = getattr(import_module(_LAZY_MODULES[name]), name)
    globals()[name] = value
    return value


__all__ = sorted((*_EAGER, *_LAZY_MODULES))
