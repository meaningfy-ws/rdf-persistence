"""The term bundles of the query templates (technical-models PD-5).

The fixed vocabulary is set in ``vocabulary``, once; a factory here takes the varying fields as
keywords. None spreads ``model_dump()``, which would turn each ``SparqlTerm`` into a ``str``.
"""

from collections.abc import Iterable

from rdflib import Literal, URIRef

from rdf_persistence.core.domain.generated.rp_core import RegistryKind
from rdf_persistence.core.domain.sparql import SparqlTerm, term, term_list
from rdf_persistence.schema.services.generated.templates.rp_schema_templates import (
    KeyBranchTerms,
    KeyHeldTerms,
    ListingTerms,
    OwnerTerms,
    RegistryTerms,
    StampGuardTerms,
)
from rdf_persistence.schema.services.vocabulary import (
    DATA_SCHEMA_VERSION,
    LISTED_IN,
    REGISTRY_KIND,
    REGISTRY_KIND_IRIS,
    REGISTRY_OWNED_BY,
    TOTAL,
)


def registry_terms(registry: URIRef) -> RegistryTerms:
    """The registry graph and the two predicates of its entries."""
    return RegistryTerms(
        registry=term(registry), p_kind=term(REGISTRY_KIND), p_owned_by=term(REGISTRY_OWNED_BY)
    )


def key_held_terms(
    registry: URIRef, *, values: SparqlTerm, excluded: Iterable[URIRef]
) -> KeyHeldTerms:
    """The terms of the pattern that holds while another aggregate has the claimed ``values``."""
    return KeyHeldTerms(
        registry=term(registry),
        p_kind=term(REGISTRY_KIND),
        p_owned_by=term(REGISTRY_OWNED_BY),
        aggregate=term(REGISTRY_KIND_IRIS[RegistryKind.AGGREGATE]),
        values=values,
        excluded=term_list(excluded),
    )


def key_branch_terms(
    registry: URIRef, *, values: SparqlTerm, excluded: Iterable[URIRef], index: SparqlTerm
) -> KeyBranchTerms:
    """The terms of one branch of the diagnosis: ``key_held_terms`` and the claim's ``index``."""
    return KeyBranchTerms(
        registry=term(registry),
        p_kind=term(REGISTRY_KIND),
        p_owned_by=term(REGISTRY_OWNED_BY),
        aggregate=term(REGISTRY_KIND_IRIS[RegistryKind.AGGREGATE]),
        values=values,
        excluded=term_list(excluded),
        index=index,
    )


def owner_terms(root: URIRef) -> OwnerTerms:
    """The terms of the operations that drop what ``root`` owns."""
    return OwnerTerms(
        root=term(root),
        p_owned_by=term(REGISTRY_OWNED_BY),
        p_kind=term(REGISTRY_KIND),
        loaded=term(REGISTRY_KIND_IRIS[RegistryKind.LOADED_GRAPH]),
    )


def listing_terms(  # noqa: PLR0913 -- one keyword per varying field of the listing
    registry: URIRef,
    *,
    target: URIRef,
    patterns: SparqlTerm,
    hidden: SparqlTerm,
    order: SparqlTerm,
    limit: SparqlTerm,
    offset: SparqlTerm,
    sort_value: SparqlTerm | None = None,
) -> ListingTerms:
    """The terms of the listing query; ``sort_value`` is the pattern that binds the sort value, none for the IRI."""
    return ListingTerms(
        registry=term(registry),
        p_kind=term(REGISTRY_KIND),
        p_owned_by=term(REGISTRY_OWNED_BY),
        aggregate=term(REGISTRY_KIND_IRIS[RegistryKind.AGGREGATE]),
        target=term(target),
        patterns=patterns,
        hidden=hidden,
        p_listed_in=term(LISTED_IN),
        p_total=term(TOTAL),
        sort_value=sort_value,
        order=order,
        limit=limit,
        offset=offset,
    )


def stamp_guard_terms(stamps: URIRef, *, schema_id: URIRef, from_version: str) -> StampGuardTerms:
    """The terms that make a migration operation match only the stamp of ``from_version``."""
    return StampGuardTerms(
        stamps=term(stamps),
        schema_id=term(schema_id),
        p_stamp=term(DATA_SCHEMA_VERSION),
        from_version=term(Literal(from_version)),
    )
