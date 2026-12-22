"""The api theme: the HTTP service kit over every other theme (routes, problems, negotiation, the served OpenAPI).

This is the service face: a name loads from its defining module on first use.
"""

from importlib import import_module
from typing import TYPE_CHECKING, Any

_ENTRYPOINTS = "rdf_persistence.api.entrypoints"
_MODELS = f"{_ENTRYPOINTS}.generated.rp_api_entrypoints"
_SETTINGS_MODELS = f"{_ENTRYPOINTS}.generated.settings.rp_api_settings"
_LAZY_MODULES = {
    **dict.fromkeys(
        (
            "Authorised",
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
        _MODELS,
    ),
    **dict.fromkeys(("SseSettings", "ToolkitSettings"), _SETTINGS_MODELS),
    "ServiceKit": f"{_ENTRYPOINTS}.kit",
    "install_mcp": f"{_ENTRYPOINTS}.mcp_server",
    "install_service": f"{_ENTRYPOINTS}.service",
    "limited_body": f"{_ENTRYPOINTS}.router",
    **dict.fromkeys(("expected_version", "matched_version"), f"{_ENTRYPOINTS}.negotiation"),
    "remove_with_files": "rdf_persistence.api.services.file_removal",
    "settings_from_env": f"{_ENTRYPOINTS}.environment",
}

if TYPE_CHECKING:
    from rdf_persistence.api.entrypoints.environment import settings_from_env as settings_from_env
    from rdf_persistence.api.entrypoints.generated.rp_api_entrypoints import (
        Authorised as Authorised,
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
    from rdf_persistence.api.services.file_removal import remove_with_files as remove_with_files


def __getattr__(name: str) -> Any:
    """Load a service name on first use, then keep it."""
    if name not in _LAZY_MODULES:
        raise AttributeError(f"module {__name__!r} has no attribute {name!r}")
    value = getattr(import_module(_LAZY_MODULES[name]), name)
    globals()[name] = value
    return value


__all__ = sorted(_LAZY_MODULES)
