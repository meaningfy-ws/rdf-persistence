"""Running the aggregate and delete rules of a write or a removal (aggregate-validators PD-7, D-5)."""

import inspect
from collections.abc import Iterable

from pydantic import BaseModel, ValidationError

from rdf_persistence.collaboration.services.rule_types import (
    AggregateReader,
    AggregateValidator,
    DeleteValidator,
)
from rdf_persistence.core.domain.exceptions import (
    Conflict,
    DatabaseGone,
    InvalidBody,
    RuleRefusal,
    StoreUnavailable,
)
from rdf_persistence.core.domain.generated.rp_core import Principal


def _require_none(kind: str, name: str, result: object) -> None:
    if result is not None:
        raise TypeError(f"{kind} validator {name} returns None or raises, not {result!r}")


async def run_aggregate_validators(
    rules: Iterable[AggregateValidator],
    old: BaseModel | None,
    new: BaseModel,
    principal: Principal,
    reader: AggregateReader,
) -> None:
    """Run ``rules`` in order on copies of ``old`` and ``new``; the first refusal stops the write (PD-7).

    ``InvalidBody`` and pydantic's ``ValidationError`` pass as they are (422), and so does ``RuleRefusal``,
    which carries a problem of the application's own (the entrypoint answers it), and so do the store errors
    the reader may raise and the ``Conflict`` it raises when an aggregate read changed within the
    transaction (409). Anything else a rule raises is a bug in it: ``RuntimeError`` naming the rule,
    chained to the error. A result other than None, after awaiting, is ``TypeError``.
    """
    for rule in rules:
        name = getattr(rule, "__qualname__", repr(rule))
        try:
            result: object = rule(
                None if old is None else old.model_copy(deep=True),
                new.model_copy(deep=True),
                principal,
                reader,
            )
            if inspect.isawaitable(result):
                result = await result
        except (
            InvalidBody,
            ValidationError,
            StoreUnavailable,
            DatabaseGone,
            Conflict,
            RuleRefusal,
        ):
            raise
        except Exception as error:
            raise RuntimeError(
                f"aggregate validator {name} raised {type(error).__name__}: {error}"
            ) from error
        _require_none("aggregate", name, result)


async def run_delete_validators(
    rules: Iterable[DeleteValidator],
    old: BaseModel,
    principal: Principal,
    reader: AggregateReader,
) -> None:
    """Run ``rules`` in order on copies of ``old``; the first refusal stops the removal (D-5).

    A rule refuses by raising ``Refused`` (D-12), which passes as it is; so does a plain ``Conflict``
    (the reader's version clash), and so do the store errors the reader may raise. Anything else a rule raises, ``InvalidBody`` included (a delete has no body to
    call invalid), is a bug in it: ``RuntimeError`` naming the rule, chained to the error. A result
    other than None, after awaiting, is ``TypeError``.
    """
    for rule in rules:
        name = getattr(rule, "__qualname__", repr(rule))
        try:
            result: object = rule(old.model_copy(deep=True), principal, reader)
            if inspect.isawaitable(result):
                result = await result
        except (StoreUnavailable, DatabaseGone, Conflict):
            raise
        except Exception as error:
            raise RuntimeError(
                f"delete validator {name} raised {type(error).__name__}: {error}"
            ) from error
        _require_none("delete", name, result)
