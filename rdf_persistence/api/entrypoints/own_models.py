"""The models of the consumer's own routes that have the name of a component the service publishes (#1258).

FastAPI names a component after its class, and the service publishes its own schema under some of
those names. A consumer's class with such a name takes its module-qualified one instead, the way
Pydantic names two classes that share a name. A class the service publishes itself keeps its name.
"""

import re
from collections.abc import Callable, Collection, Iterable, Iterator
from copy import deepcopy
from typing import Any

from fastapi import FastAPI
from fastapi.openapi.utils import get_fields_from_routes
from fastapi.routing import RouteContext, iter_route_contexts
from fastapi.utils import deep_dict_update
from pydantic import BaseModel, ConfigDict, TypeAdapter

from rdf_persistence.core.services.artifacts import COMPONENT_REFERENCES
from rdf_persistence.persistence.services.generated_models import GeneratedModels

TOOLKIT_PACKAGE = "rdf_persistence."
# the core schemas of the classes Pydantic publishes as definitions
_NAMED_TYPES = frozenset({"model", "dataclass", "typed-dict", "enum"})
_NOT_IN_A_NAME = re.compile(r"[^a-zA-Z0-9_-]")


def _named_classes(annotation: Any, config: ConfigDict | None = None) -> Iterator[type]:
    """The classes ``annotation`` holds, at any depth, that OpenAPI names as components."""
    pending: list[object] = [TypeAdapter(annotation, config=config).core_schema]
    while pending:
        node = pending.pop()
        if isinstance(node, dict):
            cls = node.get("cls")  # a mapping of fields may have one named ``cls`` or ``type``
            if isinstance(cls, type) and node.get("type") in _NAMED_TYPES:
                yield cls
            pending.extend(node.values())
        elif isinstance(node, list | tuple):
            pending.extend(node)


def published_by_service(
    models: GeneratedModels, listed: Iterable[type[BaseModel]]
) -> Callable[[type], bool]:
    """Whether a class is one the service publishes: the toolkit's, a generated one, or one a ``listed`` refusal problem brings."""
    packages = {cls.__module__.rpartition(".")[0] for cls in models.classes().values()}
    brought = {cls for problem in listed for cls in _named_classes(problem)}

    def published(cls: type) -> bool:
        return (
            cls in brought
            or cls.__module__.startswith(TOOLKIT_PACKAGE)
            or cls.__module__.rpartition(".")[0] in packages
        )

    return published


def _qualified(cls: type) -> str:
    """The component name of ``cls`` with its module, as Pydantic writes it."""
    return _NOT_IN_A_NAME.sub("_", f"{cls.__module__}.{cls.__qualname__}".replace(".", "__"))


def _repointed(node: Any, moved: dict[str, str], written: Any = None) -> Any:
    """A copy of ``node`` with each string that is a key of ``moved`` replaced (a ``$ref``, a discriminator's mapping).

    ``written`` is what the route's author wrote at this place by hand, which stays as it is.
    """
    if node == written:
        return node
    if isinstance(node, dict):
        by_key = written if isinstance(written, dict) else {}
        return {key: _repointed(value, moved, by_key.get(key)) for key, value in node.items()}
    if isinstance(node, list):
        kept = written if isinstance(written, list) else []
        return [value if value in kept else _repointed(value, moved) for value in node]
    return moved.get(node, node)


def _written_by_hand(context: RouteContext) -> dict[str, Any]:
    """The parts of the route's operation that come from its ``responses`` and ``openapi_extra``."""
    responses = {str(status): answer for status, answer in (context.responses or {}).items()}
    written = {"responses": deepcopy(responses)}
    deep_dict_update(written, context.openapi_extra or {})
    return written


def _own_names(
    context: RouteContext, clashing: Collection[str], published: Callable[[type], bool]
) -> dict[str, str]:
    """The qualified name of each consumer class of the route with a name of ``clashing``, by that name."""
    return {
        cls.__name__: _qualified(cls)
        for field in get_fields_from_routes([context])
        for cls in _named_classes(field.field_info.annotation, field.config)
        if cls.__name__ in clashing and not published(cls)
    }


def rename_own_models(
    document: dict[str, Any],
    app: FastAPI,
    taken: Collection[str],
    published: Callable[[type], bool],
) -> None:
    """Give each consumer class of ``app``'s routes named like a component of ``taken`` its qualified name, in place.

    ``document`` is FastAPI's, before the service's components are added. Only the operations that
    use such a class are pointed at the new name, and not in what was written by hand: a toolkit
    route's reference means the service's.
    """
    schemas = document.get("components", {}).get("schemas", {})
    clashing = schemas.keys() & taken
    if not clashing:
        return
    renamed: dict[str, str] = {}
    for section, routes in (("paths", app.routes), ("webhooks", app.webhooks.routes)):
        for context in iter_route_contexts(routes):
            own = _own_names(context, clashing, published)
            renamed |= own
            item = document.get(section, {}).get(context.path_format, {})
            for method in item.keys() & {m.lower() for m in context.methods or ()} if own else ():
                item[method] = _repointed(item[method], _references(own), _written_by_hand(context))
    document["components"]["schemas"] = {
        renamed.get(name, name): _repointed(schema, _references(renamed))
        for name, schema in schemas.items()
    }


def _references(names: dict[str, str]) -> dict[str, str]:
    return {
        f"{COMPONENT_REFERENCES}{old}": f"{COMPONENT_REFERENCES}{new}" for old, new in names.items()
    }
