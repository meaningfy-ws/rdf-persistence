"""What the write guard of a collection knows when its check starts, and the heads it keeps (review-floors PD-5)."""

from collections.abc import Iterable
from dataclasses import dataclass

from rdf_persistence.persistence.services.generated.rp_persistence_services import AggregateHead
from rdf_persistence.persistence.services.guard_port import GuardContext
from rdf_persistence.persistence.services.session import Session
from rdf_persistence.reference_collections.domain.generated.rp_collections import (
    ReferenceCollection,
)


def exact_heads(own: str, heads: Iterable[AggregateHead]) -> list[AggregateHead]:
    """The ``heads`` stored with exactly the class whose IRI is ``own``."""
    return [h for h in heads if own in h.head_types]


@dataclass(frozen=True)
class CollectionCheck:
    """What is known when the check of a collection starts (review-floors PD-5)."""

    session: Session
    iri: str
    name: str
    collection: ReferenceCollection
    context: GuardContext
    adding: bool
