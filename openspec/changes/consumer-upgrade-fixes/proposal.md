<!-- Parents: GitHub issues #871, #872, #869; the living capabilities rp-generation and rp-access;
     the archived change 2026-12-05-generator-boundary (the deprecation that #869 ends). -->

# EPIC: Fixes the first consumer's upgrade needs before 0.35.0

**Golden-thread parents:** #871 (a wrapper root cannot carry the converted root's roles and
workflows), #872 (`Iris` does not satisfy `PrincipalIris` under strict mypy), #869 (0.35.0 removes
what generator-boundary deprecated). The need served (D-12): the first consumer runs on 0.34 with
temporary workarounds for #871 and #872 and drops them at the release that carries this change.

## Appetite

**SMALL.** One stage, one pull request, three commits (one per issue). Owner approval of the
session: 2026-12-06.

## Why

- **#871.** Since 0.33 `rp-uml2linkml` writes `rp_policy` and `rp_workflows` onto the root schema
  it converts. A consumer whose generator root is a hand-written wrapper importing that converted
  root (to add imports the converter cannot write, such as `rdf_persistence/model/rp_prefixes`) has
  the run refused by the hard rule `behaviour`, which reads the annotations from the generator's
  root only. No option covers it, so such a consumer has no green path from the UML model to
  generated code.
- **#872.** The documented call `JwksTokenVerifier(..., iris=Iris(settings))` fails strict mypy:
  the generated `IriPolicy.principal_template` is `Optional[str]` while the protocol
  `PrincipalPolicy.principal_template` is `str`. `PrincipalIris` is in a public signature but not
  exported from `rdf_persistence`.
- **#869.** generator-boundary deprecated, for one minor release, the hand-written `*.roles.yaml`
  and workflow files read beside a root schema without the annotations, and the `__getattr__` shim
  in `schema/services/schema_structure.py` for `iri_types` and `aggregate_keys`; #859 set 0.35.0 as
  the release that removes them.

## Solution outline

1. **#871:** `rp-generate` reads each annotation from the root schema, or, when the root does not
   carry it, from the one module of the target's own schemas that does. Two carriers of one
   annotation stay refused, naming both. The converter is unchanged. (Owner's choice, 2026-12-06,
   over the alternative of a converter option to write into a named root with extra imports.)
2. **#872:** the protocol `PrincipalPolicy.principal_template` is typed `str | None`, as the
   generated `IriPolicy` field is; `PrincipalIris` is exported from the top level.
3. **#869 (BREAKING):** the hand-written roles and workflow files are no longer read; the 0.34.0
   refusal of such a file next to the annotation stays, and without the annotation the generator
   ignores it (the service may read it). The shim is
   removed; `from rdf_persistence import iri_types, aggregate_keys` is the only path.

## Key decisions

- **DEC-1** (owner, 2026-12-06): the generator reads the annotations from an imported module (#871
  option 1); the converter is not changed.
- **DEC-2** (lead, revised after `make check-all`): a hand-written file without the annotation is
  ignored, not refused, since a project may keep a policy or workflow file beside the schema for
  the service to read; the upgrade note tells a consumer to move the content into the annotations.
- **DEC-3** (lead): one pull request with one commit per issue, so the full gates run once on the
  shared machine; each commit closes its issue.

## No-gos

- No change to `rp-uml2linkml`.
- No new generator option or configuration.

## Rabbit holes

- Reading annotations from schemas outside the target's own (the toolkit's modules, external
  imports): out; only the target's own schemas are scanned, as the refusal did before.
