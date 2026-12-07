"""What the guard's filtered-read tests share: the toy schema's slot policy file and the predicates they look for."""

from pathlib import Path

from rdflib import URIRef

from rdf_persistence.access.services.policy_file import load_policy
from rdf_persistence.schema.services.schema import load_schema
from tests.toy import TOY_SCHEMA

FIXTURES = Path(__file__).parents[2] / "fixtures" / "library"
PUBLISHED = URIRef("http://purl.org/dc/terms/issued")
NOTES = URIRef("https://example.org/ns/library#note")

VIEW = load_schema(TOY_SCHEMA)
DOCUMENT = load_policy(FIXTURES / "library.slots.policy.yaml")
