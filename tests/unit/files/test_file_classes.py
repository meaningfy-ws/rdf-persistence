"""``FileClasses.limit_of``: the byte limit of a file class is its nearest ``rp_max_file_bytes``, capped by the setting (file-routes-per-class D-2)."""

import pytest
from linkml_runtime.utils.schemaview import SchemaView

from rdf_persistence.files.services.file_classes import FileClasses, media_type_of
from tests.toy import SETTINGS

REQUIREMENT = "A file class sets its own byte limit"
MIB = 1024 * 1024
SCHEMA = """
id: https://example.org/files
name: files
classes:
  Plain:
    description: No tag anywhere.
  Parent:
    description: Carries a limit.
    annotations:
      rp_max_file_bytes: 1000
  Child:
    description: No tag of its own.
    is_a: Parent
  Small:
    description: A small limit.
    annotations:
      rp_max_file_bytes: 65536
  Huge:
    description: A limit above the setting.
    annotations:
      rp_max_file_bytes: 67108864
"""


def limit_of(name: str) -> int:
    view = SchemaView(SCHEMA)
    classes = FileClasses(view, SETTINGS.model_copy(update={"max_file_bytes": 32 * MIB}))
    return classes.limit_of(view.get_class(name))


@pytest.mark.spec("rp-file-store", REQUIREMENT, "a per-class limit")
def test_tc_1_3a_a_class_limit_below_the_setting_is_the_limit() -> None:
    assert limit_of("Small") == 65536, "the class's own limit"


@pytest.mark.spec("rp-file-store", REQUIREMENT, "a class limit above the setting")
def test_tc_1_3b_a_class_limit_above_the_setting_is_capped_by_it() -> None:
    assert limit_of("Huge") == 32 * MIB, "the setting is the memory cap"


@pytest.mark.spec("rp-file-store", REQUIREMENT, "a per-class limit")
def test_tc_1_3c_a_class_without_a_tag_takes_its_is_a_parent_limit() -> None:
    assert limit_of("Child") == 1000, "the nearest tag up the is_a chain"


@pytest.mark.spec("rp-file-store", REQUIREMENT, "no annotation keeps today's limit")
def test_tc_1_3d_a_class_with_no_tag_anywhere_takes_the_setting() -> None:
    assert limit_of("Plain") == 32 * MIB, "the setting"


EXTENSION = "A file class takes the media type from the extension"


@pytest.mark.spec("rp-file-store", EXTENSION, "the extension wins over the client's type")
@pytest.mark.parametrize(
    ("name", "media_type"),
    [
        ("a.ttl", "text/turtle"),
        ("A.TTL", "text/turtle"),
        ("a.nt", "application/n-triples"),
        ("a.rdf", "application/rdf+xml"),
        ("a.owl", "application/rdf+xml"),
        ("a.jsonld", "application/ld+json"),
        ("a.csv", "text/csv"),
        ("a.json", "application/json"),
        ("a.xml", "text/xml"),
    ],
)
def test_tc_2_2a_b_a_name_takes_the_media_type_of_its_last_suffix(
    name: str, media_type: str
) -> None:
    assert media_type_of(name) == media_type, f"the table's type of {name}"


@pytest.mark.spec("rp-file-store", EXTENSION, "a SPARQL query file")
@pytest.mark.parametrize(
    ("name", "media_type"),
    [
        ("a.rq", "application/sparql-query"),
        ("A.RQ", "application/sparql-query"),
        ("a.sparql", "application/sparql-query"),
        ("a.ru", "application/sparql-update"),
    ],
)
def test_a_sparql_name_takes_the_registered_media_type(name: str, media_type: str) -> None:
    assert media_type_of(name) == media_type, f"the table's type of {name}"


@pytest.mark.spec("rp-file-store", EXTENSION, "an unknown extension")
@pytest.mark.parametrize("name", ["a", None, "a.zzz"], ids=["no-suffix", "no-name", "unknown"])
def test_tc_2_2c_no_name_no_suffix_or_an_unknown_one_is_an_octet_stream(name: str | None) -> None:
    assert media_type_of(name) == "application/octet-stream", f"the fallback for {name!r}"
