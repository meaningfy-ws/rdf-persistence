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
from rdf_persistence.prefixes.domain.generated.rp_prefixes import PrefixDeclaration


metamodel_version = "1.12.0"
version = "None"


from rdf_persistence.core.domain.base import RpModel as ConfiguredBaseModel

linkml_meta = None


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


# Model rebuild
# see https://pydantic-docs.helpmanual.io/usage/models/#rebuilding-a-model
PrefixEntry.model_rebuild()
PrefixList.model_rebuild()
