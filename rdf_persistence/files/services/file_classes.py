"""What the schema says about the file classes: their byte limits (file-routes-per-class D-2).

Read from the schema at start-up, by generic code (DEC-1): a class's own tags are model-derived data.
"""

import mimetypes
from pathlib import PurePath

from linkml_runtime.linkml_model.meta import ClassDefinition
from linkml_runtime.utils.schemaview import SchemaView

from rdf_persistence.core.domain.exceptions import UnsupportedMediaType
from rdf_persistence.core.domain.generated.rp_core import RpAnnotation
from rdf_persistence.files.domain.generated.rp_files import RdfFormat
from rdf_persistence.iris.services.generated.rp_iris_services import ServiceSettings
from rdf_persistence.schema.services.schema_annotations import annotation_text
from rdf_persistence.schema.services.vocabulary import media_types

OCTET_STREAM = "application/octet-stream"
TRUE = "true"
_RDF_SUFFIXES = {
    "ttl": RdfFormat.TURTLE,
    "nt": RdfFormat.NTRIPLES,
    "rdf": RdfFormat.RDFXML,
    "owl": RdfFormat.RDFXML,
    "jsonld": RdfFormat.JSONLD,
    "json-ld": RdfFormat.JSONLD,
}
_MIME = mimetypes.MimeTypes()  # the built-in table only: no host file is read
_MIME.add_type("application/sparql-query", ".rq")
_MIME.add_type("application/sparql-query", ".sparql")
_MIME.add_type("application/sparql-update", ".ru")


def media_type_of(name: str | None) -> str:
    """The media type of the last suffix of ``name``, case ignored (file-routes-per-class D-5).

    The ``RdfFormat`` media types for the RDF suffixes, then the standard library's built-in
    table with the SPARQL suffixes added; ``application/octet-stream`` for no name, no suffix or an
    unknown one.
    """
    suffix = PurePath(name or "").suffix[1:].lower()
    if suffix in _RDF_SUFFIXES:
        return media_types(RdfFormat)[_RDF_SUFFIXES[suffix]]
    return _MIME.guess_type(f"a.{suffix}")[0] or OCTET_STREAM


def rdf_format_of(media_type: str) -> RdfFormat:
    """The ``RdfFormat`` whose media type is ``media_type`` (parameters and case ignored).

    Raises:
        UnsupportedMediaType: It is none; the message names the accepted media types.
    """
    wanted = media_type.split(";")[0].strip().lower()
    known = media_types(RdfFormat)
    for rdf_format, accepted in known.items():
        if accepted == wanted:
            return rdf_format
    raise UnsupportedMediaType(
        f"a file of this class is loaded as RDF; send one of {', '.join(sorted(known.values()))}"
    )


class FileClasses:
    """The file classes of a schema and the service settings that bound them."""

    def __init__(self, view: SchemaView, settings: ServiceSettings) -> None:
        self._view = view
        assert settings.max_file_bytes is not None, "ServiceSettings defaults it"
        self._cap = settings.max_file_bytes

    def _flag(self, cls: ClassDefinition, tag: RpAnnotation) -> bool:
        """The nearest ``tag`` up the ``is_a`` chain of ``cls`` says ``true``."""
        for name in self._view.class_ancestors(cls.name, mixins=False):
            text = annotation_text(self._view.get_class(name), tag)
            if text:
                return text.lower() == TRUE
        return False

    def takes_extension(self, cls: ClassDefinition) -> bool:
        """Whether an upload of ``cls`` takes its media type from the file name (``rp_media_type_from_extension``)."""
        return self._flag(cls, RpAnnotation.RP_MEDIA_TYPE_FROM_EXTENSION)

    def loads_graph(self, cls: ClassDefinition) -> bool:
        """Whether the bytes of a file of ``cls`` are also loaded as the aggregate's graph (``rp_load_as_graph``)."""
        return self._flag(cls, RpAnnotation.RP_LOAD_AS_GRAPH)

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
