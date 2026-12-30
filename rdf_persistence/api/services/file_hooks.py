"""The consumer's code a file passes through: its validators and its after-commit and after-removal callbacks (file-routes-per-class D-6, D-8, DEC-3).

``FileHooks`` holds the ``file_validators``, ``after_commit`` and ``after_removal`` of
``install_service``, checked against the schema once; it runs the validators of a class before the
bytes are put and names its callbacks once the change is committed.
"""

import asyncio
import inspect
from collections.abc import Awaitable, Callable, Iterable, Mapping, Sequence

from linkml_runtime.utils.schemaview import SchemaView

from rdf_persistence.core.domain.exceptions import InvalidBody, RuleRefusal
from rdf_persistence.schema.services.schema_roots import is_stored_file

FileValidator = Callable[[str | None, str, bytes], Awaitable[None] | None]
"""A rule on a file: called with (file name, stored media type, bytes); it only refuses, by raising."""


class FileHooks:
    """The validators and the after-commit callbacks of the file classes, by class name."""

    def __init__(
        self,
        view: SchemaView,
        validators: Mapping[str, Sequence[FileValidator]] = {},
        *,
        served: Iterable[str] = (),
        after_commit: Mapping[str, Sequence[Callable[..., object]]] = {},
        after_removal: Mapping[str, Sequence[Callable[..., object]]] = {},
    ) -> None:
        """Keep ``validators``, ``after_commit`` and ``after_removal``, each key a file class that is, or is an ancestor of, a ``served`` root class.

        Raises:
            ValueError: A key is no such class; the message names it.
            TypeError: A rule or callback is not callable; the message names the class.
        """
        self._view = view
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

    def has_validators(self, cls: str) -> bool:
        """Whether ``cls`` or an ancestor has a validator, so a file of ``cls`` must be read whole."""
        return any(self._validators.get(owner) for owner in self._view.class_ancestors(cls))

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


async def _run(rule: FileValidator, name: str | None, media_type: str, content: bytes) -> None:
    """Call one rule; see ``FileHooks.validate`` for what passes and what is wrapped."""
    label = getattr(rule, "__qualname__", repr(rule))
    try:
        # a plain function may be slow (parsing a big file): off the event loop, as the cost it is
        result: object = (
            rule(name, media_type, content)
            if inspect.iscoroutinefunction(rule)
            else await asyncio.to_thread(rule, name, media_type, content)
        )
        if inspect.isawaitable(result):
            result = await result
    except (InvalidBody, RuleRefusal):
        raise
    except Exception as error:
        raise RuntimeError(
            f"file validator {label} raised {type(error).__name__}: {error}"
        ) from error
    if result is not None:
        raise TypeError(f"file validator {label} returns None or raises, not {result!r}")
