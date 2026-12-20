"""Text for a log from an error (the decoding of a stored activity is in ``provenance.services.activity_reads``)."""

from pydantic import ValidationError


def error_text(error: Exception) -> str:
    """``error`` for a log: a validation error names each field at fault and the fault, never the value."""
    if isinstance(error, ValidationError):
        faults = error.errors(include_url=False, include_input=False, include_context=False)
        return "; ".join(f"{'.'.join(map(str, f['loc']))}: {f['msg']}" for f in faults)
    return str(error)
