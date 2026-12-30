"""What a log may say of an error (the decoding of a stored activity is in ``provenance.services.activity_reads``)."""

import sys
from collections.abc import Iterator

from pydantic import ValidationError

from rdf_persistence.core.domain.exceptions import StoredDataInvalid
from rdf_persistence.persistence.services.jsonld import JsonLdError


def quotes_a_value(error: BaseException) -> bool:
    """Whether ``error``, or one its traceback prints with it, is of a type whose text quotes a stored or sent value."""
    quoting: tuple[type[Exception], ...] = (ValidationError, JsonLdError, StoredDataInvalid)
    # An extra: not loaded, or a module of the application's own, no error is one of its own.
    if graphql_error := getattr(sys.modules.get("graphql"), "GraphQLError", None):
        quoting += (graphql_error,)
    return any(isinstance(link, quoting) for link in _chain(error))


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
