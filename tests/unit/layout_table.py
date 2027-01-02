"""The theme layout table (thematic-structure PD-1, TC-01), read by the tests of several themes.

``LAYOUT`` is the module map of PD-1 as data: every hand-written module with its theme, its layer,
its old path and its new path. A stage turns its themes on (``TURNED_ON``); a row that is on must
stand at its new path and no longer at its old one, and a row that is off must not have moved.
``Move`` is a frozen dataclass of this module: a row of a test table is not model data of the toolkit,
so no LinkML class fits it. The tests of the table are in ``tests/unit/package/test_theme_layout.py``.
"""

import ast
from dataclasses import dataclass
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
PACKAGE = "rdf_persistence"
LAYERS = ("domain", "services", "adapters", "entrypoints")
# A stage adds its themes here (PD-1: the stage turns its rows on, and TC-01 then holds them).
TURNED_ON: frozenset[str] = frozenset(
    {
        "core",
        "iris",
        "schema",
        "files",
        "provenance",
        "persistence",
        "migrations",
        "access",
        "tenancy",
        "events",
        "discussion",
        "workflow",
        "prefixes",
        "reference_collections",
        "collaboration",
        "messaging",
        "api",
    }
)


@dataclass(frozen=True)
class Move:
    """One row of PD-1: a hand-written module, its theme and layer; ``created`` has no old path."""

    theme: str
    layer: str
    module: str
    created: bool = False

    @property
    def on(self) -> bool:
        return self.theme in TURNED_ON

    @property
    def old(self) -> str | None:
        return None if self.created else f"{PACKAGE}.{self.layer}.{self.module}"

    @property
    def new(self) -> str:
        return f"{PACKAGE}.{self.theme}.{self.layer}.{self.module}"

    @property
    def standing(self) -> str | None:
        """The module path the row expects the module at: the new one when on or created, else the old one.

        A created module has no old path, so it stands at its new one from the task that creates it, even
        while the rest of its theme has not moved yet.
        """
        return self.new if self.on or self.created else self.old


def _rows(theme: str, layer: str, *modules: str, created: tuple[str, ...] = ()) -> tuple[Move, ...]:
    rows = tuple(Move(theme, layer, module) for module in modules)
    return rows + tuple(Move(theme, layer, module, created=True) for module in created)


# PD-1, row by row. `sparql_parsing` and `shacl` are not in PD-1 yet. `sparql_parsing` sits in `core`
# beside `domain/sparql`, which imports it. `shacl` goes to `schema/services`, beside the shapes it
# validates against (moved there by enforcement-in-the-core 1.5; it was `api/services`, PD-2's lowest-user rule).
LAYOUT: tuple[Move, ...] = (
    *_rows(
        "core",
        "domain",
        "base",
        "client_query",  # gated-sparql-graphql D-2
        "client_query_text",  # gated-sparql-graphql D-30
        "exceptions",
        "lang_string",
        "media",
        "sparql",
        "sparql_check",  # split-the-themes D-4
        "sparql_parsing",
        "sparql_patterns",
        "generated",
        created=("lifespan",),
    ),
    *_rows("core", "services", "artifacts", "yaml_files"),
    *_rows("core", "adapters", "_http", "telemetry"),
    *_rows("iris", "domain", "layout"),
    *_rows(
        "iris",
        "services",
        "iris",
        "iri_checks",  # split-the-themes D-4
        "iri_minter",
        "iri_policy",
        "iri_reader",
        "iri_templates",
    ),
    *_rows(
        "schema",
        "services",
        "comment_classes",  # comment-activity-graph
        "schema",
        "schema_annotations",  # split-the-themes D-4
        "schema_families",
        "schema_roots",
        "schema_slots",
        "schema_structure",
        "served_structure",
        "service_views",
        "shacl",
        "specificity",
        "template_terms",
        "vocabulary",
    ),
    *_rows("files", "domain", "blob_keys"),
    *_rows("files", "services", "file_classes", "files"),
    *_rows("files", "adapters", "s3"),
    # domain-model-per-theme PD-9: a theme that owns domain concepts generates them into its own
    # `domain/generated/` (the package is created by `make generate`, beside a hand-written `__init__`).
    *_rows("provenance", "domain", created=("generated",)),
    *_rows(
        "provenance",
        "services",
        "provenance",
        "visible_part",
        "activity_ids",  # split-the-themes D-8
        "activity_reads",  # split-the-themes D-8
        "record_placement",  # comment-activity-graph D-2
    ),
    *_rows(
        "persistence",
        "services",
        "store",
        "session",
        "unique_keys",
        "referrers",
        "listing",
        "list_parameters",
        "catalogue",
        "cursor",
        "sparql_catalogue",
        "lookup_query",
        "search_query",
        "loading",
        "jsonld",
        "mapper",
        "decoding",
        created=(
            "dependence",
            "cascade",
            "part_class",
            "write_request",
            "stored_triples",
            "session_scope",
            "guard_port",
            "scope_guard",
            "find_filters",
            "aggregate_reads",
            "outbox",
            "outbox_queries",  # comment-activity-graph D-30
            "named_comments",  # comment-activity-graph
            "loaded_graphs",
            "commit_state",
            "ledger_guards",
            "session_parts",
            "session_open",  # oversized-modules D-4
            "commit_types",
            "commit_refusals",
            "commit_request",
            "transaction",
            "unit_of_work",
            "list_request",
            "listing_query",
            "keyset_query",
            "typed_values",
            "any_of_patterns",
            "text_match",
            "key_reads",
            "head_reads",
            "catalogue_queries",
            "listing_conditions",
            "generated_models",
            "schema_lookup",
            "graph_writer",
            "graph_reader",
            "toolkit_writes",  # enforcement-in-the-core 2.4; themes-follow-features D-1
            "typed_decoding",  # themes-follow-features D-1
        ),
    ),
    *_rows(
        "persistence",
        "adapters",
        "fuseki",
        created=("sparql_protocol", "oxigraph", "oxigraph_query"),
    ),
    *_rows(
        "migrations",
        "services",
        "migrations",
        created=(
            "migration_stamps",  # split-the-themes D-3
            "grant_operations",  # split-the-themes D-3
            "step_operations",  # split-the-themes D-3
        ),
    ),
    *_rows("access", "domain", created=("generated", "relations")),
    *_rows(
        "access",
        "services",
        "access",
        "identity",
        "tokens",
        "caller_access",  # split-the-themes D-4
        "role_permissions",
        created=(
            "policy_file",
            "policy",
            "guard",
            "slot_rules",
            "hidden_statements",
            "body_completion",
            "slot_policy",
            "agent_ceilings",
            "slot_questions",
            "commit_slots",
            "guard_slots",
            "relations",
            "access_contracts",  # assurance-retrofit stage 2
            "policy_contracts",  # assurance-retrofit stage 2
            "role_questions",  # assurance-retrofit stage 2
        ),
    ),
    *_rows("access", "adapters", "jwks", "zitadel", created=("ports", "jwt_claims")),
    *_rows(
        "tenancy",
        "services",
        "tenancy",
        "sweep",
        "tenant_sweep",
        "tenant_dump",
        "migration_runner",
        "grant_report",
        "iri_policy_guard",
        "tenant_move",
        created=(
            "dump_checks",  # split-the-themes D-3
            "database_migration",  # split-the-themes D-3
            "tenant_archive",  # robustness-at-run-time DD-7
            "store_wiring",  # enforcement-in-the-core 2.3
            "tenant_sessions",  # split-the-themes D-3
            "tenancy_wiring",  # split-the-themes D-9, DD-4
            "tenant_routing",  # split-the-themes D-3
            "access_records",  # split-the-themes D-3
            "application_database",  # split-the-themes D-3
            "tenant_roots",  # split-the-themes D-3
            "tenant_resources",  # split-the-themes D-3
            "tenant_lifecycle",  # split-the-themes D-3
            "tenant_restore",  # split-the-themes D-3
        ),
    ),
    *_rows("events", "services", "events", "event_hub", "event_stream", "relay"),
    *_rows("events", "adapters", "redis_events", created=("ports",)),
    *_rows("discussion", "domain", created=("generated",)),
    *_rows(
        "discussion",
        "services",
        "discussion",
        created=(
            "comment_visibility",  # split-the-themes D-6
            "comment_checks",  # split-the-themes D-6
            "comment_fields",  # model-extension D-9
            "seen_comments",  # comment-activity-graph
        ),
    ),
    *_rows("workflow", "domain", created=("generated",)),
    *_rows(
        "workflow",
        "services",
        "workflows",
        "transitions",
        "assignments",
        created=(
            "workflow_states",  # split-the-themes D-6
            "workflow_guard",  # split-the-themes D-6
            "workflow_checks",  # split-the-themes D-6
            "assignee_release",  # split-the-themes D-6
        ),
    ),
    *_rows("prefixes", "domain", created=("generated",)),
    *_rows("prefixes", "services", "prefixes"),
    *_rows("reference_collections", "domain", created=("generated",)),
    *_rows(
        "reference_collections",
        "services",
        "reference_collections",
        "collection_shape",  # split-the-themes D-5
        "nesting_walk",  # split-the-themes D-5
        "collection_guard",  # split-the-themes D-5
        "collection_reads",  # split-the-themes D-5
        "member_sources",  # listing-query-cost D-2
        "collection_cascade",  # split-the-themes D-5
        created=(
            "collection_check",  # enforcement-in-the-core 2.4, DD-31
            "collection_rules",  # enforcement-in-the-core 2.4, DD-31
        ),
    ),
    *_rows(
        "collaboration",
        "services",
        "referrer_naming",
        "referenced_removals",
        "schema_sessions",
        "write_guards",
        "aggregate_validators",
        "rule_types",  # split-the-themes D-5
        "aggregate_reader",  # split-the-themes D-5
        "rule_registry",  # split-the-themes D-5, D-7
        "rule_runs",  # split-the-themes D-5
        "write_transformers",  # split-the-themes D-5
        "find_checks",
        "hidden_referrers",
        "collaboration",
        created=(
            "file_reads",  # file-routes-per-class D-9
            "referrer_reads",  # split-the-themes D-6
            "aggregate_activities",  # model-extension D-6, D-20
        ),
    ),
    *_rows("messaging", "services", "messagebus", created=("binding", "bus_work")),
    *_rows(
        "api",
        "services",
        "aggregates",
        "documents",
        "file_removal",
        "components",
        "summaries",
        "lookup",
        "search",
        created=(
            "part_types",
            "create_guard",
            "stored_parts",
            "body_merge",  # graphql-read-write D-8
            "body_parsing",  # split-the-api-kit D-1
            "document_classes",  # split-the-api-kit D-1
            "document_render",  # split-the-api-kit D-1
            "document_scope",  # split-the-api-kit D-1
            "document_size",  # #1324
            "double_values",  # split-the-api-kit D-1
            "part_settling",  # split-the-api-kit D-1
            "plain_bodies",  # split-the-api-kit D-1
            "reference_check",  # #932
            "paging",  # split-the-api-kit DD-20
            "file_upload",  # split-the-api-kit D-9
            "file_write",  # file-routes-per-class D-13
            "file_hooks",  # file-routes-per-class D-6
            "multipart_upload",  # split-the-api-kit D-9 (its fallback: file_upload was over 300)
            "multipart_stream",  # file-routes-per-class D-10
            "gated_sparql",  # gated-sparql-graphql D-4
            "stored_classes",  # oversized-modules D-3
            "write_transforms",  # oversized-modules D-3
            "written_triples",  # oversized-modules D-3
            "write_planning",  # oversized-modules D-3
        ),
    ),
    *_rows(
        "api",
        "entrypoints",
        "auth",
        "catalogue_openapi",
        "catalogue_routes",
        "environment",
        "kit",
        "negotiation",
        "openapi",
        "openapi_dump",
        "prefix_routes",
        "problems",
        "responses",
        "router",
        "service",
        "sse",
        created=(
            "activity_feed",  # graphql-read-write D-15
            "create_body",
            "caller_sessions",  # the last two: 2.4, D-6
            "assignee_release",
            "kit_wiring",  # split-the-api-kit D-2
            "kit_arguments",  # split-the-api-kit DD-10
            "kit_events",  # split-the-api-kit D-2
            "kit_access",  # split-the-api-kit D-2
            "kit_tenants",  # split-the-api-kit D-2
            "kit_files",  # split-the-api-kit D-2
            "kit_sparql",  # gated-sparql-graphql D-4 (kit_wiring was at its ceiling)
            "kit_parts",  # oversized-modules D-2
            "problem_kinds",  # oversized-modules D-2
            "sparql_routes",  # gated-sparql-graphql D-5
            "surface_reads",  # gated-sparql-graphql D-8
            "surface_writes",  # graphql-read-write D-7
            "surface_files",  # graphql-rest-coverage D-6
            "surface_around",  # graphql-rest-coverage D-9
            "surface_collaboration",  # graphql-rest-coverage D-63
            "exceptions",  # graphql-rest-coverage D-44
            "graphql_answers",  # graphql-applied-answer PD-1
            "graphql_bounds",  # gated-sparql-graphql D-24
            "graphql_names",  # graphql-read-write D-1
            "graphql_types",  # graphql-read-write D-2
            "graphql_rest_types",  # graphql-rest-coverage D-10
            "graphql_context",  # graphql-rest-coverage D-15
            "graphql_around",  # graphql-rest-coverage D-8
            "graphql_search",  # graphql-rest-coverage D-14
            "graphql_collaboration",  # graphql-rest-coverage D-13
            "graphql_where",  # graphql-read-write D-4
            "graphql_inputs",  # graphql-read-write D-10
            "graphql_mutations",  # graphql-read-write D-9
            "graphql_subscription",  # graphql-read-write D-12
            "graphql_schema",  # gated-sparql-graphql D-7
            "graphql_calls",  # gated-sparql-graphql D-8
            "graphql_scope",  # graphql-rest-coverage D-1
            "graphql_messages",  # graphql-read-write D-13
            "graphql_sse",  # graphql-read-write D-14
            "graphql_routes",  # gated-sparql-graphql D-9
            "graphql_dump",  # graphql-read-write D-16
            "file_commit",  # file-routes-per-class D-8
            "kit_lookup",  # split-the-api-kit D-2
            "kit_collaboration",  # split-the-api-kit D-2
            "kit_writes",  # split-the-api-kit DD-23
            "route_docs",  # split-the-api-kit D-3
            "route_doc_constants",  # split-the-api-kit D-3 (its fallback)
            "need",  # docs-generated-reference D-5 (route_docs was over 300 with it)
            "tenant_openapi",  # split-the-api-kit D-3
            "aggregate_openapi",  # split-the-api-kit D-3
            "openapi_components",  # split-the-api-kit D-3
            "own_models",  # api-defects-seen D-3 (openapi_components is near 300)
            "filter_openapi",  # split-the-api-kit D-3 (its fallback: aggregate_openapi was over 300)
            "text_match_openapi",  # search-in-list-screens D-7 (aggregate_openapi was at 300)
            "route_assembly",  # split-the-api-kit D-3
            "reach_queries",  # split-the-api-kit D-3
            "document_api",  # split-the-api-kit D-3
            "reach_api",  # split-the-api-kit D-3
            "workflow_routes",  # split-the-api-kit D-3
            "thread_routes",  # split-the-api-kit D-7
            "history_routes",  # model-extension D-6
            "aggregate_routes",  # split-the-api-kit D-3
            "tenant_routes",  # split-the-api-kit D-3
            "transaction_routes",  # split-the-api-kit D-3
            "assignee_routes",  # split-the-api-kit D-7
            "assignable_routes",  # collaboration-for-clients D-2
            "file_routes",  # split-the-api-kit D-7
            "file_openapi",  # split-the-api-kit D-7 (its fallback: file_routes was over 300)
            "tenant_dump_routes",  # split-the-api-kit D-7
            "mcp_edge",  # mcp-surface D-4
            "mcp_catalogue",  # mcp-surface D-6
            "mcp_calls",  # mcp-surface D-5
            "mcp_server",  # mcp-surface D-7
            "mcp_writes",  # mcp-surface D-5 (mcp_calls is near 300)
            "search_routes",  # search D-6 (its fallback: catalogue_routes would pass 300)
            "catalogue_assembly",  # search D-6: lookup and search registered together, keeps route_assembly under 300
            "listing_membership",  # listing-queries D-3 (document_api was at its size bound)
            "service_startup",  # file-routes-per-class D-13: _run_at_startup, keeps service under 300
            "route_checks",  # file-routes-per-class D-13: the route checks, keeps route_assembly under 300
        ),
    ),
)


@dataclass(frozen=True)
class MovedModule:
    """One generated domain module that left ``core`` for its theme (domain-model-per-theme PD-9).

    The old path is the module of ``core/domain/generated``; the new one is the same module name in
    ``<theme>/domain/generated``. A row has no on switch: it stands at ``new`` from the start.
    """

    theme: str
    module: str

    @property
    def old(self) -> str:
        return f"{PACKAGE}.core.domain.generated.{self.module}"

    @property
    def new(self) -> str:
        return f"{PACKAGE}.{self.theme}.domain.generated.{self.module}"


# DEC-1: the seven modules that leave `core`; `rp_core` and `rp_annotations` stay, `rp.py` is no longer
# written (D-1: the root has no classes of its own, so it writes no module).
MOVED_MODULES: tuple[MovedModule, ...] = (
    MovedModule("access", "rp_access"),
    MovedModule("access", "rp_tenancy"),
    MovedModule("provenance", "rp_provenance"),
    MovedModule("files", "rp_files"),
    MovedModule("reference_collections", "rp_collections"),
    MovedModule("discussion", "rp_discussion"),
    MovedModule("workflow", "rp_workflow"),
)
# What stays generated in `core`: the two shared modules; the combined RDF artefacts are not Python.
CORE_GENERATED_MODULES = frozenset({"rp_core", "rp_annotations"})
GENERATED_REMOVED = f"{PACKAGE}.core.domain.generated.rp"


# The generated technical packages (PD-1's six groups; the testkit group stays: outside the themes) and
# the module of each that a stage empties class by class.
GROUP_MODULES = {
    "service": f"{PACKAGE}.services.generated.service.rp_service",
    "wire": f"{PACKAGE}.adapters.generated.rp_wire",
    "settings": f"{PACKAGE}.services.generated.settings.rp_settings",
    "templates": f"{PACKAGE}.services.generated.templates.rp_templates",
    "telemetry": f"{PACKAGE}.services.generated.telemetry.rp_telemetry",
}


@dataclass(frozen=True)
class Placed:
    """Classes of one generated group that PD-2 puts in one ``<theme>/<layer>`` generated module.

    A group is split over many themes, so the unit is the class, not the package: the new module is
    ``<theme>.<layer>.generated.rp_<theme>_<layer>`` (PD-2). A row is on with its theme, like a ``Move``.
    """

    theme: str
    layer: str
    group: str
    classes: tuple[str, ...]
    # The module below ``<theme>.<layer>.generated``, when it is not ``rp_<theme>_<layer>``: classes a
    # served module must not carry (the TypeScript and OpenAPI of the toy are byte-identical, TC-07) are
    # a schema of their own, in a group package beside it (PD-4 allows a group segment after ``generated``).
    tail: str = ""

    @property
    def on(self) -> bool:
        return self.theme in TURNED_ON

    @property
    def old(self) -> str:
        return GROUP_MODULES[self.group]

    @property
    def new(self) -> str:
        tail = self.tail or f"rp_{self.theme}_{self.layer}"
        return f"{PACKAGE}.{self.theme}.{self.layer}.generated.{tail}"

    @property
    def standing(self) -> str:
        return self.new if self.on else self.old


# PD-2's class table, row by row. Not named class by class in PD-2, so read from "the term bundles of
# unique_keys, session, listing" and "the migration guard's terms" by the module that builds them
# (`schema/services/vocabulary.py`) and the one that uses each: `RegistryTerms`, `KeyHeldTerms`,
# `KeyBranchTerms` (unique_keys), `OwnerTerms` (session), `ListingTerms` (listing), `StampGuardTerms`
# (migrations). The Zitadel records are every `Zitadel*` class of `rp_wire`.
_ZITADEL = (
    "ZitadelAssertion",
    "ZitadelCreated",
    "ZitadelDetails",
    "ZitadelEmail",
    "ZitadelEmailQuery",
    "ZitadelGrantPage",
    "ZitadelGrantRequest",
    "ZitadelHuman",
    "ZitadelKeyAnswer",
    "ZitadelKeyFile",
    "ZitadelKeyRequest",
    "ZitadelMachineUserAnswer",
    "ZitadelMachineUserRequest",
    "ZitadelOrganisationAnswer",
    "ZitadelOrganisationQuery",
    "ZitadelProjectQuery",
    "ZitadelProjectRequest",
    "ZitadelQuery",
    "ZitadelRoleRequest",
    "ZitadelSearch",
    "ZitadelTokenAnswer",
    "ZitadelTokenRequest",
    "ZitadelUser",
    "ZitadelUserAnswer",
    "ZitadelUserGrant",
    "ZitadelUserPage",
    "ZitadelUserQuery",
    "ZitadelUserState",
    "ZitadelWindow",
)
PLACED: tuple[Placed, ...] = (
    Placed("core", "adapters", "settings", ("HttpSettings",)),
    Placed("core", "adapters", "telemetry", ("LogContext",)),
    Placed("iris", "services", "service", ("IdKind", "IdSpec", "IriPolicy", "ServiceSettings")),
    Placed(
        "iris",
        "services",
        "templates",
        ("IriTemplateVariables", "IriParts"),
        tail="templates.rp_iris_templates",
    ),
    Placed(
        "persistence",
        "services",
        "service",
        ("Filter", "Condition", "ListRequest", "ListPlan", "AggregateHead", "Page"),
    ),
    # Not served: `LimitSettings` would add TypeScript to the served `rp_service.ts` (TC-07), so it is a
    # package of its own beside the served module (PD-4 allows a group segment after `generated`).
    Placed(
        "persistence",
        "services",
        "settings",
        ("LimitSettings",),
        tail="settings.rp_persistence_settings",
    ),
    # Not served either: the row of a reverse-reference read, which the session's port hands over
    # (#227). Born after the move, so its group's old module never held it.
    Placed(
        "persistence",
        "services",
        "service",
        ("ReferrerRow",),
        tail="rows.rp_persistence_rows",
    ),
    # D-8: `schema/vocabulary` builds all six term bundles, so `schema` is their lowest
    # user (PD-2); a bundle placed in `persistence` or `migrations` would make `schema` import a higher
    # theme. Their slots range over `SparqlTerm` of `core`, so no slot reaches a class of a higher theme.
    Placed(
        "schema",
        "services",
        "templates",
        (
            "RegistryTerms",
            "KeyHeldTerms",
            "KeyBranchTerms",
            "OwnerTerms",
            "ListingTerms",
            "StampGuardTerms",
        ),
        tail="templates.rp_schema_templates",
    ),
    Placed("persistence", "adapters", "wire", ("FusekiDatasetList", "FusekiDataset")),
    Placed("migrations", "services", "service", ("Migration", "MigrationStep")),
    Placed(
        "access",
        "adapters",
        "service",
        ("VerifiedCaller", "CallerAccess", "GrantSet", "AccountSummary"),
        tail="callers.rp_access_callers",
    ),
    # Not served, like `LimitSettings`: a package of its own beside the `access` adapters.
    Placed(
        "access",
        "adapters",
        "settings",
        ("JwksSettings", "DirectorySettings"),
        tail="settings.rp_access_settings",
    ),
    Placed(
        "access",
        "adapters",
        "wire",
        ("JwtClaims", "DiscoveryDocument", "BadRequestMeans", *_ZITADEL),
    ),
    Placed("tenancy", "services", "service", ("TenantDump", "TenantSummary")),
    Placed("events", "adapters", "service", ("EventEnvelope",)),
    # Not served, like `LimitSettings`: a package of its own beside the `events` adapters.
    Placed(
        "events",
        "adapters",
        "settings",
        ("EventSettings",),
        tail="settings.rp_events_settings",
    ),
    Placed("collaboration", "services", "service", ("Referrer", "ReferrerList")),
    Placed("reference_collections", "services", "service", ("MemberList",)),
    Placed("prefixes", "services", "service", ("PrefixEntry", "PrefixList")),
    Placed(
        "api",
        "entrypoints",
        "service",
        ("Problem", "ProblemKind", "ProblemSlug", "Authorised", "LabelUpdate", "TenantCreate"),
    ),
    # Not served, like `LimitSettings`: the settings are no part of the HTTP API's types (TC-07).
    Placed(
        "api",
        "entrypoints",
        "settings",
        ("SseSettings", "ToolkitSettings"),
        tail="settings.rp_api_settings",
    ),
)


def turned_on_classes(placed: tuple[Placed, ...] = PLACED) -> dict[tuple[str, str], str]:
    """``(old module, class) -> new module`` for the placements that are on."""
    return {(p.old, c): p.new for p in placed if p.on for c in p.classes}


def _classes_defined(module: str, root: Path) -> set[str] | None:
    """The classes a module file defines at its top level; None when the file is missing."""
    path = file_of(module, root)
    if not path.is_file():
        return None
    return {
        n.name
        for n in ast.parse(path.read_text(encoding="utf-8")).body
        if isinstance(n, ast.ClassDef)
    }


_GENERATED_BASES = frozenset({"ConfiguredBaseModel", "LinkMLMeta"})


def placed_problems(placed: tuple[Placed, ...], root: Path) -> list[str]:
    """Each placed class must stand in the module its row says; each class of a group needs a row."""
    problems = []
    for p in placed:
        for name in p.classes:
            there = _classes_defined(p.standing, root)
            if p.on and name in (_classes_defined(p.old, root) or set()):
                problems.append(f"{name} is still in {p.old}; it belongs in {p.new}")
            elif there is None or name not in there:
                problems.append(f"{name} is missing from {p.standing} (row {p.old} -> {p.new})")
    for old in sorted({p.old for p in placed}):
        defined = _classes_defined(old, root) or set()
        kept = {c for p in placed if p.old == old and not p.on for c in p.classes}
        moved = {c for p in placed if p.old == old and p.on for c in p.classes}
        problems += [
            f"{name} in {old} has no row in PLACED"
            for name in sorted(defined - kept - moved - _GENERATED_BASES)
        ]
    return problems


def turned_on_pairs(
    rows: tuple[Move, ...] = LAYOUT, moved: tuple[MovedModule, ...] = MOVED_MODULES
) -> tuple[tuple[str, str], ...]:
    """The (old, new) module paths of the rows that are on, and of every moved generated module.

    The guards of the move read these; a ``MovedModule`` has no on switch, so it is always listed.
    """
    pairs = tuple((row.old, row.new) for row in rows if row.on and row.old)
    return pairs + tuple((module.old, module.new) for module in moved)


def moved_module_problems(moved: tuple[MovedModule, ...], root: Path) -> list[str]:
    """What is wrong with the generated modules at ``root`` against the ``MovedModule`` rows."""
    problems = []
    for row in moved:
        if _exists(row.old, root):
            problems.append(f"{row.old} is still in core; it belongs at {row.new}")
        if not _exists(row.new, root):
            problems.append(f"{row.new} is missing (row {row.old} -> {row.new})")
    generated = root / PACKAGE / "core" / "domain" / "generated"
    kept = {p.stem for p in generated.glob("*.py")} - {"__init__"} if generated.is_dir() else set()
    problems += [
        f"{PACKAGE}.core.domain.generated.{name} is not a module core keeps"
        for name in sorted(kept - CORE_GENERATED_MODULES)
        if name not in {row.module for row in moved}
    ]
    return problems


def file_of(module: str, root: Path) -> Path:
    return root / (module.replace(".", "/") + ".py")


def _exists(module: str, root: Path) -> bool:
    folder = root / module.replace(".", "/")
    return file_of(module, root).is_file() or (folder / "__init__.py").is_file()


def _hand_written_modules(root: Path) -> set[str]:
    """The ``.py`` modules directly in a layer folder of the package or of a theme (not generated)."""
    package = root / PACKAGE
    folders = [(layer, package / layer) for layer in LAYERS]
    folders += [
        (f"{theme.name}.{layer}", theme / layer)
        for theme in package.iterdir()
        if theme.is_dir() and (theme / "__init__.py").is_file() and theme.name not in LAYERS
        for layer in LAYERS
    ]
    return {
        f"{PACKAGE}.{prefix}.{path.stem}"
        for prefix, folder in folders
        if folder.is_dir()
        for path in folder.glob("*.py")
        if path.stem != "__init__"
    }


def layout_problems(rows: tuple[Move, ...], root: Path) -> list[str]:
    """What is wrong with the tree at ``root`` against the rows; empty when it matches."""
    problems = []
    for row in rows:
        if row.on and row.old and _exists(row.old, root):
            problems.append(f"{row.old} is still at its old path; it belongs at {row.new}")
        elif row.standing and not _exists(row.standing, root):
            problems.append(f"{row.standing} is missing (row {row.old} -> {row.new})")
    # a ``generated`` row is a package, not a module file: only module files are listed here
    expected = {row.standing for row in rows if row.standing and row.module != "generated"}
    problems += [
        f"{module} has no row in LAYOUT"
        for module in sorted(_hand_written_modules(root) - expected)
    ]
    return problems
