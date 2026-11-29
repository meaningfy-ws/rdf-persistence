"""The Enterprise Architect terms the converter reads and writes: one home for them (PD-8).

The connector directions and object and diagram types EA writes, the ``module_kind`` annotation and its
default, and the two phrases the report repeats. Every module of the converter imports them from here
and defines none.
"""

from typing import Final

from rdf_persistence.core.domain.generated.rp_core import ModuleKind, RpAnnotation

DIRECTED: Final = "Source -> Destination"  # `t_connector.Direction` of a one-way connector
BIDIRECTIONAL: Final = "Bi-Directional"  # `t_connector.Direction` of a two-way connector
ARROW: Final = "→"
NO_RULE_TAIL: Final = "no rule converts it"
MODULE_KIND: Final = RpAnnotation.MODULE_KIND.value
DOMAIN: Final = ModuleKind.DOMAIN.value
CLASS_TYPE: Final = "Class"
ENUMERATION_TYPE: Final = "Enumeration"
STATECHART_TYPE: Final = "Statechart"
