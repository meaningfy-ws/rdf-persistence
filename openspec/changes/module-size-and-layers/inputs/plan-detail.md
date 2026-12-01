# Plan detail (secondary: the fact lists `design.md` and `tasks.md` link to)

Moved out of `design.md` on 2026-12-01 to keep it within LARGE's budget; `design.md` holds the
decisions, this file the lists they act on. Paths are relative to `rdf_persistence.` where dotted.

## D-4: the converter's sibling contracts

Each `type = layers`, `containers =` the package, `exhaustive = true`; order of
[survey §2.4](survey.md#24-the-converters-split-packages-todays-sibling-order), top first,
`|` = independent siblings.

| Key | Container (`rdf_persistence_generation.uml.`) | Layers |
|---|---|---|
| `uml-qea-order` | `adapters.qea` | `reading`; `class_rows \| connector_rows \| diagram_rows \| package_rows \| state_machines`; `subtree`; `database \| rows` |
| `uml-aggregates-order` | `services.aggregates` | `derivation`; `roots \| pointers`; `reach \| owned_ends`; `screening`; `findings` |
| `uml-classes-order` | `services.classes` | `enumerations \| classification \| generalisations`; `class_definitions` |
| `uml-links-order` | `services.links` | `link_slots`; `refusals`; `dependent_parts` |
| `uml-conventions-order` | `services.conventions` | `lines`; `drawings \| names \| notes` |
| `uml-workflows-order` | `services.workflows` | `entries`; `statechart`; `placement` |

## D-11: the technical schemas of stage 3

Each is renamed where the `rp-generation` naming rule (`rp_<theme>_<layer>.yaml`, or
`rp_<theme>_<group>.yaml` for a group sub-package) requires it; a renamed schema's `name:`
follows its new file name (`rp_core_adapters`, `rp_access_callers`, `rp_events_adapters`), its
`id` and `default_prefix: rp` stay, so no class URI changes. The two schemas that import a renamed
one point their import at the new name: `api/rp_api_entrypoints.yaml:24`
(`../access/rp_access_services` → `../access/rp_access_callers`) and `api/rp_api_settings.yaml:19`
(`../core/rp_core_services` → `../core/rp_core_adapters`). The lead edits the file name, the
`name:`, the `python_package` annotation, the
`[tool.rp-generate]` row and, for the two served schemas, the constants `ACCESS_SCHEMA` and
`EVENTS_SCHEMA` of `rdf_persistence/schema/services/schema.py` (an `rp-manifest.json` input), then
runs `make generate`.

| Schema today → after | Classes | Package today → after |
|---|---|---|
| `core/rp_core_services.yaml` → `core/rp_core_adapters.yaml` | `HttpSettings`, `LogContext` | `core.services.generated` → `core.adapters.generated` |
| `access/rp_access_services.yaml` → `access/rp_access_callers.yaml` (served) | `VerifiedCaller`, `GrantSet`, `CallerAccess`, `AccountSummary` | `access.services.generated` → `access.adapters.generated.callers` (a group, since `access.adapters.generated` is `rp_access_adapters.yaml`'s) |
| `access/rp_access_settings.yaml` (kept) | `JwksSettings`, `DirectorySettings` | `access.services.generated.settings` → `access.adapters.generated.settings` |
| `events/rp_events_services.yaml` → `events/rp_events_adapters.yaml` (served) | `EventEnvelope` | `events.services.generated` → `events.adapters.generated` |
| `events/rp_events_settings.yaml` (kept) | `EventSettings` | `events.services.generated.settings` → `events.adapters.generated.settings` |

`GrantSet` and `CallerAccess` move with `VerifiedCaller` (one schema, one module). The
`services/generated` packages left empty go with their manifests.

## D-11: the tests and pages that name the moved packages (not imports)

Each takes its new value in task 3.1 (the gate's run 2, gap H; run 1, gap D):

| File | Today | After |
|---|---|---|
| `tests/generator/unit/test_hard_check.py:1388-1405` (TC-38, `TOOLKIT_PACKAGES`), and the `core` row of the same tuple | `…/access/rp_access_services.yaml` → `access.services.generated`; `rp_access_settings.yaml` → `access.services.generated.settings`; `…/events/rp_events_services.yaml` → `events.services.generated`; `rp_events_settings.yaml` → `events.services.generated.settings`; `…/core/rp_core_services.yaml` → `core.services.generated` | `…/access/rp_access_callers.yaml` → `access.adapters.generated.callers`; `rp_access_settings.yaml` → `access.adapters.generated.settings`; `…/events/rp_events_adapters.yaml` → `events.adapters.generated`; `rp_events_settings.yaml` → `events.adapters.generated.settings`; `…/core/rp_core_adapters.yaml` → `core.adapters.generated` |
| `tests/generator/unit/test_boundary_check.py:803,829-833` (TC-73) | `ACCESS_SERVICES_SCHEMA = …/rp_access_services.yaml`; block `package = "rdf_persistence.access.services.generated"` | `…/rp_access_callers.yaml`; `package = "rdf_persistence.access.adapters.generated.callers"` |
| `tests/unit/api/test_components_folder.py:13,15` (TC-54) | `access.parts[-3:] == ("access", "services", "generated")`; `events … ("events", "services", "generated")` | `("adapters", "generated", "callers")`; `("events", "adapters", "generated")`: the served folders of `access` and `events` move |
| `tests/unit/layout_table.py:288,289,362` (`PLACED`) | `Placed("core", "services", "settings", ("HttpSettings",))`, `Placed("core", "services", "telemetry", ("LogContext",))`, `Placed("events", "services", "service", ("EventEnvelope",))` | layer `"adapters"` in all three (the module becomes `rp_<theme>_adapters`, as `Placed` derives it) |
| `tests/unit/layout_table.py:341-346` | `Placed("access", "services", "service", ("VerifiedCaller", "CallerAccess", "GrantSet", "AccountSummary"))` | `Placed("access", "adapters", "callers", (…same four…), tail="callers.rp_access_callers")` |
| `tests/unit/layout_table.py:347-353` | `Placed("access", "services", "settings", ("JwksSettings", "DirectorySettings"), tail="settings.rp_access_settings")` | layer `"adapters"`, the same `tail`; its comment says "beside the `access` adapters" |
| `tests/unit/layout_table.py:363-369` | `Placed("events", "services", "settings", ("EventSettings",), tail="settings.rp_events_settings")` | layer `"adapters"`, the same `tail`; its comment likewise |
| `tests/unit/testkit/test_shape_snapshot.py:45,46,49,50` | `ACCESS = …/access/rp_access_services.yaml`, `ACCESS_PACKAGE = "rdf_persistence.access.services.generated"`, `EVENTS = …/events/rp_events_services.yaml`, `EVENTS_PACKAGE = "rdf_persistence.events.services.generated"` | `…/access/rp_access_callers.yaml`, `"rdf_persistence.access.adapters.generated.callers"`, `…/events/rp_events_adapters.yaml`, `"rdf_persistence.events.adapters.generated"` |
| `tests/generator/unit/test_hard_check.py:1253-1255` (the docstring counting the targets) | names `rp_access_services`, `rp_events_services` | `rp_access_callers`, `rp_events_adapters` |
| `docs/modules/ROOT/pages/architecture/generation.adoc:340-384` | the target table | the five rows as above |
| `docs/modules/ROOT/pages/architecture/generation.adoc:364-365,396` | the served-schema list names `rp_access_services`, `rp_events_services`; line 396 names `rp_core_services` | `rp_access_callers`, `rp_events_adapters`; `rp_core_adapters` |
| `docs/modules/ROOT/pages/user-manual/generate.adoc:142-143` | `rp_access_services.yaml` of `access`, `rp_events_services.yaml` of `events` | `rp_access_callers.yaml`, `rp_events_adapters.yaml` |
| `rdf_persistence/model/technical/api/rp_api_entrypoints.yaml:24`, `rp_api_settings.yaml:19` | imports `../access/rp_access_services`, `../core/rp_core_services` | `../access/rp_access_callers`, `../core/rp_core_adapters` |

The `LogContext` row moves with its class in 3.1, not with `telemetry.py` in 3.2: `Placed` names
where the class is generated.

## D-12: the ports module of `access`

```python
class PrincipalPolicy(Protocol):
    @property
    def principal_template(self) -> str: ...

class PrincipalIris(Protocol):
    """What the verifier needs of an IRI policy: the principal it mints, and the template it mints by."""
    def principal(self, issuer: str, sub: str) -> URIRef: ...
    @property
    def effective_policy(self) -> PrincipalPolicy: ...
```

## Worked examples

1. **The size guard.** `counted` gives `{"rdf_persistence/persistence/services/session.py": 2188,
   "rdf_persistence/__init__.py": 514}` and skips `rdf_persistence/core/domain/generated/rp_core.py`.
   With a ceiling of 2188, three added lines give `"…/session.py: 2191 lines, over its ceiling
   2188: split it, or raise the ceiling in this diff"`; split to 280 lines, `"…/session.py: 280
   lines, at or under 300: drop it from CEILINGS"`; a new 301-line module, `"…/big.py: 301 lines,
   over 300: split it by concern"`.
2. **A sibling edge the order refuses.** `services/conventions/names.py` importing `NO_NOTE` from
   `notes` forms no cycle and imports fine today; after stage 1, `uml-conventions-order` is BROKEN
   naming `names -> notes`. In a chain (`links`), a reversed edge is also a cycle; the contract
   names it before any import runs.
3. **Stage 2's waiting list.** `files/adapters/s3.py` → `core.services.telemetry` is listed (a
   cross-theme pair, on the adapters contract only): KEPT. A new `s3.py` → `files.services.files`
   is not: `themes-layered` and the adapters contract are BROKEN.
4. **Stage 3.** `sparql_protocol.py` and `session.py` both import `LogContext` from
   `core.adapters.generated.rp_core_adapters` and `log_extra` from `core.adapters.telemetry`; the
   new order allows the service's import; the two pairs leave the waiting list in the same edits.

## Tests the PLAN rewrites or removes

| Test | Change | Lane after | What it still proves |
|---|---|---|---|
| `tests/generator/unit/test_uml_module_size.py` (3 tests) | removed (D-1) | G1, G3, G4 in `make test-unit` | the converter's modules stay at most 300 lines (no `uml/` entry in `CEILINGS`) |
| `test_theme_contracts.py::test_a_service_of_a_theme_importing_a_wire_model_of_a_theme_breaks_layers_across_themes` | becomes L3: keeps the contracts | `make test-unit` | services may use wire models |
| `test_theme_contracts.py::test_a_service_of_a_theme_importing_an_adapter_of_a_theme_breaks_layers_across_themes` | becomes L2, the edge reversed | `make test-unit` | adapters import no services |
| `test_technical_split.py::test_a_service_module_importing_the_wire_models_breaks_the_services_contract` (TC-10) | an adapter importing the service models breaks the adapters contract | `make test-unit` | a wire-model edge in the wrong direction fails |
| `test_technical_split.py::test_a_service_or_entrypoint_reaching_a_wire_model_breaks_a_layer_contract` | `entrypoint-direct` keeps 4/4 (DEC-12); new cases per L4 | `make test-unit` | entrypoints import no adapter code |
| `test_uml_pass_signatures.py::_find` | fails instead of skipping (C3) | `make test-generator` | every listed pass exists |
| the tests of the table above (D-11) | new expected values | their own lanes | the same facts at the new place |
| the 29 Python `JwksTokenVerifier` calls of [ceilings.md](ceilings.md#jwkstokenverifier-constructions-without-iris-task-33-dec-11) | pass `iris=DEFAULT_IRIS` | their own lanes | unchanged |
| tests importing a moved module | import path only | their own lanes | unchanged |
