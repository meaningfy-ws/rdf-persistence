"""What a connector may be: the association-class test and the direction rule, in one place (PD-5).

``links.refusals._refusal`` calls both and ``owned_ends._accepted`` calls ``wrong_direction``, so the slot pass
and the composition tree never disagree on an association's direction. ``_accepted`` keeps its own
association-class test, which reads the field only (D-8). Pure: it reads a ``UmlLink`` and nothing
else.
"""

from rdf_persistence_generation.generated.rp_generation import UmlLink, UmlLinkKind
from rdf_persistence_generation.uml.models.ea_terms import (
    ASSOCIATION_CLASS,
    BIDIRECTIONAL,
    DIRECTED,
)


def is_association_class(link: UmlLink) -> bool:
    """Whether a connector is drawn with an association class (named by the field or by its sub type)."""
    return bool(link.association_class) or link.sub_type == ASSOCIATION_CLASS


def wrong_direction(link: UmlLink) -> str | None:
    """Why an association's direction is not accepted (D-14), or None when it is.

    ``Source -> Destination`` takes the destination role only; a source role as well asks for
    ``Bi-Directional``, as the model2owl convention does. ``Bi-Directional`` takes both.
    """
    if link.link_kind != UmlLinkKind.ASSOCIATION or link.direction == BIDIRECTIONAL:
        return None
    if link.direction != DIRECTED:
        return f"direction {link.direction}" if link.direction else "no direction"
    if link.source_role:
        return f"direction {DIRECTED} with a source role, which needs {BIDIRECTIONAL}"
    return None
