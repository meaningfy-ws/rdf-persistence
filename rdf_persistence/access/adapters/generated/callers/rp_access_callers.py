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
    model_serializer,
    model_validator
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


metamodel_version = "1.12.0"
version = "None"


from rdf_persistence.core.domain.base import RpModel as ConfiguredBaseModel

linkml_meta = None


class VerifiedCaller(ConfiguredBaseModel):
    "What a token verifier returns for a valid token, the principal and its global roles."
    principal: str = _Field(default=..., title="Principal", description="The user account the token identifies.")
    agent: _Optional[str] = _Field(default=None, title="Agent", description="The principal IRI of a service agent: the one a ceiling applies to, or the one acting for a caller\u0027s principal (from the token\u0027s `act` claim, absent when the principal acts for itself).")
    global_roles: _Optional[list[str]] = _Field(default=None, title="Global roles", description="The system-level roles the token grants the principal.")


class GrantSet(ConfiguredBaseModel):
    "The body that replaces the grants and prohibitions of a tenant; two grants with the same assignee, target and role or action are refused."
    grants: _Optional[list[Grant]] = _Field(default=None, title="Grants", description="The permissions given in the tenant, by role or as direct actions; they live in the access record\u0027s graph.")
    prohibitions: _Optional[list[Prohibition]] = _Field(default=None, title="Prohibitions", description="The actions forbidden in the tenant; they live in the access record\u0027s graph.")

    @model_validator(mode="after")
    def unique_keys_grants_grant_key(self) -> "GrantSet":
        seen: set[str] = set()
        repeated: list[tuple] = []
        value: _Any = self.grants  # Any: a subclass may narrow the slot to one value (#417)
        for item in value if isinstance(value, list) else ([] if value is None else [value]):
            key = (item.assignee, item.target, item.role, item.action,)
            if repr(key) in seen:
                repeated.append(key)
            seen.add(repr(key))
        if repeated:
            raise ValueError(
                "GrantSet.grants: unique_keys grant_key (assignee, target, role, action) repeated by "
                + str(repeated)
            )
        return self


class CallerAccess(ConfiguredBaseModel):
    "What the access check needs to know about one caller in one tenant: the tenant\u0027s state, and the grants and prohibitions of the access record that name the caller."
    tenant: str = _Field(default=..., title="Tenant", description="The IRI of the tenant.")
    state: TenantState = _Field(default=..., title="State", description="Where the tenant is in its life.")
    grants: _Optional[list[Grant]] = _Field(default=None, title="Grants", description="The permissions given in the tenant, by role or as direct actions; they live in the access record\u0027s graph.")
    prohibitions: _Optional[list[Prohibition]] = _Field(default=None, title="Prohibitions", description="The actions forbidden in the tenant; they live in the access record\u0027s graph.")

    @model_validator(mode="after")
    def unique_keys_grants_grant_key(self) -> "CallerAccess":
        seen: set[str] = set()
        repeated: list[tuple] = []
        value: _Any = self.grants  # Any: a subclass may narrow the slot to one value (#417)
        for item in value if isinstance(value, list) else ([] if value is None else [value]):
            key = (item.assignee, item.target, item.role, item.action,)
            if repr(key) in seen:
                repeated.append(key)
            seen.add(repr(key))
        if repeated:
            raise ValueError(
                "CallerAccess.grants: unique_keys grant_key (assignee, target, role, action) repeated by "
                + str(repeated)
            )
        return self


class Visibility(ConfiguredBaseModel):
    "What a listing may show one caller in one tenant, decided before it pages: whether the caller may read the tenant, and the graphs of the aggregates a Prohibition of read hides."
    tenant_readable: bool = _Field(default=..., title="Tenant readable", description="Whether the caller may read the tenant, and so list its aggregates.")
    hidden: _Optional[list[str]] = _Field(default=None, title="Hidden", description="The graph IRIs of the aggregates a Prohibition of read keeps from the caller.")


class AccountSummary(ConfiguredBaseModel):
    "What the identity port reports about one account of the identity provider: its id, its login name, its email (a service account has none), whether it may sign in, and its global roles."
    account_id: str = _Field(default=..., title="Account id", description="The identity provider\u0027s id of the account.")
    user_name: str = _Field(default=..., title="User name", description="The name the account signs in with.")
    email: _Optional[str] = _Field(default=None, title="Email", description="The email address of a person\u0027s account.")
    active: bool = _Field(default=..., title="Active", description="Whether the account may sign in; a disabled account is refused new tokens.")
    global_roles: _Optional[list[str]] = _Field(default=None, title="Global roles", description="The system-level roles the token grants the principal.")

    @field_validator("account_id")
    def pattern_account_id(cls, v):
        pattern=re.compile("^.+$")
        if isinstance(v, list):
            for element in v:
                if isinstance(element, str) and not pattern.fullmatch(element):
                    err_msg = "Invalid account_id format: " + str(element)
                    raise ValueError(err_msg)
        elif isinstance(v, str) and not pattern.fullmatch(v):
            err_msg = "Invalid account_id format: " + str(v)
            raise ValueError(err_msg)
        return v


# Model rebuild
# see https://pydantic-docs.helpmanual.io/usage/models/#rebuilding-a-model
VerifiedCaller.model_rebuild()
GrantSet.model_rebuild()
CallerAccess.model_rebuild()
Visibility.model_rebuild()
AccountSummary.model_rebuild()
