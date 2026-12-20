"""RDF Persistence.

The domain and the generated classes are imported at once. The adapters and the services are loaded
on first use (``__getattr__``), so importing ``rdf_persistence.core.domain``, as every consumer's
generated module does, loads no HTTP client or service (PD-8c).
"""

from importlib import import_module
from importlib.metadata import version
from typing import TYPE_CHECKING, Any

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
    SlotRule,
)
from rdf_persistence.access.domain.generated.rp_tenancy import (
    TenantAccess,
    TenantLabelled,
    TenantState,
    TenantSweepReport,
)
from rdf_persistence.collaboration.domain.generated.rp_collections import (
    MembershipRule,
    ReferenceCollection,
    SlotEquality,
)
from rdf_persistence.collaboration.domain.generated.rp_discussion import (
    Anchor,
    Comment,
    Motivation,
    PostComment,
    PostReply,
    Selector,
    TextPositionSelector,
    TextQuoteSelector,
)
from rdf_persistence.collaboration.domain.generated.rp_prefixes import PrefixDeclaration
from rdf_persistence.collaboration.domain.generated.rp_workflow import (
    Assignment,
    Transition,
    UnderWorkflow,
    Workflow,
    WorkflowTransition,
)
from rdf_persistence.core.domain.base import RpModel
from rdf_persistence.core.domain.exceptions import (
    BadQuery,
    CommitTooLarge,
    Conflict,
    DatabaseGone,
    Forbidden,
    IdentityNotWired,
    IdentityUnavailable,
    InUse,
    InvalidBody,
    InvalidGrant,
    InvalidGraph,
    InvalidIri,
    InvalidMigration,
    InvalidPrefixDeclaration,
    InvalidRoleDefinition,
    InvalidToken,
    InvalidWorkflow,
    KeyConflict,
    MessageLimitExceeded,
    MigrationFailed,
    NotAcceptable,
    NotFound,
    PayloadTooLarge,
    PersistenceError,
    PreconditionRequired,
    PrefixTaken,
    Refused,
    RuleRefusal,
    StoredDataInvalid,
    StoreNotWired,
    StoreUnavailable,
    TenantBehind,
    TenantGone,
    UnknownRole,
    UnsupportedMediaType,
)
from rdf_persistence.core.domain.generated.rp_annotations import (
    Described,
    Tracked,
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
    WritesKind,
)
from rdf_persistence.core.domain.lang_string import LangString
from rdf_persistence.files.domain.generated.rp_files import (
    BlobEntry,
    DeleteFile,
    RdfFormat,
    StoredFile,
)
from rdf_persistence.provenance.domain.generated.rp_provenance import (
    Activity,
    Add,
    Generation,
    Invalidation,
    Provenanced,
    Remove,
    Replace,
)

if TYPE_CHECKING:  # what the lazy names are, for type checkers and editors
    from rdf_persistence.access.adapters.generated.callers.rp_access_callers import (
        AccountSummary,
        CallerAccess,
        GrantSet,
        VerifiedCaller,
        Visibility,
    )
    from rdf_persistence.access.adapters.generated.settings.rp_access_settings import (
        DirectorySettings,
        JwksSettings,
    )
    from rdf_persistence.access.adapters.jwks import JwksTokenVerifier
    from rdf_persistence.access.adapters.ports import PrincipalIris
    from rdf_persistence.access.adapters.zitadel import ZitadelIdentity, zitadel_roles_claim
    from rdf_persistence.access.services.access import AccessRules
    from rdf_persistence.access.services.caller_access import load_caller_access
    from rdf_persistence.access.services.identity import Identity, NoIdentity
    from rdf_persistence.access.services.policy import AccessPolicy
    from rdf_persistence.access.services.policy_file import load_role_definitions
    from rdf_persistence.access.services.tokens import TokenVerifier
    from rdf_persistence.api.entrypoints.environment import settings_from_env
    from rdf_persistence.api.entrypoints.file_commit import AfterCommit
    from rdf_persistence.api.entrypoints.generated.rp_api_entrypoints import (
        Authorised,
        FileChange,
        FileCommit,
        LabelUpdate,
        MemberPage,
        Problem,
        ProblemKind,
        ReferrerPage,
        TenantCreate,
        WriteBatch,
        WriteBatchResult,
        WriteOperation,
        WriteResult,
    )
    from rdf_persistence.api.entrypoints.generated.settings.rp_api_settings import (
        SseSettings,
        ToolkitSettings,
    )
    from rdf_persistence.api.entrypoints.kit import ServiceKit
    from rdf_persistence.api.entrypoints.mcp_server import install_mcp
    from rdf_persistence.api.entrypoints.negotiation import expected_version, matched_version
    from rdf_persistence.api.entrypoints.router import limited_body
    from rdf_persistence.api.entrypoints.service import install_service
    from rdf_persistence.api.services.file_hooks import FileValidator
    from rdf_persistence.api.services.file_removal import remove_with_files
    from rdf_persistence.collaboration.services.aggregate_validators import (
        aggregate_rules,
        delete_rules,
    )
    from rdf_persistence.collaboration.services.collaboration import Collaboration
    from rdf_persistence.collaboration.services.generated.rp_collaboration_services import (
        MemberList,
        PrefixEntry,
        PrefixList,
        Referrer,
        ReferrerList,
    )
    from rdf_persistence.collaboration.services.rule_types import (
        AggregateReader,
        AggregateValidator,
        DeleteValidator,
        WriteTransformer,
    )
    from rdf_persistence.collaboration.services.schema_sessions import (
        open_schema_session,
        schema_invariants,
    )
    from rdf_persistence.collaboration.services.workflow_states import state_iri, state_name
    from rdf_persistence.collaboration.services.workflows import Workflows
    from rdf_persistence.core.adapters.generated.rp_core_adapters import HttpSettings
    from rdf_persistence.events.adapters.generated.rp_events_adapters import EventEnvelope
    from rdf_persistence.events.adapters.generated.settings.rp_events_settings import (
        EventSettings,
    )
    from rdf_persistence.events.adapters.ports import Receive
    from rdf_persistence.events.services.events import EventBus, context_link
    from rdf_persistence.files.adapters.s3 import S3FileStore
    from rdf_persistence.files.services.files import FileStore
    from rdf_persistence.iris.services.generated.rp_iris_services import (
        IdKind,
        IdSpec,
        IriPolicy,
        ServiceSettings,
    )
    from rdf_persistence.iris.services.iri_policy import IdSource
    from rdf_persistence.iris.services.iris import DEFAULT_IRIS, Iris
    from rdf_persistence.messaging.services.bus_work import Work
    from rdf_persistence.messaging.services.messagebus import MessageBus, bootstrap, command
    from rdf_persistence.persistence.adapters.fuseki import FusekiStore
    from rdf_persistence.persistence.services.generated.rp_persistence_services import (
        Contains,
        Page,
    )
    from rdf_persistence.persistence.services.generated.settings.rp_persistence_settings import (
        LimitSettings,
    )
    from rdf_persistence.persistence.services.listing import Listings
    from rdf_persistence.persistence.services.mapper import Mapper, generated_models, new_part
    from rdf_persistence.persistence.services.session import Session, open_session
    from rdf_persistence.persistence.services.session_scope import SessionInvariants
    from rdf_persistence.persistence.services.store import Store
    from rdf_persistence.persistence.services.unit_of_work import UnitOfWork
    from rdf_persistence.schema.services.schema import load_schema
    from rdf_persistence.schema.services.served_structure import aggregate_keys, iri_types
    from rdf_persistence.schema.services.service_views import service_view
    from rdf_persistence.tenancy.services.generated.rp_tenancy_services import (
        TenantDump,
        TenantSummary,
    )
    from rdf_persistence.tenancy.services.sweep import sweep
    from rdf_persistence.tenancy.services.tenancy import GrantValidator, RootValidator, Tenancy
    from rdf_persistence.tenancy.services.tenant_sessions import TenantSessionOptions
    from rdf_persistence.tenancy.services.tenant_sweep import sweep_tenant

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


__all__ = [
    "AccessPolicy",
    "AccessRules",
    "AccountSummary",
    "Action",
    "AgentCeiling",
    "Activity",
    "Add",
    "AggregateKey",
    "AggregateReader",
    "AggregateRoot",
    "AfterCommit",
    "AggregateValidator",
    "Anchor",
    "Assignment",
    "Authorised",
    "BadQuery",
    "BlobEntry",
    "CallerAccess",
    "Collaboration",
    "Comment",
    "CommitMarker",
    "CommitTooLarge",
    "Conflict",
    "KeyConflict",
    "PrefixTaken",
    "InUse",
    "DatabaseGone",
    "DEFAULT_IRIS",
    "DatabaseKind",
    "DeleteFile",
    "DeleteValidator",
    "DependenceLink",
    "Described",
    "DirectorySettings",
    "EventSettings",
    "EventEnvelope",
    "EventBus",
    "FileChange",
    "FileCommit",
    "FileStore",
    "FileValidator",
    "Forbidden",
    "FusekiStore",
    "Generation",
    "Grant",
    "GrantSet",
    "GrantValidator",
    "GraphKind",
    "HttpSettings",
    "IdKind",
    "IdSource",
    "IdSpec",
    "Identity",
    "IdentityNotWired",
    "IdentityUnavailable",
    "InvalidBody",
    "InvalidPrefixDeclaration",
    "InvalidGraph",
    "InvalidIri",
    "InvalidGrant",
    "InvalidMigration",
    "InvalidRoleDefinition",
    "InvalidToken",
    "InvalidWorkflow",
    "Invalidation",
    "IriPolicy",
    "Iris",
    "JwksSettings",
    "JwksTokenVerifier",
    "KeyDuplicate",
    "LabelUpdate",
    "LangString",
    "LimitSettings",
    "Listings",
    "Mapper",
    "MemberList",
    "MemberPage",
    "MembershipRule",
    "MessageBus",
    "MessageLimitExceeded",
    "MigrationFailed",
    "ModuleKind",
    "Motivation",
    "NoIdentity",
    "NotAcceptable",
    "NotFound",
    "OnReferencedDelete",
    "Page",
    "Contains",
    "Receive",
    "PayloadTooLarge",
    "PendingLoad",
    "PersistenceError",
    "PostComment",
    "PostReply",
    "PreconditionRequired",
    "PrefixDeclaration",
    "PrefixEntry",
    "PrefixList",
    "Policy",
    "PolicyDocument",
    "Principal",
    "PrincipalIris",
    "Problem",
    "ProblemKind",
    "Prohibition",
    "Provenanced",
    "RdfFormat",
    "ReferenceCollection",
    "Referrer",
    "ReferrerList",
    "ReferrerPage",
    "Refused",
    "RuleRefusal",
    "RegistryEntry",
    "RegistryKind",
    "RelationCondition",
    "Remove",
    "Replace",
    "RoleDefinition",
    "RoleLevel",
    "RootValidator",
    "RpAnnotation",
    "RpModel",
    "Rule",
    "S3FileStore",
    "ServiceKit",
    "ServiceSettings",
    "Session",
    "SlotEquality",
    "SlotRule",
    "SseSettings",
    "Store",
    "StoreUnavailable",
    "StoredDataInvalid",
    "StoredFile",
    "Selector",
    "Tenancy",
    "TenantAccess",
    "StoreNotWired",
    "TenantBehind",
    "TenantCreate",
    "TenantDump",
    "TenantGone",
    "TenantLabelled",
    "TenantSessionOptions",
    "TenantState",
    "TenantSweepReport",
    "TenantSummary",
    "TextPositionSelector",
    "TextQuoteSelector",
    "TokenVerifier",
    "ToolkitSettings",
    "Tracked",
    "Transition",
    "UnderWorkflow",
    "UniqueScope",
    "UnitOfWork",
    "UnknownRole",
    "UnsupportedMediaType",
    "VerifiedCaller",
    "Visibility",
    "Workflow",
    "WorkflowTransition",
    "Work",
    "Workflows",
    "WriteBatch",
    "WriteBatchResult",
    "WriteOperation",
    "WriteResult",
    "WriteTransformer",
    "WritesKind",
    "ZitadelIdentity",
    "command",
    "context_link",
    "bootstrap",
    "expected_version",
    "generated_models",
    "install_mcp",
    "install_service",
    "limited_body",
    "load_caller_access",
    "load_role_definitions",
    "load_schema",
    "matched_version",
    "new_part",
    "open_session",
    "open_schema_session",
    "schema_invariants",
    "SessionInvariants",
    "sweep",
    "sweep_tenant",
    "remove_with_files",
    "service_view",
    "settings_from_env",
    "state_iri",
    "state_name",
    "aggregate_rules",
    "delete_rules",
    "aggregate_keys",
    "iri_types",
    "zitadel_roles_claim",
]
