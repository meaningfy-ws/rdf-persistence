"""The Enterprise Architect terms the converter compares, and the report's shared strings: one home (PD-8).

It holds the strings EA writes and the converter compares (the connector directions, the object and
association-class types), the two phrases the report repeats, and the module-kind terms bound from the
generated enums (the ``module_kind`` annotation name and its ``domain`` default). Every module of the
converter imports them from here and defines none.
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
ASSOCIATION_CLASS: Final = "Class"  # the type of an association's class; qea compares it case-blind
NOT_MARKED: Final = 0  # the values of an end's `IsAggregate` column
SHARED_MARK: Final = 1
COMPOSITE_MARK: Final = 2
