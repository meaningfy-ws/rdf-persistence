"""``IriTemplates``: the templates, id specs and patterns of one IRI policy, built once and frozen (split-the-themes D-4).

The patterns are ``cached_property`` values compiled on first use, as before, so no error moves to
construction time.
"""

import re
from functools import cached_property

from rdflib import URIRef

from rdf_persistence.core.domain.exceptions import InvalidIri, NotFound
from rdf_persistence.iris.domain.layout import (
    _SEGMENT,
    APPLICATION_ID,
    LAYOUT_WORDS,
    LOADED_GRAPH_TYPE,
)
from rdf_persistence.iris.services.generated.rp_iris_services import (
    IdSpec,
    IriPolicy,
    ServiceSettings,
)
from rdf_persistence.iris.services.generated.templates.rp_iris_templates import (
    IriTemplateVariables,
)
from rdf_persistence.iris.services.iri_policy import (
    ACTIVITY_SLOT,
    ANY,
    DEFAULT_POLICY,
    OPEN_BRACE,
    SUB,
    TENANT_GROUP,
    TENANT_ID_GROUP,
    TENANT_ID_PLACEHOLDER,
    TYPE_PLACEHOLDER,
    UUID4,
    UUID_PATTERN,
    VARIABLE,
    WORD,
    alternation,
    compile_template,
    effective_policy,
    id_pattern,
    iri_template_variables,
    parts,
    templates_of,
)


class IriTemplates:
    """What the settings and the schema's types say about the IRIs of a service: templates, specs, patterns."""

    def __init__(
        self, settings: ServiceSettings, root_types: frozenset[str], owned_types: frozenset[str]
    ) -> None:
        self.settings = settings
        self.root_types = root_types
        self.owned_types = owned_types

    @cached_property
    def effective_policy(self) -> IriPolicy:
        """The policy with every unset part filled in and the settings written into the templates (PD-14b)."""
        return effective_policy(self.settings.iri_policy, self.settings)

    @cached_property
    def policy(self) -> IriPolicy:
        """The policy of the settings, or the default one."""
        return self.settings.iri_policy or IriPolicy()

    def template(self, name: str) -> str:
        """The template of slot ``name``: the policy's, or else the default's."""
        return str(getattr(self.policy, name) or getattr(DEFAULT_POLICY, name))

    @cached_property
    def nested_parts(self) -> bool:
        """True when a part's IRI is under its root's (the part template starts with ``{root}/``, PD-7)."""
        return self.template("part_template").startswith("{root}/")

    def part_needs_type(self) -> bool:
        """True when the part template writes the class's ``{type}``, so a part of no known class has no IRI."""
        return TYPE_PLACEHOLDER in self.template("part_template")

    @cached_property
    def tenant_spec(self) -> IdSpec:
        """The id spec of a tenant."""
        return self.policy.tenant_id or UUID4

    @cached_property
    def object_spec(self) -> IdSpec:
        """The id spec of an object."""
        return self.policy.object_id or UUID4

    @cached_property
    def fixed(self) -> IriTemplateVariables:
        """The settings' values the templates write in."""
        return iri_template_variables(self.settings)

    @cached_property
    def application(self) -> URIRef:
        """The IRI of the application: what holds data that belongs to no tenant (the ``application_template``)."""
        return URIRef(self.template("application_template").format(**self.fixed.model_dump()))

    def id_of(self, tenant: str) -> str:
        """The id ``{tenant_id}`` stands for in the IRIs of ``tenant``: ``app`` for the application."""
        if str(tenant) == str(self.application):
            return APPLICATION_ID
        return self.tenant_id_of(tenant)

    @cached_property
    def reserved(self) -> frozenset[str]:
        """The words no tenant or object id may be: the layout's, the types', the deployment and the templates' literals."""
        words = {
            *LAYOUT_WORDS,
            *self.root_types,
            *self.owned_types,
            self.fixed.deployment,
            APPLICATION_ID,
        }
        for name, template in templates_of(self.policy).items():
            if name == ACTIVITY_SLOT and template == getattr(DEFAULT_POLICY, name):
                continue  # the default's words (urn, uuid) are no reason to hide a tenant or object id (PD-4)
            literals = (piece for piece in VARIABLE.split(template) if piece[:1] != OPEN_BRACE)
            words.update(word for literal in literals for word in WORD.findall(literal))
        return frozenset(words - {""})

    def pattern(
        self,
        template: str,
        types: frozenset[str] | str = frozenset(),
        application: bool = False,
        id_pattern_: str | None = None,
    ) -> re.Pattern[str]:
        """``template`` as a regex; with ``application`` the ``{tenant_id}`` may also be ``app`` (only the application's aggregates).

        ``id_pattern_`` replaces the pattern of ``{id}`` (the object id spec's) when given.
        """
        types_pattern = types if isinstance(types, str) else alternation(types)
        tenant_id = id_pattern(self.tenant_spec)
        groups = {
            "tenant": ANY,
            "root": ANY,
            "tenant_id": f"(?:{tenant_id}|{APPLICATION_ID})" if application else tenant_id,
            "id": id_pattern_ or id_pattern(self.object_spec),
            "rp_path": _SEGMENT.pattern,
            "type": types_pattern,
            "issuer": ANY,
            "sub": SUB,
        }
        return compile_template(template, self.fixed.model_dump(), groups)

    @cached_property
    def tenant_re(self) -> re.Pattern[str]:
        """The pattern of a tenant IRI."""
        return self.pattern(self.template("tenant_template"))

    @cached_property
    def access_re(self) -> re.Pattern[str]:
        """The pattern of an access record IRI."""
        return self.pattern(self.template("access_template"))

    @cached_property
    def aggregate_re(self) -> re.Pattern[str]:
        """The pattern of an aggregate IRI."""
        return self.pattern(self.template("aggregate_template"), self.root_types, application=True)

    @cached_property
    def loaded_re(self) -> re.Pattern[str]:
        """The pattern of a loaded graph IRI."""
        return self.pattern(
            self.template("loaded_graph_template"),
            re.escape(LOADED_GRAPH_TYPE),
            application=True,
        )

    @cached_property
    def activity_re(self) -> re.Pattern[str]:
        """The pattern of an activity IRI."""
        return self.pattern(
            self.template(ACTIVITY_SLOT), application=True, id_pattern_=UUID_PATTERN
        )

    @cached_property
    def tenant_id_re(self) -> re.Pattern[str]:
        """The pattern of a tenant id."""
        return re.compile(id_pattern(self.tenant_spec))

    @cached_property
    def object_id_re(self) -> re.Pattern[str]:
        """The pattern of an object id."""
        return re.compile(id_pattern(self.object_spec))

    def fill(self, template: str, **values: str) -> URIRef:
        """``template`` with the settings' variables and ``values`` written in; ``{tenant_id}`` is read from the tenant."""
        if TENANT_ID_PLACEHOLDER in template and TENANT_ID_GROUP not in values:
            values[TENANT_ID_GROUP] = self.id_of(values[TENANT_GROUP])
        return URIRef(template.format(**self.fixed.model_dump(), **values))

    def tenant(self, tenant_id: str) -> URIRef:
        """The IRI of the tenant whose id in a path is ``tenant_id``.

        Raises:
            NotFound: ``tenant_id`` cannot be an id of the policy.
        """
        if not self.tenant_id_re.fullmatch(tenant_id) or tenant_id in self.reserved:
            raise NotFound(f"no tenant {tenant_id!r}")
        return self.fill(self.template("tenant_template"), tenant_id=tenant_id)

    def tenant_id_of(self, tenant_iri: str) -> str:
        """The id in a tenant IRI.

        Raises:
            InvalidIri: ``tenant_iri`` is not what the tenant template mints.
        """
        found = self.tenant_re.fullmatch(str(tenant_iri))
        tenant_id = None if found is None else parts(found).tenant_id
        if tenant_id is None or tenant_id in self.reserved:
            raise InvalidIri(f"not a tenant IRI of this policy: {tenant_iri!r}")
        return tenant_id

    def access(self, tenant: str) -> URIRef:
        """The IRI of the tenant's access record; its graph is ``graph_iri`` of it."""
        return self.fill(self.template("access_template"), tenant=tenant)
