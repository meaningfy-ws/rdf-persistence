"""The consumer's code a file passes through: its validators, its fill hook and its after-commit and after-removal callbacks (file-routes-per-class D-6, D-8, DEC-3; file-hooks D-6).

``FileHooks`` holds the ``file_validators``, ``file_fills``, ``after_commit`` and ``after_removal``
of ``install_service``, checked against the schema once; it runs the validators and the fill hook of
a class before the bytes are put and names its callbacks once the change is committed.
"""

import asyncio
import inspect
import json
from collections.abc import Awaitable, Callable, Iterable, Mapping, Sequence
from typing import Any

from linkml_runtime.linkml_model.meta import SlotDefinition
from linkml_runtime.utils.schemaview import SchemaView
from rdflib import Graph

from rdf_persistence.api.services.multipart_upload import SERVICE_SLOTS
from rdf_persistence.core.domain.exceptions import InvalidBody, RuleRefusal
from rdf_persistence.core.domain.generated.rp_core import RpAnnotation
from rdf_persistence.schema.services.schema_annotations import flag, json_name
from rdf_persistence.schema.services.schema_families import derived_slots, family, is_held
from rdf_persistence.schema.services.schema_roots import is_stored_file

FileValidator = Callable[[str | None, str, bytes], Awaitable[None] | None]
"""A rule on a file: called with (file name, stored media type, bytes); it only refuses, by raising."""

FileFill = Callable[
    [str | None, str, bytes, Graph | None], Mapping[str, Any] | Awaitable[Mapping[str, Any]]
]
"""A fill hook: called with (file name, stored media type, bytes, the parsed graph of a class that loads one, else None); it answers the values of the class's filled slots by JSON name."""


class FileHooks:
    """The validators, the fill hooks and the after-commit and after-removal callbacks of the file classes, by class name."""

    def __init__(  # noqa: PLR0913 -- the consumer's four arguments, and the classes they may name
        self,
        view: SchemaView,
        validators: Mapping[str, Sequence[FileValidator]] = {},
        *,
        served: Iterable[str] = (),
        after_commit: Mapping[str, Sequence[Callable[..., object]]] = {},
        after_removal: Mapping[str, Sequence[Callable[..., object]]] = {},
        fills: Mapping[str, FileFill] = {},
    ) -> None:
        """Keep ``validators``, ``after_commit`` and ``after_removal``, each key a file class that is, or is an ancestor of, a ``served`` root class, and ``fills``, one for each ``served`` file class that names filled slots.

        Raises:
            ValueError: A key is no such class, a served file class has filled slots and no hook, or
                a slot cannot be filled (see ``_check_fills``); the message names the class.
            TypeError: A rule, callback or hook is not callable; the message names the class.
        """
        self._view = view
        served = tuple(served)  # read twice, and it may be a generator
        reachable = {name for root in served for name in view.class_ancestors(root)}
        for argument, hooks in (
            ("file_validators", validators),
            ("after_commit", after_commit),
            ("after_removal", after_removal),
        ):
            for key, rules in hooks.items():
                if not _is_file_class(view, key, reachable):
                    raise ValueError(
                        f"{argument} names {key}, which is no file class "
                        "(StoredFile, or derived from it) of a served root class"
                    )
                if not all(callable(rule) for rule in rules):
                    raise TypeError(f"{argument} of {key} holds a rule that is not callable")
        self._validators = validators
        self._after_commit = after_commit
        self._after_removal = after_removal
        self._fills = fills
        self._check_fills([name for name in served if _is_file_class(view, name, reachable)])

    def _check_fills(self, served: Sequence[str]) -> None:
        """Refuse a wrong key of the fill hooks, then what is wrong with each ``served`` file class, in order."""
        for key, hook in self._fills.items():
            if key not in served or not self.filled(key):
                raise ValueError(
                    f"file_fills names {key}, which is no served file class "
                    "that names filled slots (rp_derived)"
                )
            if not callable(hook):
                raise TypeError(f"file_fills of {key} is not callable")
        for name in served:
            self._check_filled(name)

    def _check_filled(self, name: str) -> None:
        """Refuse a slot of the served file class ``name`` that cannot be filled, a derived class with other filled slots and a missing hook."""
        slots = self.filled(name)
        for slot in self._filled_slots(name):
            _require_fillable(self._view, name, slot)
        for kind in family(self._view, name, concrete=True):
            if self.filled(str(kind.name)) != slots:
                raise ValueError(
                    f"{kind.name}: its filled slots differ from those of {name}, "
                    "the class it is served as"
                )
        if slots and name not in self._fills:
            raise ValueError(f"{name}: no fill hook fills {', '.join(slots)}")

    def _filled_slots(self, cls: str) -> list[SlotDefinition]:
        return [self._view.induced_slot(name, cls) for name in derived_slots(self._view, cls)]

    def filled(self, cls: str) -> tuple[str, ...]:
        """The JSON names of the slots a fill hook fills on the file class ``cls``; none for another class."""
        if not is_stored_file(self._view, self._view.get_class(cls)):
            return ()
        return tuple(json_name(slot) for slot in self._filled_slots(cls))

    def has_fill(self, cls: str) -> bool:
        """Whether ``cls`` has a fill hook."""
        return cls in self._fills

    async def fill(
        self, cls: str, name: str | None, media_type: str, content: bytes, graph: Graph | None
    ) -> dict[str, Any]:
        """The values the fill hook of ``cls`` answers for the file, by JSON name, without the ``None`` ones.

        ``InvalidBody`` and ``RuleRefusal`` pass as they are; any other error is ``RuntimeError``
        naming the hook, chained to it. An answer that is no mapping of the filled slots to JSON
        values is ``TypeError``. Neither message quotes the answer or the error: they come from the
        file's content, and a log may keep them.
        """
        hook = self._fills[cls]
        label = _label(hook)
        try:
            answer = await _called(hook, name, media_type, content, graph)
        except (InvalidBody, RuleRefusal):
            raise
        except Exception as error:
            raise RuntimeError(f"file fill hook {label} raised {type(error).__name__}") from error
        slots = self.filled(cls)
        fault = None
        if not isinstance(answer, Mapping):
            fault = "is no mapping"
        elif not set(answer) <= set(slots):
            fault = "names another slot"
        elif not _is_json(dict(answer)):
            fault = "holds a value JSON cannot hold"
        if fault:
            raise TypeError(
                f"file fill hook {label} answers the filled slots {', '.join(slots)} "
                f"as JSON values; its answer {fault}"
            )
        return {slot: value for slot, value in answer.items() if value is not None}

    def callbacks_of(self, cls: str) -> list[Callable[..., object]]:
        """The ``after_commit`` callbacks of ``cls`` and its ancestors, the most general class's first."""
        return self._of(cls, self._after_commit)

    def removal_callbacks_of(self, cls: str) -> list[Callable[..., object]]:
        """The ``after_removal`` callbacks of ``cls`` and its ancestors, the most general class's first."""
        return self._of(cls, self._after_removal)

    def _of(
        self, cls: str, callbacks: Mapping[str, Sequence[Callable[..., object]]]
    ) -> list[Callable[..., object]]:
        return [
            callback
            for owner in reversed(self._view.class_ancestors(cls))
            for callback in callbacks.get(owner, ())
        ]

    def reads_bytes(self, cls: str) -> bool:
        """Whether ``cls`` has a fill hook, or it or an ancestor a validator, so a file of ``cls`` must be read whole."""
        ancestors = self._view.class_ancestors(cls)
        return self.has_fill(cls) or any(self._validators.get(owner) for owner in ancestors)

    async def validate(self, cls: str, name: str | None, media_type: str, content: bytes) -> None:
        """Run the rules of ``cls`` and its ancestors, the most general class's first; the first refusal stops the file.

        ``InvalidBody`` and ``RuleRefusal`` pass as they are; any other error is a bug in the rule:
        ``RuntimeError`` naming it, chained to the error. A result other than ``None`` is ``TypeError``.
        """
        for owner in reversed(self._view.class_ancestors(cls)):
            for rule in self._validators.get(owner, ()):
                await _run(rule, name, media_type, content)


def _is_file_class(view: SchemaView, key: str, reachable: set[str]) -> bool:
    cls = view.get_class(key)
    return cls is not None and key in reachable and is_stored_file(view, cls)


def _require_fillable(view: SchemaView, cls: str, slot: SlotDefinition) -> None:
    if slot.name in SERVICE_SLOTS or flag(slot, RpAnnotation.TOOLKIT_FILLED):
        raise ValueError(
            f"{cls}: {json_name(slot)} is set by the service and cannot be a filled slot"
        )
    if is_held(view, slot):  # a document change keeps a filled slot as the root's own statements
        raise ValueError(
            f"{cls}: the filled slot {json_name(slot)} holds its values; "
            "a filled slot holds plain values or references"
        )


def _is_json(answer: dict[str, Any]) -> bool:
    try:
        json.dumps(answer)
    except (TypeError, ValueError):
        return False
    return True


def _label(hook: Callable[..., object]) -> str:
    return getattr(hook, "__qualname__", repr(hook))


async def _called(hook: Callable[..., object], *given: object) -> Any:
    """What ``hook`` answers: a plain function may be slow (parsing a big file), so it runs off the event loop."""
    result = (
        hook(*given) if inspect.iscoroutinefunction(hook) else await asyncio.to_thread(hook, *given)
    )
    return await result if inspect.isawaitable(result) else result


async def _run(rule: FileValidator, name: str | None, media_type: str, content: bytes) -> None:
    """Call one rule; see ``FileHooks.validate`` for what passes and what is wrapped."""
    label = _label(rule)
    try:
        result = await _called(rule, name, media_type, content)
    except (InvalidBody, RuleRefusal):
        raise
    except Exception as error:
        raise RuntimeError(
            f"file validator {label} raised {type(error).__name__}: {error}"
        ) from error
    if result is not None:
        raise TypeError(f"file validator {label} returns None or raises, not {result!r}")
