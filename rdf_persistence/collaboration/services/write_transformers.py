"""Write transformers: a consumer's rules that set slots of a body before it is guarded (generic-write-contract PD-4)."""

import copy
import inspect
from collections.abc import Iterable, Mapping, Sequence
from pathlib import Path
from typing import Any

from linkml_runtime.utils.schemaview import SchemaView
from pydantic import BaseModel, ValidationError
from rdflib import RDF, URIRef

from rdf_persistence.collaboration.services.aggregate_reader import Reader, ignore
from rdf_persistence.collaboration.services.file_reads import FileReads
from rdf_persistence.collaboration.services.rule_keys import chain, checked_roots, gather, iri
from rdf_persistence.collaboration.services.rule_keys import model_class as keyed_model_class
from rdf_persistence.collaboration.services.rule_types import (
    AggregateReader,
    Decode,
    WriteTransformer,
)
from rdf_persistence.core.domain.exceptions import (
    Conflict,
    DatabaseGone,
    InvalidBody,
    RuleRefusal,
    StoreUnavailable,
)
from rdf_persistence.core.domain.generated.rp_core import Principal
from rdf_persistence.persistence.services.aggregate_reads import Stored
from rdf_persistence.persistence.services.guard_port import GuardContext
from rdf_persistence.persistence.services.session import Session


class WriteTransformers:
    """The write transformers of a service, keyed by class, checked against the schema and the classes
    written through the generic routes (generic-write-contract PD-4, DEC-9).

    Raises:
        ValueError: A key is not a class, is a mixin, is a toolkit class, no root derives from it, is
            the tenant root, or no class in ``written`` is or derives from it; the message names the key.
        TypeError: A rule is not callable; the message names the key.
    """

    def __init__(  # noqa: PLR0913 - the signature PD-4 fixes
        self,
        view: SchemaView,
        mapping: Mapping[str, Sequence[WriteTransformer]],
        folder: Path,
        *,
        decode: Decode,
        written: Iterable[str],
        tenant_root: str,
        files: FileReads | None = None,
    ) -> None:
        roots = checked_roots(view, mapping, folder, "write transformer")
        check_served(view, mapping, tuple(written), tenant_root)
        self._files = files
        self._view = view
        self._mapping = mapping
        self._decode = decode
        self._names = {iri(view, name): name for name in roots}
        self._class_names = {iri(view, name): name for name in view.all_classes()}

    def applies_to(self, cls_name: str) -> bool:
        """Whether a key is the class, one of its ancestors or one of its descendants."""
        view = self._view
        kin = {*view.class_ancestors(cls_name, mixins=False)}
        kin.update(view.class_descendants(cls_name, mixins=False))
        return any(key in kin for key in self._mapping)

    def select(self, cls_name: str) -> tuple[WriteTransformer, ...]:
        """The transformers for ``cls_name``, most general class first; empty when none applies."""
        return gather(chain(self._view, cls_name), self._mapping)

    def reader(self, session: Session, root: str | None = None) -> AggregateReader:
        """The reader of one write: a snapshot for ``session``'s caller, relying on nothing (DEC-6).

        ``root`` is the IRI the write guards (None: ``any_hidden_referrer`` is refused).
        """
        context = GuardContext(collected={}, rely_on=ignore)
        return Reader(
            session, context, self._class_names, self._decode, self.model_class, root, self._files
        )

    def model_class(self, type_iris: Iterable[str]) -> str | None:
        """The class name to decode a root typed ``type_iris`` as; None when they name none."""
        return keyed_model_class(type_iris, self._names, self._view)

    def decode_stored(self, iri: str, stored: Stored) -> BaseModel:
        """The stored root as its class, tracking included.

        Raises:
            RuntimeError: It does not decode; the client cannot fix it.
        """
        graph, tracked_in, _ = stored
        name = self.model_class(str(t) for t in graph.objects(URIRef(iri), RDF.type))
        try:
            if name is None:
                raise ValueError("it has no single root class")
            return self._decode(name, iri, graph, tracked_in)
        except ValueError as error:
            raise RuntimeError(f"the stored {iri} does not decode: {error}") from error


def check_served(
    view: SchemaView,
    mapping: Mapping[str, Sequence[WriteTransformer]],
    written: tuple[str, ...],
    tenant_root: str,
) -> None:
    """Refuse a key that would never run: the tenant root, or a class no written class derives from."""
    for key in mapping:
        if key == tenant_root:
            raise ValueError(
                f"{key}: the tenant root is not written through the generic aggregate routes"
            )
        if not any(key in view.class_ancestors(name) for name in written):
            raise ValueError(
                f"{key}: no class written through the generic routes is or derives from it"
            )


async def run_write_transformers(  # noqa: PLR0913 - the signature PD-4 fixes
    rules: Iterable[WriteTransformer],
    old: BaseModel | None,
    body: dict[str, Any],
    principal: Principal,
    reader: AggregateReader,
    *,
    fields: frozenset[str],
) -> dict[str, Any]:
    """Run ``rules`` in order, each on copies of ``old`` and ``body``; answer the body with their slots set.

    A rule returns None or a mapping of JSON slot names to values, set on the body before the next rule
    (DEC-5). The refusals ``run_aggregate_validators`` passes pass here too; any other error a rule
    raises, a result that is no mapping, or a key not in ``fields`` is a bug in it (DEC-8):
    ``RuntimeError`` naming the rule (``TypeError`` for the result), chained to the error.
    """
    body = copy.deepcopy(body)
    for rule in rules:
        name = getattr(rule, "__qualname__", repr(rule))
        result = await _call_transformer(rule, old, body, principal, reader)
        if result is not None:
            body.update(_checked_result(name, result, fields))
    return body


async def _call_transformer(
    rule: WriteTransformer,
    old: BaseModel | None,
    body: dict[str, Any],
    principal: Principal,
    reader: AggregateReader,
) -> object:
    name = getattr(rule, "__qualname__", repr(rule))
    try:
        result: object = rule(
            None if old is None else old.model_copy(deep=True),
            copy.deepcopy(body),
            principal,
            reader,
        )
        if inspect.isawaitable(result):
            result = await result
    except (InvalidBody, ValidationError, StoreUnavailable, DatabaseGone, Conflict, RuleRefusal):
        raise
    except Exception as error:
        raise RuntimeError(
            f"write transformer {name} raised {type(error).__name__}: {error}"
        ) from error
    return result


def _checked_result(name: str, result: object, fields: frozenset[str]) -> Mapping[str, Any]:
    if not isinstance(result, Mapping):
        raise TypeError(f"write transformer {name} returns a mapping or None, not {result!r}")
    for key in result:
        if key not in fields:
            raise RuntimeError(
                f"write transformer {name} sets {key!r}, which is not a field a client writes"
            )
    return result
