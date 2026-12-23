"""What the OpenAPI document says about the file routes of a class with the ``StoredFile`` mixin (split-the-api-kit D-7, D-9).

The upload and the replacement take a ``multipart/form-data`` body of a ``file`` part (bytes) and a
``document`` part (the JSON of the class's other slots); the content is the stored bytes, whatever
their media type. Each operation names its refusals as the error matrix gives them.
"""

from collections.abc import Iterable
from http import HTTPStatus

from fastapi.openapi.models import Encoding, Header, MediaType, RequestBody, Schema
from linkml_runtime.linkml_model.meta import ClassDefinition
from linkml_runtime.utils.schemaview import SchemaView

from rdf_persistence.api.entrypoints import problem_kinds
from rdf_persistence.api.entrypoints import route_doc_constants as notes
from rdf_persistence.api.entrypoints.create_body import create_body
from rdf_persistence.api.entrypoints.need import Need
from rdf_persistence.api.entrypoints.responses import CONTENT_DISPOSITION
from rdf_persistence.api.entrypoints.route_doc_constants import (
    AUTHENTICATED,
    BODY,
    IN_A_TENANT,
    WRITES,
)
from rdf_persistence.api.entrypoints.route_docs import (
    EXPECTED_VERSION,
    RouteDocs,
    body,
    document_media,
    ref,
    route_options,
    success,
)
from rdf_persistence.api.services.multipart_upload import DOCUMENT, FILE, MULTIPART, OCTET_STREAM
from rdf_persistence.core.domain.media import JSON
from rdf_persistence.schema.services.schema_annotations import refuses_deletion
from rdf_persistence.schema.services.schema_families import family_kinds

NOSNIFF = "X-Content-Type-Options"
UPLOAD_NOTE = (
    "The body holds a `file` part and a `document` part, the JSON of the class's other slots. "
    "The service sets the file's name, media type, size, digest, upload time and uploader."
)
CHANGE_NOTE = (
    "The body is the document, as an upload's `document` part holds it. The file's bytes and the "
    "values the service set stay as they are."
)


def _multipart_body(schema: Schema) -> RequestBody:
    """The required request body of an upload: the ``file`` bytes and the ``document`` JSON."""
    parts = Schema(
        type="object",
        properties={FILE: Schema(type="string", format="binary"), DOCUMENT: schema},
        required=[FILE, DOCUMENT],
    )
    encoding = {DOCUMENT: Encoding(contentType=JSON), FILE: Encoding(contentType=OCTET_STREAM)}
    return RequestBody(
        required=True,
        description=UPLOAD_NOTE,
        content={MULTIPART: MediaType(schema=parts, encoding=encoding)},
    )


class FileOpenApi:
    """What the document says about the file routes of the class ``cls`` served at ``rp_path``."""

    def __init__(
        self, view: SchemaView, cls: ClassDefinition, rp_path: str, write_set: Iterable[str]
    ) -> None:
        self._view, self._cls, self._tag = view, cls, rp_path
        kinds = family_kinds(view, cls)
        self._schema = (
            ref(cls.name) if len(kinds) == 1 else Schema(anyOf=[ref(k.name) for k in kinds])
        )
        document = create_body(view, cls, kinds, set(write_set))
        self._body = _multipart_body(document)
        self._document = body(document)

    def upload(self, need: Need) -> RouteDocs:
        """``POST …/{rp_path}``: create a file aggregate from a multipart body."""
        created = success(document_media(self._schema), versioned=True, located=True)
        return route_options(
            f"Upload a {self._cls.name}",
            self._tag,
            (HTTPStatus.CREATED, created),
            (
                *AUTHENTICATED,
                *IN_A_TENANT,
                problem_kinds.KEY_CONFLICT,
                problem_kinds.NOT_ACCEPTABLE,
                *BODY,
            ),
            need=need,
            request=self._body,
            description=notes.UPLOAD_DESCRIPTION,
        )

    def content(self, need: Need) -> RouteDocs:
        """``GET …/{aggregate_id}/content``: the file's bytes, as stored."""
        answer = success(
            {"*/*": MediaType(schema=Schema(type="string", format="binary"))},
            versioned=True,
            description="The stored bytes, with the stored media type",
        )
        answer.headers = {
            **(answer.headers or {}),
            NOSNIFF: Header(schema=Schema(type="string", enum=["nosniff"])),
            CONTENT_DISPOSITION: Header(
                description="`attachment`, naming the file as RFC 6266 and RFC 8187 do",
                schema=Schema(type="string"),
            ),
        }
        return route_options(
            f"The content of a {self._cls.name}",
            self._tag,
            (HTTPStatus.OK, answer),
            (*AUTHENTICATED, *IN_A_TENANT),
            need=need,
            description=notes.CONTENT_DESCRIPTION,
        )

    def replace(self, need: Need) -> RouteDocs:
        """``PUT …/{aggregate_id}/content``: replace the file and the document."""
        kinds = (
            *WRITES,
            problem_kinds.KEY_CONFLICT,
            problem_kinds.NOT_ACCEPTABLE,
            *BODY,
            problem_kinds.PRECONDITION_REQUIRED,
        )
        return route_options(
            f"Replace the content of a {self._cls.name}",
            self._tag,
            (HTTPStatus.OK, success(document_media(self._schema), versioned=True)),
            kinds,
            need=need,
            parameters=[EXPECTED_VERSION],
            request=self._body,
            description=notes.CONTENT_REPLACE,
        )

    def change(self, need: Need) -> RouteDocs:
        """``PUT …/{aggregate_id}``: change the document, keeping the file's bytes."""
        kinds = (
            *WRITES,
            problem_kinds.KEY_CONFLICT,
            problem_kinds.NOT_ACCEPTABLE,
            *BODY,
            problem_kinds.PRECONDITION_REQUIRED,
        )
        return route_options(
            f"Change the document of a {self._cls.name}",
            self._tag,
            (HTTPStatus.OK, success(document_media(self._schema), versioned=True)),
            kinds,
            need=need,
            parameters=[EXPECTED_VERSION],
            request=self._document,
            description=CHANGE_NOTE,
        )

    def remove(self, need: Need) -> RouteDocs:
        """``DELETE …/{aggregate_id}``: remove the aggregate and the blobs only it names."""
        kinds = [*WRITES, problem_kinds.PRECONDITION_REQUIRED]
        if refuses_deletion(self._view, self._cls.name):
            kinds.append(problem_kinds.IN_USE)
        return route_options(
            f"Delete a {self._cls.name}",
            self._tag,
            (HTTPStatus.NO_CONTENT, success(description="Deleted")),
            kinds,
            need=need,
            parameters=[EXPECTED_VERSION],
            description=notes.FILE_REMOVE,
        )
