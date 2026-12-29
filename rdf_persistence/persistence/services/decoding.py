"""Text for a log from an error (the decoding of a stored activity is in ``provenance.services.activity_reads``)."""

from pydantic import ValidationError


def error_text(error: Exception) -> str:
    """``error`` for a log: a validation error names each field at fault and the fault, never the value."""
    if isinstance(error, ValidationError):
        faults = error.errors(include_url=False, include_input=False)
        # A message with a context is filled in from it, and the value can be there: the type then.
        return "; ".join(
            f"{'.'.join(map(str, f['loc']))}: {f['type'] if f.get('ctx') else f['msg']}"
            for f in faults
        )
    return str(error)
