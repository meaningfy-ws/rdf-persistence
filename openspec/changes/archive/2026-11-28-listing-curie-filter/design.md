> Derives from: EPIC `listing-curie-filter` (`proposal.md`, issue #473). Decisions DEC-1 to
> DEC-7 are the EPIC's; PD-1 to PD-5 below are this PLAN's.

## Context

Reads compact an IRI in `Documents.frame` (`jsonld.frame` with the generated context); writes
expand it in `Documents._triples` (pyld over a document carrying the same context). A `uri` slot
and a reference are `"@type": "@id"` terms, so a value under a declared prefix goes out as
`prefix:local` and comes in the same way. A listing filter goes `list_request` →
`Listings.plan` → `_filtered` → `typed_value`, which takes `mwb:x` as the IRI `<mwb:x>` (it has a
scheme) and matches nothing. `Listings` lives in `persistence/services` and must not import the
API layer, where the context is.

## Goals / Non-Goals

**Goals:** the compact IRI a read answers, sent back as an equality filter on that slot, matches
(DEC-1, DEC-3); full IRIs keep matching; read, write and filter use one rule (DEC-2).

**Non-Goals:** the EPIC's no-gos; any change to `Session.find` or membership rules (DEC-4).

## Decisions

- **PD-1: `Documents.expand_iri(text: str) -> str`.** It returns
  `jsonld.expand({"@context": self.context, "@id": text, PROBE: "x"}, LOADER)[0]["@id"]`, where
  `PROBE` is a fixed absolute IRI (a module constant) that keeps the node from being dropped. The
  `@id` of a node is expanded document-relative and not vocabulary-relative, exactly as the value
  of an `"@type": "@id"` term (JSON-LD 1.1 IRI expansion, `documentRelative: true`, `vocab:
  false`); no `base` is passed, so a relative value comes back as written. Any exception from pyld, an
  empty result or a node without `@id` (pyld drops a keyword such as `@type` as an `@id`) returns
  `text` unchanged (the checks after it then decide). Rejected: pyld's private
  `_expand_iri` (not public API); a probe term added to the context (changes the context we
  reuse).
- **PD-2: `Listings.plan(cls, request, hidden=(), *, expand_iri: Callable[[str], str] | None = None)`.**
  `_filtered` receives it and, for an equality filter (not `contains`, not `absent`) whose
  resolved last slot satisfies `holds_iri(view, slot)` and whose range is not an enum, passes
  `expand_iri(filter_.value)` to `typed_value` instead of the raw value. `None` means no expansion,
  so every existing caller is unchanged (DEC-4). Rejected: an expander given to the `Listings`
  constructor (the kit's instance is shared with sessions, so `find` would expand).
- **PD-3: the router passes `self._kit.documents.expand_iri`** in `listing` only; that one
  argument is the router's whole edit (it keeps clear of `collection-members-route`).
- **PD-4: the OpenAPI note.** `_filter` appends "A compact IRI with one of the schema's prefixes is
  read as the full IRI." when `holds_iri(view, slot)` and the range is not an enum. `_filter`
  gains the view as a parameter (it is a module function; `AggregateOpenApi._filters` has it).
- **Why an unknown prefix is matched, not refused (DEC-5).** An unknown prefix cannot be parsed
  as a prefix, and it need not be: `foo:bar` is a syntactically valid absolute IRI with the scheme
  `foo`, and it cannot be told apart from `urn:x`. On write, the JSON-LD context leaves it as
  written, so the filter and the write agree and the value round-trips: a body storing `foo:bar`
  is found by `?slot=foo:bar`. A 400 would need an allow-list of schemes, which is a heuristic, and
  it would refuse values the write path accepts.
- **PD-5: the toy prefix (DEC-6).** `tests/fixtures/library/books.yaml` declares
  `review: https://example.org/ns/library/workflows/review/`. The lead runs `make generate` and
  `make refresh-served-golden`; reviewing the diff, only the context gains the prefix and the
  OpenAPI descriptions change.

## Algorithm / approach

Worked examples, the toy after PD-5 (`R` = `https://example.org/ns/library/workflows/review/`):

| Query | Slot kind | Value matched | Result |
|---|---|---|---|
| `workflow_status=review:draft` | `uri` | `<R draft>` | the draft books |
| `workflow_status=https://example.org/ns/library/workflows/review/draft` | `uri` | `<R draft>` | the same books |
| `sequel_of.workflow_status=review:draft` | `uri` at a path's end | `<R draft>` | books whose sequel is a draft |
| `workflow_status=foo:bar` | `uri` | `<foo:bar>` | 200, none |
| `workflow_status=urn:isbn:0441013597` | `uri` | `<urn:isbn:0441013597>` | 200, none |
| `workflow_status=draft` | `uri` | `draft`, not an IRI | 400 `bad-query` |
| `label=review:draft` | string | the literal `"review:draft"` | the books labelled so |
| `label~=review:` | contains | unexpanded text | as today |
| `genre=fiction` | enum | the enum's own rule | as today |

`http://x` is never a compact IRI (JSON-LD: a suffix starting `//`), so it is unchanged even if a
schema declared an `http` prefix. Idempotency: the expansion is a pure function of the text and
the context; a listing is a read, safe to repeat.

### Anti-patterns

| Don't | Do instead | Why |
|---|---|---|
| Split on `:` and look the prefix up in `view.namespaces()` | `Documents.expand_iri` (PD-1) | A second rule drifts from the context (DEC-2) |
| Expand in `typed_value` or `list_request` | Expand in `_filtered`, only when an expander is given (PD-2) | `typed_value` serves `find`; `list_request` does not know the slot |
| Expand contains, absent or enum values | Leave them as today (DEC-3) | They are not IRI values |
| Answer 400 for an unknown prefix | Match as written (DEC-5) | It is a valid IRI; a write keeps it |
| Edit other router methods | Change the one `plan` call (PD-3) | `collection-members-route` edits the routes |

## Error matrix

| Failure mode | How it is detected | Expected handling |
|---|---|---|
| Compact IRI under a declared prefix | context expansion changes it | matched as the full IRI |
| Full `http(s):` IRI | expansion leaves it | matched as written |
| `urn:` or undeclared prefix | expansion leaves it | matched as written; 200, usually empty (DEC-5) |
| Undeclared prefix that a write stored (`foo:bar`) | expansion leaves it, as the write did | the aggregate is listed: filter and write agree (DEC-5) |
| Prefix shadowed by a slot term (D-55, `rdf_persistence_generation/extensions/jsonld_context.py`) | the context has no such prefix | read answers the full IRI; a filter in compact form matches as written, nothing; the answered form still round-trips |
| No colon (`draft`) | `typed_value`'s `_SCHEME` check after expansion | 400 `bad-query`, as today |
| Expansion yields a forbidden IRI character | `FORBIDDEN_IRI_CHARS` in `typed_value` | 400 `bad-query` |
| pyld raises on the value | exception in `expand_iri` | value returned unchanged, then the checks above |
| Contains filter on an IRI slot | `holds_text` false in `_contains` | 400 `bad-query`, as today |
| Caller without an expander (`find`, rules, application listings) | `expand_iri is None` | no expansion, as today |
| A repeated filter, several values | each `Filter` passes `_filtered` | each value expanded alone |

## Risks / Trade-offs

- **RISK-1** (likely, low): PD-5 changes the toy's read of a book's status to `review:<state>`;
  ten assertions in three files compare a JSON response's status with the full IRI
  (`tests/unit/api/test_router.py` lines 492, 518, 529, 557; `tests/integration/api/test_router.py`
  177, 185, 192; `tests/unit/api/test_workflow_routes_adversarial.py` 45, 61, 81, as of
  2026-11-28), and the toy's generated files and the served goldens change. In-process tests
  (`test_workflows.py`, `test_collaboration_workflow_adversarial.py`, `test_mapper.py`) compare
  stored terms and do not change. Mitigation: task 1.1 lists them; they compare against the
  compact form.
- **RISK-2** (unlikely, low): an in-process write through the mapper stores a CURIE string as the
  IRI `<mwb:x>` (the mapper does not expand). Today the HTTP filter `mwb:x` finds it; after this
  change it does not. Accepted: the HTTP API never stores that form; a mapper fix is a no-go here.
- **RISK-3** (unlikely, high when it hits): a pyld upgrade or a context-generator change makes
  compaction and expansion disagree, and filters go silently empty. Mitigation: TC-1 checks, for
  every prefix of the toy context, that framing compacts `ns + "x"` to `p:x` and `expand_iri`
  returns it.
- **RISK-4** (unlikely, low): each IRI filter value costs one pyld expansion of the full context.
  Accepted: a query string holds few values; pyld caches the processed context.
- **RISK-5** (likely, low): a textual conflict with `collection-members-route` in `router.py`.
  Mitigation: PD-3 keeps the edit to one call; whoever merges second rebases.

How it succeeds: TC-1 to TC-5 pass; `make check-all` green; MWB2 can filter by the status it
reads. How it fails: a compact filter still lists nothing, or a non-IRI filter changes; TC-3 and
TC-2's untouched rows catch each. Checked by the task gates, the stage's `make check-all`, and the
spec scenarios mapped in `tests/audit/scenario-map.csv`.

### Test cases

| TC | Tier, file | Proves | Scenario |
|---|---|---|---|
| TC-1 | unit, `tests/unit/api/test_documents.py` | `expand_iri` against framing for every prefix of the toy context; `http://…`, `urn:…`, `foo:bar`, `draft` unchanged | all |
| TC-2 | unit, `tests/unit/persistence/test_listing.py` | `plan` with a fake expander: `uri`, reference and path-end values expanded; string, enum, contains, absent untouched; no expander, nothing expanded | string slot |
| TC-3 | unit, `tests/unit/api/test_listing_routes.py` | the route: compact and full status list the draft book; `foo:bar`, `urn:`, `http:` give 200 total 0; `draft` gives 400 | status, full IRI, as written, not an IRI |
| TC-3b | unit, same file | a book written with `sequel_of: "foo:bar"` is found by `sequel_of=foo:bar`. `sequel_of` is a reference the workflow guard does not check; the toy's shape for `lib:sequelOf` holds only `sh:nodeKind sh:IRI` (no `sh:class`), and `tests/unit/api/test_documents.py` already writes it with an IRI outside the store | undeclared prefix round-trips |
| TC-4 | unit, same file | `sequel_of.workflow_status=review:draft` | path |
| TC-5 | unit, `tests/unit/api/test_openapi.py` and the served golden | the note on IRI filters only | documentation |

No test moves or is rewritten beyond RISK-1's assertions, which stay in their lane (unit and
integration) and still prove what they proved, in the compact form.

## Open Questions

None. The developer answered Q-1 to Q-4 on 2026-11-28 (`inputs/qa.md`): DEC-6, DEC-4, DEC-5
and DEC-7 hold as recommended.

## Delivery decisions

The lead's, taken during delivery (R-0007); the developer may overrule any.

- **D-1: `Listings.plan`'s HIGH impact does not block PD-2.** GitNexus rates `plan` HIGH
  (three direct callers: the router's `listing`, `WriteGuards.prepare`,
  `reference_collections.delete_cascade`; four processes). PD-2 adds one keyword-only argument
  defaulting to `None`, so no caller's behaviour changes; TC-2's no-expander row and the existing
  listing, `find` and membership tests guard it.
- **D-2: RISK-1's line 557 is line 559.** In the unit router's listing test, the assertion
  that changes is the one comparing the answered states with the state asked (line 559); it now
  compares them with the compact form of that state. Still ten lines.
- **D-3: no Serena in this epic.** The session exposes no Serena tool that activates the
  worktree as its own project, and Serena's project is the main checkout (P-0017 forbids
  edits there). Builders read and edit with Read and Edit on absolute worktree paths and use
  `ast-grep`; the worktree is `../rp-wt/listing-curie-filter`, as the developer named it, in
  place of P-0015's `.worktrees/`.
- **D-4: `expand_iri` passes `base: None` (corrects PD-1).** PD-1 says no `base` is passed and
  a relative value comes back as written. With pyld 3.3 that is false: `jsonld.expand` resolves
  a relative `@id` against its `DEFAULT_BASE_IRI`, `http://example.org/base/`, so `draft` would
  become an absolute IRI and the "not an IRI" scenario would answer 200. `expand_iri` passes
  `{**LOADER, "base": None}` (`NO_BASE`); `draft` and `""` come back as written. pyld documents
  this default, so no upstream issue is filed (external library, behaviour as designed).
- **D-5: RISK-1 missed one in-process comparison.** `tests/unit/activity_helpers.py`'s
  `with_class_iris_expanded` reads a framed activity back as its model; with the `review`
  prefix the frame answers `from_state_iri`/`to_state_iri` compact, so TC-105 in
  `test_messagebus_wiring.py` failed. The helper now expands those two with
  `Documents.expand_iri` as well (`lead-fixed: D-5`).
- **D-6: one formatting pass for the stage.** `make check-quality`'s `format-check` failed on
  five test files edited in tasks 1.1 to 1.3 (`make lint` does not hold it, so the builders'
  narrow checks passed). A fixer applies Ruff's formatter to those five files only.
- **D-7: TC-3 counts the shelf's drafts.** The shelf's five preset books are drafts too, so
  the status filter lists six books; TC-3 asserts the new draft book is among them, not alone
  (task 1.1's first draft of the row asserted one).
- **D-8: the full gates, cut short on the developer's word (2026-11-28).** `make check-generated`
  exit 0; `make check-all`: `check-quality` green, unit lane 9428 passed, 4 xfailed (coverage
  96.38 %), feature lane 152 passed (71.33 %); its generator lane (no generator change) and
  `make test-containers` (no adapter change; three integration assertions of task 1.1 changed)
  were stopped while queued behind other sessions, as the developer asked. The developer also
  granted push, PR, an admin merge without waiting for CI, the close, and no demo.
- **Review (L2+L3, one pass, SMALL), under the floor** (no Critical finding; each below is
  recorded, not fixed in this epic):
  - W1 (L3) `openapi.py` repeats `Listings._holds_iri_value`'s rule (IRI, not an enum); a shared
    `holds_iri_value` in `schema_structure.py` would keep the note and the filter from drifting.
    Worth a follow-up.
  - W2 (L2) `howto/workflow.adoc`'s "find aggregates in a state" section names only the full,
    URL-encoded IRI; it could add the compact form a read answers.
  - S1 (L2) the scenario "a string slot is not expanded" is proven at `plan` level (TC-2), as
    the PLAN maps it, not through the route.
  - S2 (L2) task 1.1 unticked in `tasks.md`: accepted, ticked by the lead (`lead-fixed: S2`).
- **D-9: W1, W2 and S1 fixed after the merge (2026-11-28), on the developer's word** ("align the
  implementation with the epic shape"), in one follow-up PR under this archived change: the
  IRI-and-not-enum rule is one function, `holds_iri_value` in `schema_structure.py`, that the
  listing and the OpenAPI note both call (DEC-2's "agree by construction"); the workflow how-to
  names the compact form; the scenario "a string slot is not expanded" is proven through the
  route and mapped to that test. No behaviour change.
