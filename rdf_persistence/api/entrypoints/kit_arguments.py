"""The kit's constructor arguments, checked and turned into what the kit wires (split-the-api-kit DD-10)."""

import logging
from collections.abc import Iterable, Mapping, Sequence
from pathlib import Path

from linkml_runtime.utils.schemaview import SchemaView
from pydantic import BaseModel
from rdflib import Graph, URIRef

from rdf_persistence.access.domain.generated.rp_access import Action, RoleDefinition, RoleLevel
from rdf_persistence.access.services.access import AccessRules
from rdf_persistence.access.services.identity import Identity, NoIdentity
from rdf_persistence.access.services.policy import AccessPolicy
from rdf_persistence.access.services.policy_file import load_policy
from rdf_persistence.api.entrypoints.generated.rp_api_entrypoints import Problem
from rdf_persistence.collaboration.services.file_reads import FileReads
from rdf_persistence.collaboration.services.rule_types import WriteTransformer
from rdf_persistence.collaboration.services.workflows import Workflows
from rdf_persistence.collaboration.services.write_transformers import WriteTransformers
from rdf_persistence.core.adapters.generated.rp_core_adapters import LogContext
from rdf_persistence.core.adapters.telemetry import log_extra
from rdf_persistence.files.services.file_classes import FileClasses
from rdf_persistence.files.services.files import FileStore
from rdf_persistence.iris.services.generated.rp_iris_services import ServiceSettings
from rdf_persistence.persistence.services.mapper import GeneratedModels, Mapper
from rdf_persistence.persistence.services.store import (
    Store,
    ToolkitStore,
    TracedStore,
    system_name_of,
)
from rdf_persistence.schema.services.schema_families import (
    client_written_roots,
    derived_slots,
    family,
)

log = logging.getLogger(__name__)


def toolkit_store(raw: Store) -> ToolkitStore:
    """The store the kit's services use: ``raw`` traced under its system name, then guarded (DEC-6)."""
    return ToolkitStore(TracedStore(raw, system_name_of(raw)))


def checked_refusal_problems(
    classes: Iterable[type[BaseModel]],
) -> tuple[type[BaseModel], ...]:
    """``classes`` as a tuple (read once); ``TypeError`` naming the first that is not a subclass of ``Problem``."""
    classes = tuple(classes)
    for cls in classes:
        if not (isinstance(cls, type) and issubclass(cls, Problem)):
            raise TypeError(f"refusal problem {cls!r} is not a subclass of Problem")
    return classes


def service_rules(
    rules: AccessRules | AccessPolicy | Path | None, settings: ServiceSettings
) -> AccessRules | AccessPolicy:
    """The rules the kit uses: ``rules`` as given, the policy a ``Path`` names, or the default (D-8).

    The default is one tenant-level role, ``settings.creator_role``, holding every action, with a warning.
    """
    if rules is None:
        log.warning(
            "install_service uses the default access rules: the creator role holds every action on its tenant",
            extra=log_extra(LogContext(step="default-rules")),
        )
        return AccessRules(
            [
                RoleDefinition(
                    role=settings.creator_role, level=RoleLevel.TENANT, actions=list(Action)
                )
            ]
        )
    return AccessPolicy.from_document(load_policy(rules)) if isinstance(rules, Path) else rules


def identity_or_none_wired(identity: Identity | None) -> Identity:
    """``identity``, or a ``NoIdentity`` when none is given."""
    return identity if identity is not None else NoIdentity()


def workflows_of(
    workflows: Sequence[Path] | Workflows, view: SchemaView, rules: AccessRules
) -> Workflows:
    """A given ``Workflows`` re-checked against ``view`` and ``rules`` and kept; else the one loaded from the files."""
    if isinstance(workflows, Workflows):
        workflows.require_consistent(view, rules)
        return workflows
    return Workflows.from_files(workflows, view, rules)


def file_reads(files: FileStore, view: SchemaView, settings: ServiceSettings) -> FileReads:
    """What a validator's reader reads a stored file with: the blobs, bounded by the class's limit."""
    classes = FileClasses(view, settings)
    return FileReads(files, lambda name: classes.limit_of(view.get_class(name)))


def write_transformers(
    mapping: Mapping[str, Sequence[WriteTransformer]],
    folder: Path,
    *,
    view: SchemaView,
    models: GeneratedModels,
    mapper: Mapper,
    tenant_root: str,
    files: FileReads,
) -> WriteTransformers:
    """The registry over the classes the generic routes write: the served ones the client writes (PD-6)."""
    written = [cls.name for cls in client_written_roots(view)]

    def decode(name: str, iri: str, graph: Graph, tracked_in: URIRef | None) -> BaseModel:
        return mapper.from_graph(models.named(name), iri, graph, tracked_in)

    registry = WriteTransformers(
        view,
        mapping,
        folder,
        decode=decode,
        written=written,
        tenant_root=tenant_root,
        files=files,
    )
    for name in written:
        for kind in family(view, name, concrete=True):
            slots = derived_slots(view, kind.name)
            if slots and not registry.select(kind.name):
                raise ValueError(f"{kind.name}: no write transformer derives {' '.join(slots)}")
    return registry
