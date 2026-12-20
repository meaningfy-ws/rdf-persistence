from linkml_runtime.linkml_model.meta import ClassDefinition, SlotDefinition
from rdflib import XSD

from rdf_persistence.schema.services.schema_families import ANY_CLASS_URI

# Decimal and float are JSON strings holding their lexical form, so they are not here (DEC-8, PD-8).
NUMBER_URIS = frozenset({XSD.integer, XSD.double})
# A language string is a JSON value object, written inline, not an alias type (PD-13, P-4).
LANG_STRING_TYPE = '{ "@value": string; "@language": string }'
UNION = " | "


def has_interface(cls: ClassDefinition) -> bool:
    """Mixins fold into their users and ``linkml:Any`` is ``unknown``; neither is an interface."""
    return not cls.mixin and cls.class_uri != ANY_CLASS_URI


def family_name(class_name: str) -> str:
    """The name of the type that is the family of the class ``class_name`` (D-9)."""
    return f"{class_name}Family"


def _suffix(slot: SlotDefinition) -> str:
    """``[]`` after the type of a multivalued slot."""
    return "[]" if slot.multivalued else ""


def array_of(type_: str, slot: SlotDefinition) -> str:
    """``type_`` as the type of the slot's values: a union is parenthesised before ``[]``."""
    if slot.multivalued and UNION in type_:
        return f"({type_})[]"
    return f"{type_}{_suffix(slot)}"


def doc(text: str | None) -> str:
    """A one-line doc comment of ``text``; empty when there is none."""
    if not text:
        return ""
    return f"/** {' '.join(text.split()).replace('*/', '*\\/')} */"
