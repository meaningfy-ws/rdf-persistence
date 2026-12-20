"""``Iris`` mints and matches the application's IRIs and never calls the application a tenant (PD-2, PD-3)."""

import re
from collections.abc import Callable, Iterator
from uuid import uuid4

import pytest
from rdflib import URIRef

from rdf_persistence.core.domain.exceptions import InvalidIri, NotFound
from rdf_persistence.iris.domain.layout import (
    APPLICATION_ID,
    APPLICATION_SUFFIX,
    application_database_name,
)
from rdf_persistence.iris.services.generated.rp_iris_services import (
    IdKind,
    IdSpec,
    IriPolicy,
    ServiceSettings,
)
from rdf_persistence.iris.services.iri_policy import effective_policy
from rdf_persistence.iris.services.iris import Iris

pytestmark = pytest.mark.spec("rp-iri-policy", "The application space has its own IRI")

BASE = "https://ex.org/"
APPLICATION = f"{BASE}app"
UUID_TAIL = "[0-9a-f]{8}-[0-9a-f]{4}-4[0-9a-f]{3}-[89ab][0-9a-f]{3}-[0-9a-f]{12}"
FLAT_POLICY = IriPolicy(
    tenant_template="{base}{tenant_id}", aggregate_template="{base}{tenant_id}/{type}/{id}"
)
POLICIES = {"default": None, "flat": FLAT_POLICY}
TYPES = {"root_types": frozenset({"template", "book"}), "owned_types": frozenset({"chapter"})}


def _settings(policy: IriPolicy | None = None) -> ServiceSettings:
    return ServiceSettings(
        base=BASE,
        prefix="lib",
        tenant_segment="tenants",
        creator_role="owner",
        roles_claim="roles",
        iri_policy=policy,
    )


def _iris(policy: IriPolicy | None = None, **more: object) -> Iris:
    return Iris(_settings(policy), **TYPES, **more)  # type: ignore[arg-type]


def _scripted(*ids: str) -> Callable[[IdSpec], str]:
    drawn: Iterator[str] = iter(ids)
    return lambda spec: next(drawn)


@pytest.fixture(params=list(POLICIES))
def iris(request: pytest.FixtureRequest) -> Iris:
    return _iris(POLICIES[request.param])


@pytest.fixture(params=list(POLICIES))
def flat_or_default(request: pytest.FixtureRequest) -> IriPolicy | None:
    return POLICIES[request.param]


@pytest.mark.spec(
    "rp-iri-policy", "The application space has its own IRI", "the default application IRI"
)
def test_tc15_default_policy_mints_under_the_application_iri() -> None:
    iris = _iris()
    assert iris.application == URIRef(APPLICATION), "the default application IRI is {base}app"
    minted = str(iris.mint_aggregate(iris.application, "template", "templates"))
    assert re.fullmatch(f"{re.escape(APPLICATION)}/templates/{UUID_TAIL}", minted), (
        f"the aggregate is under the application and ends in a UUID: {minted}"
    )


def test_tc16_flat_policy_mints_the_application_as_a_tenant_id() -> None:
    iris = _iris(FLAT_POLICY)
    minted = str(iris.mint_aggregate(iris.application, "template", "templates"))
    assert minted.startswith(f"{APPLICATION}/template/"), "the flat template writes app as the id"
    assert iris.meta(iris.application) == URIRef(f"{APPLICATION}/meta"), "meta follows the template"
    assert iris.registry(iris.application) == URIRef(f"{APPLICATION}/registry"), "so does registry"


def test_tc17_matching_accepts_the_application_and_refuses_a_tenant(iris: Iris) -> None:
    a, tenant = iris.application, iris.mint_tenant()
    x = iris.mint_aggregate(a, "template", "templates")
    part = iris.mint_part(a, x, "chapter")
    g = iris.mint_loaded_graph(a, x)
    assert str(part).startswith(str(x)), "a part is minted for the application aggregate"
    assert iris.is_aggregate(a, x), "an application aggregate is one of the application"
    assert iris.is_aggregate_graph(a, f"{x}/graph"), "its graph is one of the application"
    assert iris.is_loaded_graph(a, g, x), "its loaded graph is one of the application and root"
    assert iris.is_loaded_graph(None, g), "a loaded graph is recognised with no tenant given"
    assert not iris.is_aggregate(tenant, x), "an application aggregate is not a tenant's"
    assert not iris.is_loaded_graph(tenant, g), "an application loaded graph is not a tenant's"


def test_the_application_is_no_aggregate_of_itself_and_has_no_access_record() -> None:
    """D-6 a: the application has no root object and no access record to write.

    Default and flat policy are one class here (identical lines); flat stays covered by tc21.
    """
    iris = _iris()
    a = str(iris.application)
    assert not iris.is_aggregate(a, a), "A is no aggregate of A"
    assert not iris.is_aggregate(a, str(iris.access(a))), "access(A) is no aggregate of A"
    tenant = str(iris.mint_tenant())
    assert iris.is_aggregate(tenant, tenant), "a tenant's root is still an aggregate of it"
    assert iris.is_aggregate(tenant, str(iris.access(tenant))), "and so is its access record"


def test_tc18_a_tenant_aggregate_is_not_the_applications(iris: Iris) -> None:
    tenant = iris.mint_tenant()
    book = iris.mint_aggregate(tenant, "book", "books")
    assert iris.is_aggregate(tenant, book), "the book is the tenant's"
    assert not iris.is_aggregate(iris.application, book), "and not the application's"


@pytest.mark.spec(
    "rp-iri-policy", "The application space has its own IRI", "the application IRI is not a tenant"
)
@pytest.mark.parametrize(
    ("ask", "expected"),
    [
        (lambda i: i.tenant_id_of(i.application), InvalidIri),
        (lambda i: i.tenant(APPLICATION_ID), NotFound),
        (lambda i: i.resource_name(i.application), InvalidIri),
        (lambda i: i.tenant_of_access(i.access(i.application)), InvalidIri),
    ],
    ids=["tenant_id_of", "tenant", "resource_name", "tenant_of_access"],
)
def test_tc19_tc27_the_application_is_never_a_tenant(
    ask: Callable[[Iris], object], expected: type[Exception]
) -> None:
    # Default and flat policy are one class per method (identical lines); flat stays covered by tc21.
    with pytest.raises(expected):
        ask(_iris())


def test_tc20_no_tenant_is_drawn_as_app() -> None:
    wanted = str(uuid4())
    iris = _iris(id_source=_scripted(APPLICATION_ID, wanted))
    assert str(iris.mint_tenant()).endswith(wanted), "the reserved draw is replaced by the next"


def test_an_application_template_that_needs_a_deployment_slug_is_refused_without_one() -> None:
    """Error matrix: ``{deployment}`` with no ``deployment`` setting is an ``InvalidIri`` when ``Iris`` is built."""
    policy = IriPolicy(application_template="{base}{deployment}/app")
    with pytest.raises(InvalidIri, match="deployment"):
        _iris(policy)


@pytest.mark.spec(
    "rp-iri-policy", "The application space has its own IRI", "a colliding application IRI"
)
def test_tc21_flat_policy_starts_and_app_is_no_tenant() -> None:
    iris = _iris(FLAT_POLICY)
    with pytest.raises(InvalidIri):
        iris.tenant_id_of(APPLICATION)


@pytest.mark.spec(
    "rp-iri-policy", "The application space has its own IRI", "a colliding application IRI"
)
def test_tc22_an_application_iri_that_reads_as_a_tenant_is_refused() -> None:
    policy = FLAT_POLICY.model_copy(
        update={
            "tenant_id": IdSpec(kind=IdKind.RANDOM, length=7),
            "application_template": "{base}x7k2m9p",
        }
    )
    with pytest.raises(InvalidIri, match="reads as a tenant"):
        _iris(policy)


def test_tc23_an_application_iri_equal_to_its_meta_is_refused() -> None:
    with pytest.raises(InvalidIri, match="same IRI"):
        _iris(IriPolicy(meta_template="{base}{tenant_id}"))


@pytest.mark.parametrize(
    ("template", "message"),
    [
        ("{base}toolkit", "the toolkit's own IRI"),
        ("{base}toolkit/app", "the toolkit's own IRI"),
        ("app", "outside the base"),
        ("https://other.org/app", "outside the base"),
        ("{base}", "outside the base"),
        ("{base}toolkitapp", None),
        ("{base}application", None),
    ],
)
def test_tc24_the_application_iri_stays_under_the_base_and_off_the_toolkit(
    flat_or_default: IriPolicy | None, template: str, message: str | None
) -> None:
    policy = (flat_or_default or IriPolicy()).model_copy(update={"application_template": template})
    if message is None:
        assert _iris(policy).application, "a sibling of the toolkit's IRI is accepted"
    else:
        with pytest.raises(InvalidIri, match=message):
            _iris(policy)


# "Lib" stands for every invalid prefix (one class: the prefix pattern; test_service_model has more).
@pytest.mark.spec(
    "rp-tenancy", "The application keeps its own aggregates outside any tenant", confidence="medium"
)
@pytest.mark.parametrize(("prefix", "expected"), [("lib", "lib-app"), ("Lib", InvalidIri)])
def test_tc25_application_database_name(prefix: str, expected: str | type[Exception]) -> None:
    assert APPLICATION_SUFFIX == "-app", "the suffix is the one the design names"
    if isinstance(expected, str):
        assert application_database_name(prefix) == expected, "the prefix and the suffix"
    else:
        with pytest.raises(expected):
            application_database_name(prefix)


def test_tc26_the_effective_policy_holds_the_application_template() -> None:
    settings = _settings()
    unset = effective_policy(None, settings)
    assert unset == effective_policy(IriPolicy(application_template="{base}app"), settings), (
        "the default and its spelling are one policy"
    )
    assert unset.application_template == APPLICATION, "the base is written in"


# -- the graphs of a tenant stay apart from it, from each other and from its aggregates (PD-14d) -----

GRAPH_SLOTS = ["access", "meta", "registry", "provenance"]


@pytest.mark.spec("rp-iri-policy", "Policies are checked when settings are made")
@pytest.mark.parametrize("slot", GRAPH_SLOTS)
def test_a_graph_template_that_mints_the_tenant_itself_is_refused_naming_the_graph(
    slot: str,
) -> None:
    """Fails if a graph of the tenant is not checked against the tenant, or is named wrongly."""
    with pytest.raises(InvalidIri, match=f"the {slot} template mints the same IRI as the tenant"):
        _iris(IriPolicy(**{f"{slot}_template": "{tenant}"}))


@pytest.mark.spec("rp-iri-policy", "Policies are checked when settings are made")
def test_a_graph_template_that_mints_the_tenants_iri_for_a_tenant_only_is_refused() -> None:
    """Fails if the probe tenant is not checked (only the application is): for the application the
    template mints ``{base}tenants/app``, which is not the application."""
    with pytest.raises(InvalidIri, match="same IRI as the tenant"):
        _iris(IriPolicy(provenance_template="{base}tenants/{tenant_id}"))


@pytest.mark.spec(
    "rp-iri-policy", "Policies are checked when settings are made", "colliding graphs"
)
def test_a_graph_template_that_mints_another_graph_is_refused_naming_both() -> None:
    """Fails if the graphs minted so far are not remembered under their names."""
    with pytest.raises(InvalidIri, match="the registry template mints the same IRI as the meta"):
        _iris(IriPolicy(registry_template="{tenant}/meta"))


@pytest.mark.spec("rp-iri-policy", "Policies are checked when settings are made")
def test_a_graph_template_that_reads_as_an_aggregate_of_the_tenant_is_refused() -> None:
    """Fails if a graph IRI is not matched against the aggregate pattern and its tenant."""
    with pytest.raises(
        InvalidIri, match="the meta template mints an IRI that reads as an aggregate"
    ):
        _iris(IriPolicy(meta_template="{tenant}/meta/{tenant_id}"))


@pytest.mark.spec("rp-iri-policy", "Policies are checked when settings are made")
def test_a_graph_template_that_reads_as_an_aggregate_of_another_tenant_is_accepted() -> None:
    """Fails if any aggregate-shaped graph IRI is refused, whoever the aggregate belongs to."""
    iris = _iris(IriPolicy(meta_template="{tenant}/a/b/{tenant_id}"))
    tenant = iris.mint_tenant()
    tenant_id = str(tenant).rsplit("/", 1)[1]
    assert iris.meta(tenant) == URIRef(f"{tenant}/a/b/{tenant_id}"), (
        "the policy is accepted and mints"
    )
