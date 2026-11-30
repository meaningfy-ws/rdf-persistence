"""What every pass writes into a definition the same way: a note as a description, an annotation (PD-2, PD-11)."""

from linkml_runtime.linkml_model import Annotation


def description_of(note: str | None) -> str | None:
    """A note as a description: line ends as ``\\n``, outer whitespace stripped, nothing when empty (PD-11)."""
    text = (note or "").replace("\r\n", "\n").strip()
    return text or None


def has_note(note: str | None) -> bool:
    """Whether a note says anything: the note a description would be written from."""
    return description_of(note) is not None


def annotation(tag: str, value: str) -> Annotation:
    return Annotation(tag=tag, value=value)
