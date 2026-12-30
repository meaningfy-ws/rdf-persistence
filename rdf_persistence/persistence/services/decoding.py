"""What a log may say of an error (the decoding of a stored activity is in ``provenance.services.activity_reads``)."""

import sys
from collections.abc import Iterator

from pydantic import ValidationError

from rdf_persistence.core.adapters.telemetry import error_type
from rdf_persistence.core.domain.exceptions import StoredDataInvalid
from rdf_persistence.persistence.services.jsonld import JsonLdError, RelativeIriRefused


def traceable(error: BaseException) -> BaseException | None:
    """``error`` as the ``exc_info`` of a log record; None if it ``quotes_a_value``."""
    return None if quotes_a_value(error) else error


def quotes_a_value(error: BaseException) -> bool:
    """Whether ``error``, or one its traceback prints with it, is of a type whose text quotes a stored or sent value."""
    return _quoting(error) is not None


def quoting_cause(error: BaseException) -> str | None:
    """The type of the error behind ``error`` that quotes a value; None if there is none or it is ``error``."""
    link = _quoting(error)
    return None if link is None or link is error else error_type(link)


def _quoting(error: BaseException) -> BaseException | None:
    """The first of ``error`` and those it came from whose text quotes a value."""
    quoting: tuple[type[Exception], ...] = (
        ValidationError,
        JsonLdError,
        RelativeIriRefused,
        StoredDataInvalid,
    )
    # An extra: not loaded, or a module of the application's own, no error is one of its own.
    if graphql_error := getattr(sys.modules.get("graphql"), "GraphQLError", None):
        quoting += (graphql_error,)
    return next((link for link in _chain(error) if isinstance(link, quoting)), None)


def _chain(error: BaseException) -> Iterator[BaseException]:
    """``error`` and those it came from, each once."""
    seen: set[int] = set()  # a chain of causes can be a circle
    link: BaseException | None = error
    while link is not None and id(link) not in seen:
        yield link
        seen.add(id(link))
        link = link.__cause__ or link.__context__


def error_text(error: Exception) -> str | None:
    """``error`` for a log: a validation error names each field at fault and the fault, never the value.

    None for any other error that ``quotes_a_value``.
    """
    if isinstance(error, ValidationError):
        faults = error.errors(include_url=False, include_input=False)
        # A message with a context is filled in from it, and the value can be there: the type then.
        return "; ".join(
            f"{'.'.join(map(str, f['loc']))}: {f['type'] if f.get('ctx') else f['msg']}"
            for f in faults
        )
    return None if quotes_a_value(error) else str(error)
