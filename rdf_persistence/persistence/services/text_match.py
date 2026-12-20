"""The text match of an HTTP listing (search-in-list-screens D-2, D-3): one text sought in any of several string slots.

``contains_condition`` is the one check and build of a contains condition, used by ``<slot>~`` and by
``q_in``. ``match_patterns`` renders the conditions of ``ListPlan.match_any`` apart from
``condition_patterns``, so a rule, a find and the commit guard never read an HTTP-only filter.
"""

from collections.abc import Iterable

from linkml_runtime.linkml_model.meta import ClassDefinition, SlotDefinition
from linkml_runtime.utils.formatutils import underscore
from linkml_runtime.utils.schemaview import SchemaView
from rdflib import Literal, URIRef

from rdf_persistence.core.domain.exceptions import BadQuery
from rdf_persistence.core.domain.sparql import SparqlTerm, fragment, join, term
from rdf_persistence.persistence.services.generated.rp_persistence_services import Condition
from rdf_persistence.persistence.services.typed_values import refuse_lang_string
from rdf_persistence.schema.services.schema_slots import holds_text


def contains_condition(
    view: SchemaView,
    cls: ClassDefinition,
    slot: SlotDefinition,
    text: str,
    via: list[str] | None = None,
) -> Condition:
    """The condition that a value of ``slot`` contains ``text``, ignoring case, through ``via``.

    Raises:
        BadQuery: The slot is not a string slot, or the text is empty.
    """
    name = underscore(slot.name)
    refuse_lang_string(view, slot)
    if not holds_text(view, slot):
        raise BadQuery(f"{cls.name} slot {name!r} is not a string; ~= takes a string slot")
    if not text:
        raise BadQuery(f"~= on {name!r} needs at least one character")
    predicate = str(URIRef(view.get_uri(slot, expand=True)))
    return Condition(predicate=predicate, value=text, contains=True, via=via)


def match_patterns(variable: str, conditions: Iterable[Condition]) -> SparqlTerm:
    """The one ``FILTER EXISTS`` that holds when ``?variable`` has a value, of any predicate of ``conditions``, holding their text.

    The conditions share one text; ``VALUES`` gives one row per root whatever the number of matches.
    No conditions render the empty pattern.
    """
    conditions = list(conditions)
    if not conditions:
        return join([])
    return fragment(
        f"FILTER EXISTS {{ VALUES ?{variable}_qp {{ $predicates }} "
        f"?{variable} ?{variable}_qp ?{variable}_q . "
        f"FILTER (CONTAINS(LCASE(STR(?{variable}_q)), LCASE($text))) }}",
        predicates=join(term(URIRef(c.predicate)) for c in conditions),
        text=term(Literal(conditions[0].value)),
    )
