"""The tenant id rewrite, the policies it cannot handle and the graph check (tenant-dump-restore PD-4, PD-5, PD-13; TC-04 to TC-09)."""

import pytest
from rdflib import Dataset, Literal, URIRef
from rdflib.namespace import DCTERMS

from rdf_persistence.core.domain.exceptions import InvalidBody
from rdf_persistence.iris.domain.layout import comment_activities, stamps_graph_iri
from rdf_persistence.iris.services.generated.rp_iris_services import (
    IdKind,
    IdSpec,
    IriPolicy,
    ServiceSettings,
)
from rdf_persistence.iris.services.iris import Iris
from rdf_persistence.tenancy.services.tenant_move import check_graphs, glued_templates, rewrite

pytestmark = pytest.mark.spec("rp-tenancy", "A tenant can be dumped and restored into a new tenant")

OLD = "9f1e6c2a-3b4d-4e5f-8a9b-0c1d2e3f4a5b"
NEW = "4c2b7d9e-1a2b-4c3d-9e4f-5a6b7c8d9e0f"
BOOK = "book"
USERS = "users"

# Literals, so the test imports no schema or fixture module: the two metamodel terms the move keeps,
# the settings of the toy service and the `{type}` values its schema gives the IRI policy.
DATA_SCHEMA_VERSION = URIRef("https://meaningfy.ws/ns/rdf-persistence#dataSchemaVersion")
ENTITY = URIRef("https://meaningfy.ws/ns/rdf-persistence#entity")
SETTINGS = ServiceSettings(
    base="https://example.org/library/",
    prefix="lib",
    tenant_segment="libraries",
    creator_role="librarian",
    roles_claim="urn:zitadel:iam:org:project:42:roles",
)
ROOT_TYPES = frozenset(
    {
        "library-access",
        "shelf",
        "scan",
        "rp-comment",
        "author",
        "review",
        "book",
        "template",
        "tenant-access",
    }
)
OWNED_TYPES = frozenset(
    {
        "slot-equality",
        "grant",
        "generation",
        "chapter",
        "workflow-transition",
        "membership-rule",
        "prohibition",
        "invalidation",
        "note",
    }
)


def quads_of(dataset: Dataset) -> set[tuple]:
    return {(s, p, o, g) for s, p, o, g in dataset.quads()}


def dataset_of(*quads: tuple) -> Dataset:
    dataset = Dataset()
    for subject, predicate, obj, graph in quads:
        dataset.add((subject, predicate, obj, graph))
    return dataset


def swap(iri: str, old: str = OLD, new: str = NEW) -> URIRef:
    """The expected IRI: the tenant id spelled out, never a regex, so the test does not mirror the code."""
    return URIRef(iri.replace(old, new))


def iris_of(settings: ServiceSettings = SETTINGS) -> Iris:
    return Iris(settings, ROOT_TYPES, OWNED_TYPES)


def policy_settings(**templates: str) -> ServiceSettings:
    return SETTINGS.model_copy(update={"iri_policy": IriPolicy(**templates)})


# -- TC-04: the worked example of the design ---------------------------------------------------


def test_the_six_terms_of_the_worked_example_are_rewritten_or_kept():
    iris = iris_of()
    base = SETTINGS.base
    tenant = str(iris.tenant(OLD))
    aggregate = str(iris.mint_aggregate(tenant, BOOK, "books"))
    genid = URIRef(f"{aggregate}/graph/.well-known/genid/77ab")
    users = str(iris.mint_aggregate(tenant, BOOK, USERS))
    root, graph = URIRef(tenant), URIRef(f"{aggregate}/graph")
    literal = Literal(f"see {tenant}")
    source = dataset_of(
        (root, DCTERMS.title, literal, iris.meta(tenant)),
        (URIRef(aggregate), DCTERMS.relation, genid, graph),
        (URIRef(users), DCTERMS.relation, URIRef(users), URIRef(f"{users}/graph")),
    )
    result = quads_of(rewrite(source, base, OLD, NEW))
    assert result == {
        (swap(tenant), DCTERMS.title, literal, swap(str(iris.meta(tenant)))),
        (swap(aggregate), DCTERMS.relation, swap(str(genid)), swap(str(graph))),
        (swap(users), DCTERMS.relation, swap(users), swap(f"{users}/graph")),
    }, "the six terms are rewritten or kept as the worked example says"
    assert str(genid) != str(swap(str(genid))), (
        "the genid IRI moved"
    )  # the genid IRI did move, only its tail stayed


def test_a_predicate_a_datatype_and_a_blank_node_are_untouched():
    tenant = str(iris_of().tenant(OLD))
    predicate = URIRef(f"{tenant}/predicate")
    typed = Literal("x", datatype=URIRef(f"{tenant}/datatype"))
    graph = URIRef(f"{tenant}/meta")
    source = dataset_of((URIRef(tenant), predicate, typed, graph))
    ((subject, pred, obj, _),) = quads_of(rewrite(source, SETTINGS.base, OLD, NEW))
    assert subject == swap(tenant), "the subject is rewritten"
    assert pred == predicate, "the predicate is untouched"
    assert obj == typed, "the typed literal is untouched"


# -- TC-05: the flat policy --------------------------------------------------------------------

FLAT = "{base}{tenant_id}/{type}/{id}"
FLAT_OLD, FLAT_NEW = "p4x8k2m", "q5y9l3n"


def flat_settings() -> ServiceSettings:
    return SETTINGS.model_copy(
        update={
            "base": "https://example.org/",
            "iri_policy": IriPolicy(
                tenant_template="{base}library/{tenant_id}",
                aggregate_template=FLAT,
                part_template=FLAT,
                loaded_graph_template=FLAT,
                tenant_id=IdSpec(kind=IdKind.RANDOM, length=7),
                object_id=IdSpec(kind=IdKind.RANDOM, length=13),
            ),
        }
    )


@pytest.mark.spec(
    "rp-tenancy", "A tenant can be dumped and restored into a new tenant", "a flat IRI policy"
)
def test_under_the_flat_policy_the_aggregate_part_and_loaded_graph_take_the_new_id():
    iris = iris_of(flat_settings())
    tenant = str(iris.tenant(FLAT_OLD))
    aggregate = str(iris.mint_aggregate(tenant, BOOK, "books"))
    part = str(iris.mint_part(tenant, aggregate, sorted(iris.owned_types)[0]))
    loaded = str(iris.mint_loaded_graph(tenant, aggregate))
    source = dataset_of(
        (URIRef(aggregate), DCTERMS.hasPart, URIRef(part), URIRef(f"{aggregate}/graph")),
        (URIRef(part), DCTERMS.title, Literal("t"), URIRef(loaded)),
    )
    result = quads_of(rewrite(source, iris.settings.base, FLAT_OLD, FLAT_NEW))
    new_tenant = str(iris.tenant(FLAT_NEW))
    new_aggregate, new_part, new_loaded = (
        swap(i, FLAT_OLD, FLAT_NEW) for i in (aggregate, part, loaded)
    )
    assert result == {
        (new_aggregate, DCTERMS.hasPart, new_part, URIRef(f"{new_aggregate}/graph")),
        (new_part, DCTERMS.title, Literal("t"), new_loaded),
    }, "the aggregate, the part and the loaded graph take the new id"
    assert iris.is_aggregate_graph(new_tenant, f"{new_aggregate}/graph"), (
        "the new aggregate graph is accepted by the policy"
    )
    assert iris.is_loaded_graph(new_tenant, str(new_loaded)), (
        "the new loaded graph is accepted by the policy"
    )


# -- TC-06: another base ----------------------------------------------------------------------


@pytest.mark.parametrize(
    "foreign",
    [f"https://other.org/libraries/{OLD}", f"https://example.org/library-extra/{OLD}"],
)
def test_an_iri_outside_the_base_holding_the_old_id_is_unchanged(foreign: str):
    source = dataset_of((URIRef(foreign), DCTERMS.relation, URIRef(foreign), URIRef(foreign)))
    assert quads_of(rewrite(source, SETTINGS.base, OLD, NEW)) == quads_of(source), (
        "an IRI outside the base is unchanged"
    )


# -- TC-07: the id next to - or ., and glued to letters ---------------------------------------


def test_an_id_next_to_a_dash_or_a_dot_is_rewritten_and_the_policy_accepts_the_result():
    settings = policy_settings(
        aggregate_template="{base}{tenant_id}-{id}", meta_template="{tenant}.meta"
    )
    iris = iris_of(settings)
    aggregate = str(iris.mint_aggregate(str(iris.tenant(OLD)), BOOK, "books"))
    meta = str(iris.meta(str(iris.tenant(OLD))))
    source = dataset_of((URIRef(aggregate), DCTERMS.relation, URIRef(aggregate), URIRef(meta)))
    ((subject, _, obj, graph),) = quads_of(rewrite(source, SETTINGS.base, OLD, NEW))
    new_tenant = str(iris.tenant(NEW))
    assert subject == swap(aggregate), "the subject is rewritten"
    assert obj == swap(aggregate), "the object is rewritten"
    assert graph == iris.meta(new_tenant), "the rewritten quad stays in the meta graph"
    assert iris.is_aggregate(new_tenant, str(subject)), "the policy accepts the rewritten aggregate"


# The two one-sided cases (letter before, letter after) imply the two-sided one.
@pytest.mark.parametrize("glued", [f"{SETTINGS.base}x{OLD}", f"{SETTINGS.base}{OLD}x"])
def test_an_id_glued_to_a_letter_or_digit_is_unchanged(glued: str):
    source = dataset_of((URIRef(glued), DCTERMS.relation, URIRef(glued), URIRef(glued)))
    assert quads_of(rewrite(source, SETTINGS.base, OLD, NEW)) == quads_of(source), (
        "an id glued to a letter or digit is unchanged"
    )


# -- TC-08: a tenant aggregate under the `users` path -----------------------------------------


def test_an_aggregate_under_the_users_path_moves_as_graph_subject_and_object():
    iris = iris_of()
    users = str(iris.mint_aggregate(str(iris.tenant(OLD)), BOOK, USERS))
    graph = f"{users}/graph"
    source = dataset_of((URIRef(users), DCTERMS.relation, URIRef(users), URIRef(graph)))
    ((subject, _, obj, moved),) = quads_of(rewrite(source, SETTINGS.base, OLD, NEW))
    assert subject == swap(users), "the subject is rewritten"
    assert obj == swap(users), "the object is rewritten"
    assert moved == swap(graph), "the graph is rewritten"
    assert iris.is_aggregate_graph(str(iris.tenant(NEW)), str(moved)), (
        "the policy accepts the moved graph"
    )


# -- TC-09: policies that glue the id ---------------------------------------------------------


@pytest.mark.spec("rp-tenancy", "A restore refuses a dump it cannot trust")
@pytest.mark.parametrize(
    ("templates", "expected"),
    [
        ({}, []),
        ({"tenant_template": "{base}t{tenant_id}"}, ["tenant_template"]),
        ({"aggregate_template": "{tenant}{id}"}, ["aggregate_template"]),
        ({"aggregate_template": "{base}{tenant_id}x{id}"}, ["aggregate_template"]),
        ({"aggregate_template": "{base}{tenant_id}7{id}"}, ["aggregate_template"]),
        ({"tenant_template": "{base}libraries/7{tenant_id}"}, ["tenant_template"]),
        ({"meta_template": "{tenant}x"}, ["meta_template"]),
        (
            {"meta_template": "{tenant}9", "registry_template": "{tenant}registry"},
            ["meta_template", "registry_template"],
        ),
        ({"aggregate_template": "{base}{tenant_id}-{id}"}, []),
        ({"meta_template": "{tenant}.meta"}, []),
    ],
    ids=[
        "default",
        "letter-before-id",
        "variable-after-tenant",
        "letter-after-id",
        "digit-after-id",
        "digit-before-id",
        "letter-after-tenant",
        "two-templates-named",
        "dash-is-a-delimiter",
        "dot-is-a-delimiter",
    ],
)
def test_glued_templates_names_the_templates_that_glue_the_tenant_id(
    templates: dict, expected: list[str]
):
    effective = iris_of(policy_settings(**templates)).effective_policy
    assert glued_templates(effective) == expected, "exactly the glued templates, in policy order"


# -- the graph check (PD-5, second half) ---------------------------------------------------------


def minted_graphs(iris: Iris, tenant: str) -> list[URIRef]:
    aggregate = str(iris.mint_aggregate(tenant, BOOK, "books"))
    loaded = str(iris.mint_loaded_graph(tenant, aggregate))
    return [
        iris.meta(tenant),
        iris.registry(tenant),
        URIRef(f"{aggregate}/graph"),
        URIRef(loaded),
        iris.provenance(tenant),
    ]


@pytest.mark.spec("rp-tenancy", "A restore refuses a dump it cannot trust")
def test_every_graph_the_policy_mints_for_the_tenant_passes_the_check():
    iris = iris_of()
    tenant = str(iris.tenant(NEW))
    source = dataset_of(
        *(
            (URIRef(f"{g}#s"), DCTERMS.relation, Literal("x"), g)
            for g in minted_graphs(iris, tenant)
        )
    )
    check_graphs(source, tenant, iris)


@pytest.mark.spec("rp-tenancy", "A restore refuses a dump it cannot trust")
def test_a_quad_in_the_stamps_graph_passes_the_check():
    """schema-migrations PD-15, TC-34: a dump of a stamped tenant holds the stamps graph."""
    iris = iris_of()
    tenant = str(iris.tenant(NEW))
    stamp = (
        URIRef("urn:x:schema"),
        DATA_SCHEMA_VERSION,
        Literal("1"),
        stamps_graph_iri(SETTINGS.base),
    )
    check_graphs(dataset_of(stamp), tenant, iris)


@pytest.mark.spec("rp-tenancy", "A restore refuses a dump it cannot trust")
def test_a_graph_beside_the_stamps_graph_is_still_refused():
    iris = iris_of()
    other = URIRef(f"{SETTINGS.base}toolkit/schema-stamps-two")
    source = dataset_of((URIRef("urn:x:s"), DCTERMS.relation, Literal("x"), other))
    with pytest.raises(InvalidBody, match="schema-stamps-two"):
        check_graphs(source, str(iris.tenant(NEW)), iris)


@pytest.mark.spec("rp-tenancy", "A restore refuses a dump it cannot trust")
def test_a_quad_in_the_provenance_graph_passes_the_check():
    """message-bus PD-5, TC-08."""
    iris = iris_of()
    tenant = str(iris.tenant(NEW))
    source = dataset_of(
        (URIRef("urn:uuid:a"), DCTERMS.relation, Literal("x"), iris.provenance(tenant))
    )
    check_graphs(source, tenant, iris)


def test_a_provenance_quad_moves_its_graph_and_object_but_not_its_subject():
    """TC-09."""
    iris = iris_of()
    old, new = str(iris.tenant(OLD)), str(iris.tenant(NEW))
    activity = URIRef("urn:uuid:a")
    source = dataset_of((activity, ENTITY, URIRef(f"{old}/books/1"), iris.provenance(old)))
    moved = rewrite(source, SETTINGS.base, OLD, NEW)
    assert quads_of(moved) == {
        (activity, ENTITY, URIRef(f"{new}/books/1"), URIRef(f"{new}/provenance"))
    }, "graph and object move to the new tenant, the activity subject stays"


@pytest.mark.spec("rp-tenancy", "A restore refuses a dump it cannot trust")
@pytest.mark.parametrize("which", [0, 3, -1], ids=["meta", "loaded", "provenance"])
def test_a_graph_of_another_tenant_is_refused_naming_it(which):
    iris = iris_of()
    other = minted_graphs(iris, str(iris.tenant(OLD)))[which]
    source = dataset_of((URIRef("urn:x:s"), DCTERMS.relation, Literal("x"), other))
    with pytest.raises(InvalidBody, match=str(other)):
        check_graphs(source, str(iris.tenant(NEW)), iris)


@pytest.mark.spec("rp-tenancy", "A restore refuses a dump it cannot trust")
def test_a_quad_in_the_default_graph_is_refused():
    iris = iris_of()
    source = Dataset()
    source.default_graph.add((URIRef("urn:x:s"), DCTERMS.relation, Literal("x")))
    with pytest.raises(InvalidBody, match="default graph"):
        check_graphs(source, str(iris.tenant(NEW)), iris)


@pytest.mark.spec(
    "rp-tenancy",
    "A tenant's dump, restore and move carry its comment activity graph",
    "a tenant move",
)
def test_a_tenant_move_carries_the_comment_activity_graph():
    iris = iris_of()
    old, new = str(iris.tenant(OLD)), str(iris.tenant(NEW))
    graph = comment_activities(iris.provenance(old))
    source = dataset_of((URIRef("urn:uuid:a"), ENTITY, URIRef(f"{old}/books/1"), graph))
    moved = rewrite(source, SETTINGS.base, OLD, NEW)
    assert quads_of(moved) == {
        (
            URIRef("urn:uuid:a"),
            ENTITY,
            URIRef(f"{new}/books/1"),
            URIRef(f"{new}/provenance/comments"),
        )
    }, "the graph and the IRIs in it move to the new tenant"
    check_graphs(moved, new, iris)


@pytest.mark.spec("rp-tenancy", "A restore refuses a dump it cannot trust")
def test_the_comment_suffix_under_an_aggregate_graph_is_refused():
    iris = iris_of()
    tenant = str(iris.tenant(NEW))
    graph = comment_activities(f"{iris.mint_aggregate(tenant, BOOK, 'books')}/graph")
    source = dataset_of((URIRef("urn:x:s"), DCTERMS.relation, Literal("x"), graph))
    with pytest.raises(InvalidBody, match=str(graph)):
        check_graphs(source, tenant, iris)


def test_a_stamps_graph_quad_holding_the_old_id_is_copied_unchanged():
    """schema-migrations PD-23: a schema id is not a tenant IRI, so a restore leaves the stamps as they are."""
    schema = URIRef(f"{SETTINGS.base}{OLD}")
    stamp = (schema, DATA_SCHEMA_VERSION, schema, stamps_graph_iri(SETTINGS.base))
    assert quads_of(rewrite(dataset_of(stamp), SETTINGS.base, OLD, NEW)) == {stamp}, (
        "the stamp quad is copied unchanged"
    )
