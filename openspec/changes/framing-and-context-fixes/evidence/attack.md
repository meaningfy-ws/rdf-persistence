# Attack on the PLAN of framing-and-context-fixes

Planner, inline (SMALL appetite), 2026-12-01, before the self-check. Each counterexample: the
input, state or order of events under which the PLAN fails, and where it went.

| # | Counterexample | Outcome |
|---|---|---|
| A1 | Another installed package calls pyld behind the toolkit's back (the contract allows indirect imports) | Checked: no package in the runtime venv but pyld itself imports pyld (`grep -rln "import pyld"` over site-packages); the mapper uses rdflib, not pyld. Holds; code-facts lists the call sites. |
| A2 | A mirror called while the lock is held (a pyld callback, the document loader, calls back into a mirror): deadlock with a plain `Lock` | `_refuse_remote` only raises; `_refuse_dropped_properties` runs outside the pyld call. Error-matrix row "a mirror calls another mirror"; D-1 forbids it. |
| A3 | The event loop holds the lock and a worker needs the loop to finish its pyld call | No mirror's caller calls back into the loop inside a pyld call; the lock spans one pyld call only (anti-pattern row 2). Holds. |
| A4 | The race test is green on unchanged code (the race did not fire) | Probe: 20/20 red at both seams. If it happens, task 1.1's acceptance fails and the builder stops (Verification). |
| A5 | A thread of the race test dies before the barrier, or hangs | Barrier and join timeouts turn both into errors in the result: red, never a hang (error-matrix row). |
| A6 | Shrinking the caches after the service was built has no effect (a reference captured at import) | pyld reads `_inverse_context_cache` and `_resolved_context_cache` as module globals at each call (`jsonld.py` l.6167, l.496): the patch applies. Holds. |
| A7 | T3 patches `pyld.jsonld.frame` but the mirror bound the function at import, so the spy never runs | PLAN fix: D-1 now says the function is looked up on the module at call time. |
| A8 | `_term_name` (scoped multivalued terms) still computes the alias, so the scoped term goes to `id` | PLAN fix: D-3 has one `_slot_term` for both; T6's multivalued case and its error-matrix row. |
| A9 | An identifier declared only in a class's `slot_usage` is not in `_identifier_terms` | The stock writes no `"@id"` term for such a slot either (it writes for the visited slot itself): behaviour unchanged. Accepted, not tested. |
| A10 | The non-identifier slot's own name is also the identifier's term | `SchemaGenerationError` (DEC-6, T7). A second slot named `id` beside an identifier named `id` cannot exist (slot names are unique in the merged schema), so T7 uses an identifier `iri` aliased `id`. PLAN fix: spec scenario and T7 rewritten. |
| A11 | A consumer's existing tests compare its regenerated context to a stored one | Its diff is two added terms (and `id` back to `@id` where it had moved): RISK-5, the CHANGELOG entry (DEC-7). |
| A12 | The assumption that sinks the PLAN: "under the GIL the lock costs little" | Measured, not assumed (reproduction-640.md): +25 % wall for 8 threads of small frames. If a consumer runs free-threaded Python it is false: RISK-4. |
| A13 | The 1.5 worktree and the stage worktree both edit `CHANGELOG.md` or the scenario map | Neither does: 1.6 does both after the merge. Holds. |

## Re-plan attack (2026-12-01, the lead, D-8)

| # | Attack | Outcome |
|---|---|---|
| A14 | `Documents` is built per request, so `term_map` calls pyld per request | It is built once per kit (`api/entrypoints/kit.py` l.261). Holds. |
| A15 | The context is a URL, and `process_context` loads it remotely | `Documents.context` is the generated file's inline dict (`documents.py` l.123). Holds. |
| A16 | The restated rule differs from pyld on a value the toolkit sends (a compact IRI of a prefix that is also a term with `@type`, a term mapped to null, `_:` blank nodes, `p://x`) | T10 compares every term and every prefix of the committed contexts, plus the edge values, with pyld's own `expand`. Error-matrix row. |
| A17 | A pyld upgrade renames `mappings` or `_prefix` | `term_map` fails at kit build, not per request; the pin makes the upgrade deliberate. RISK-7. |
| A18 | `expand_iri`'s old silent fallback hid an expansion error a caller relied on | `expand_id` never raises and returns the text as written in every case pyld would not expand: the callers' checks decide, as the docstring says today. Holds. |
| A19 | Type-scoped contexts change a prefix inside a class | `expand_iri` expanded against the top-level context before too (`documents.py` l.807); unchanged. Holds. |
