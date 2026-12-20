"""What the schema says about the file classes: their byte limits (file-routes-per-class D-2).

Read from the schema at start-up, by generic code (DEC-1): a class's own tags are model-derived data.
"""

from linkml_runtime.linkml_model.meta import ClassDefinition
from linkml_runtime.utils.schemaview import SchemaView

from rdf_persistence.core.domain.generated.rp_core import RpAnnotation
from rdf_persistence.iris.services.generated.rp_iris_services import ServiceSettings
from rdf_persistence.schema.services.schema_annotations import annotation_text


class FileClasses:
    """The file classes of a schema and the service settings that bound them."""

    def __init__(self, view: SchemaView, settings: ServiceSettings) -> None:
        self._view = view
        assert settings.max_file_bytes is not None, "ServiceSettings defaults it"
        self._cap = settings.max_file_bytes

    def limit_of(self, cls: ClassDefinition) -> int:
        """The most bytes a file of ``cls`` may hold.

        The nearest ``rp_max_file_bytes`` up the ``is_a`` chain (mixins do not count), never above the
        setting ``max_file_bytes``, which stays the memory cap (DD-26); the setting when no class
        up the chain has the annotation.
        """
        for name in self._view.class_ancestors(cls.name, mixins=False):
            text = annotation_text(self._view.get_class(name), RpAnnotation.RP_MAX_FILE_BYTES)
            if text:
                return min(int(text), self._cap)
        return self._cap
