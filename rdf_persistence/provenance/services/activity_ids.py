"""The one place an activity id is minted, and what an activity id is (message-bus PD-3, split-the-themes D-8)."""

import uuid
from typing import Any, Final

from rdf_persistence.iris.domain.layout import URN_UUID
from rdf_persistence.provenance.domain.generated.rp_provenance import Activity

ID_PREFIX: Final = URN_UUID  # one literal, two names: importers of this one keep it


def new_activity_id() -> str:
    """A new activity IRI: ``urn:uuid:`` and a random UUID (PD-3)."""
    return f"{ID_PREFIX}{uuid.uuid4()}"


def is_activity_id(text: str) -> bool:
    """Whether ``text`` is ``urn:uuid:`` and a UUID in its canonical form."""
    tail = text.removeprefix(ID_PREFIX)
    try:
        return text.startswith(ID_PREFIX) and str(uuid.UUID(tail)) == tail
    except ValueError:
        return False


def new_activity[A: Activity](cls: type[A], **slots: Any) -> A:
    """An activity of ``cls`` with a new provisional id and ``slots``: the one mint of an activity."""
    return cls(id=new_activity_id(), **slots)
