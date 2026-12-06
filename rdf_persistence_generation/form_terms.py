"""The terms of the form hints (DEC-9, D-10).

The terms are those of SHACL 1.2 UI (Working Draft of 1 December 2026, DD-18). The editor and viewer
names are the enums ``FormEditor`` and ``FormViewer`` of the generator's model, each value carrying
its term as ``meaning``; this module reads them from the model once. The shapes extension writes the
terms and the hard rule ``form_hints`` accepts only their names; neither imports the other.
"""

from collections.abc import Mapping
from types import MappingProxyType

from linkml_runtime.utils.schemaview import SchemaView
from rdflib import URIRef

from rdf_persistence.schema.services.vocabulary import RP
from rdf_persistence_generation.config import GENERATION_MODEL

SHUI = "http://www.w3.org/ns/shacl-ui/"

READ_ONLY = URIRef(f"{SHUI}readOnly")
# The toolkit's own hint, not a term of the draft: the class a reference slot points at (react-layer DEC-13).
# It never validates; ``sh:class`` would refuse a write whose target lives in another graph.
REFERENCES = RP["references"]
EDITOR = URIRef(f"{SHUI}editor")
VIEWER = URIRef(f"{SHUI}viewer")


def _terms(view: SchemaView, enum: str) -> Mapping[str, URIRef]:
    """Each annotation name of the enum with the IRI of the term of the draft it stands for."""
    values = view.get_enum(enum).permissible_values
    return MappingProxyType(
        {name: URIRef(str(view.expand_curie(str(pv.meaning)))) for name, pv in values.items()}
    )


_VIEW = SchemaView(str(GENERATION_MODEL))
EDITORS: Mapping[str, URIRef] = _terms(_VIEW, "FormEditor")
VIEWERS: Mapping[str, URIRef] = _terms(_VIEW, "FormViewer")
