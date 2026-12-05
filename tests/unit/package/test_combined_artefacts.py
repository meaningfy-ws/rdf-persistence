"""The combined RDF artefacts stay one set in ``core`` (domain-model-per-theme TC-03, RISK-2).

The domain classes generate into five theme packages, but the shapes, the JSON-LD context, the frames and
the migration lock stay one combined set, built from every domain module into ``core`` (DEC-2). The
frame copies in ``tests/fixtures/v0_6_0/`` are the files of the ``v0.6.0`` tag, taken before the move; no
frame is added or lost. The shapes, context and lock are no longer pinned byte for byte to 0.6.0: the
model changed on purpose (collection-has-part, PD-10). The content is proved by ``make check-generated``
(committed artefacts equal a regeneration) and by the model-shape snapshot. No git call at test time.
"""

from pathlib import Path

import pytest

pytestmark = pytest.mark.spec(
    "rp-generation", "Each domain module is generated in its theme", "the combined shapes"
)

ROOT = Path(__file__).resolve().parents[3]
FIXTURES = ROOT / "tests" / "fixtures" / "v0_6_0"
GENERATED = ROOT / "rdf_persistence" / "core" / "domain" / "generated"
LOCK = ROOT / "rdf_persistence" / "model" / "migrations" / "schema.lock.json"


@pytest.mark.spec(
    "rp-generation",
    "Each domain module is generated in its theme",
    "the combined shapes",
    confidence="medium",
)
def test_the_combined_set_holds_the_four_artefact_kinds_in_core():
    assert (GENERATED / "shapes.ttl").is_file(), "the combined shapes stay in core"
    assert (GENERATED / "context.jsonld").is_file(), "the combined JSON-LD context stays in core"
    assert any(GENERATED.glob("*.frame.jsonld")), "no frame in core"
    assert LOCK.is_file(), "the toolkit's migration lock stays beside the metamodel"


# The Assignment activity class, added on purpose (workflow-assignees D-1); the PrefixDeclaration
# aggregate of the tenant's prefix registry (tenant-prefix-registry D-1).
ADDED_ON_PURPOSE = {"Assignment.frame.jsonld", "PrefixDeclaration.frame.jsonld"}


def test_no_frame_is_added_or_lost():
    fixtures = {f.name for f in FIXTURES.glob("*.frame.jsonld")} | ADDED_ON_PURPOSE
    generated = {f.name for f in GENERATED.glob("*.frame.jsonld")}

    assert generated == fixtures, f"frames differ: {sorted(generated ^ fixtures)}"
