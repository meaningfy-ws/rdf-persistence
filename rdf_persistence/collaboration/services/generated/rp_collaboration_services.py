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
from rdf_persistence.collaboration.domain.generated.rp_prefixes import PrefixDeclaration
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
from rdf_persistence.provenance.domain.generated.rp_provenance import (
    Activity,
    Add,
    Generation,
    Invalidation,
    Provenanced,
    Remove,
    Replace
)


metamodel_version = "1.12.0"
version = "None"


from rdf_persistence.core.domain.base import RpModel as ConfiguredBaseModel

linkml_meta = None


class Referrer(ConfiguredBaseModel):
    "One aggregate that points at another: its IRI, its schema class and the slot that holds the reference."
    referrer: str = _Field(default=..., title="Referrer", description="The IRI of the aggregate that holds the reference.")
    referrer_class: str = _Field(default=..., title="Referrer class", description="The name of the schema class of the aggregate that holds the reference; its IRI when the schema does not know the class.")
    referrer_slot: str = _Field(default=..., title="Referrer slot", description="The name of the slot that holds the reference; its IRI when the schema does not know the slot.")
    referrer_rp_path: _Optional[str] = _Field(default=None, title="Referrer path", description="The path the service serves the referrer\u0027s class at, with ``referrer_id`` the address of the referrer; set together with ``referrer_id``, and absent when the class is not served or the IRI is not an aggregate IRI the policy mints.")
    referrer_id: _Optional[str] = _Field(default=None, title="Referrer id", description="The id of the referrer in its path, set together with ``referrer_rp_path`` and absent when that is.")
    referrer_label: _Optional[str] = _Field(default=None, title="Referrer label", description="The label the referrer\u0027s root states, when asked.")


class ReferrerList(ConfiguredBaseModel):
    "The aggregates that point at one resource and that the caller may read, and the number of referrers left out because the caller may not read them."
    referrers: _Optional[list[Referrer]] = _Field(default=None, title="Referrers", description="The aggregates that point at the resource, ordered by IRI and slot.")
    hidden_count: int = _Field(default=..., title="Hidden count", description="The number of referrers or members the caller may not read, so are not listed.", ge=0)


class MemberList(ConfiguredBaseModel):
    "The members of a collection that the caller may read, and the number of members left out because the caller may not read them."
    member_iris: _Optional[list[str]] = _Field(default=None, title="Member IRIs", description="The IRIs of the members of a collection.")
    hidden_count: int = _Field(default=..., title="Hidden count", description="The number of referrers or members the caller may not read, so are not listed.", ge=0)
    by_rule_iris: _Optional[list[str]] = _Field(default=None, title="By-rule IRIs", description="Of the listed IRIs, those held by a rule only, not named.")


class History(ConfiguredBaseModel):
    "One page of an aggregate\u0027s history: the activities that generated or invalidated a version of it, oldest first, each in the most specific activity class the schema knows and holding only that aggregate\u0027s generations and invalidations; the offset of the next page when the page was filled to its limit (model-extension D-6)."
    history_activities: list[Activity | Add | Remove | Replace] = _Field(default=..., title="History activities", description="The activities of one page of the history, oldest first, ties by IRI.")
    history_next_offset: _Optional[int] = _Field(default=None, title="History next offset", description="The offset of the next page of the history; absent when the page was not filled.", ge=1)


class PrefixEntry(ConfiguredBaseModel):
    "One prefix declaration of the tenant as the service answers it: its IRI, its id in its path (where a client replaces or deletes it), the prefix, the namespace and the version to send back in If-Match (tenant-prefix-registry D-2)."
    id: str = _Field(default=..., title="Identifier", description="The IRI that identifies the object.")
    prefix_id: str = _Field(default=..., title="Prefix id", description="The id of the declaration in its path.")
    prefix_name: str = _Field(default=..., title="Prefix name", description="The prefix a tenant declares, as written before the colon of a compact IRI.")
    namespace_iri: str = _Field(default=..., title="Namespace IRI", description="The namespace IRI a prefix stands for.")
    version: str = _Field(default=..., title="Version", description="The version token of an aggregate, stated about its graph IRI. The session writes it. A class that requires it (such as the prefix entry) shows it in the served API.")


class PrefixList(ConfiguredBaseModel):
    "The prefix declarations of the tenant, ordered by prefix."
    entries: list[PrefixEntry] = _Field(default=..., title="Entries", description="The prefix entries of a tenant.")


class Assignable(ConfiguredBaseModel):
    "A principal who may be assigned in a tenant, with the sorted names of its roles on the tenant; empty for a principal that holds none by role."
    assignable_principal: str = _Field(default=..., title="Assignable principal", description="The IRI of the principal who may be assigned.")
    assignable_roles: _Optional[list[str]] = _Field(default=None, title="Assignable roles", description="The sorted names of the roles the principal holds on the tenant.")


# Model rebuild
# see https://pydantic-docs.helpmanual.io/usage/models/#rebuilding-a-model
Referrer.model_rebuild()
ReferrerList.model_rebuild()
MemberList.model_rebuild()
History.model_rebuild()
PrefixEntry.model_rebuild()
PrefixList.model_rebuild()
Assignable.model_rebuild()
