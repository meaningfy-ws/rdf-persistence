# M1: a fresh agent reads the docs from llms.txt

Re-run 2026-12-20 at the stage head fd0cdfcb6, by a fresh agent with no context of the toolkit. It
started from `llms.txt` at the repository root (the feature file is at
`openspec/changes/docs-generated-reference/features/`, not `features/`) and was told the installed
release is 0.41.0 (`VERSION`). It followed only links from `llms.txt` and the pages it reached; no
search of the source, no spine.

| Question | Its answer | Its source | Expected | Verdict |
|---|---|---|---|---|
| How long does the token verifier keep the provider's keys? | `jwks.ttl_seconds` of `JwksSettings`, 600.0 seconds, then fetched again | `reference/settings.adoc` (its `settings-groups` partial) | 600 seconds, `ttl_seconds` of `JwksSettings`; `reference/settings.adoc` | pass |
| What does a client need to list who refers to an aggregate? | `read` on the aggregate; `GET {prefix}/{tenant_segment}/{t}/{rp_path}/{aggregate_id}/referrers` | `reference/http-api.adoc` (its `http-routes` partial, row "List what refers to a {Class}") | `read` on the aggregate; `reference/http-api.adoc` | pass |
| What may my code import from the toolkit? | only the names the Python API page lists, from the package, never a module path | `for-agents.adoc` rule 3, then `reference/python-api.adoc` | only the names of `rdf_persistence.__all__`; `for-agents.adoc` | pass |

## Its paths

1. `llms.txt` → Reference entry "The settings", whose description now names "the token verifier's
   JWKS key cache" → `reference/settings.adoc` → `partials/reference/settings-groups.adoc`.
2. `llms.txt` → Reference entry "The HTTP API", whose description says the route table states what
   the caller needs → `reference/http-api.adoc` → `partials/reference/http-routes.adoc`.
3. `llms.txt` → "For coding agents" (Read first), rule 3 → `reference/python-api.adoc`.

## What slowed it (todos, under the floor)

- `for-agents.adoc` rule 3 still does not name the exceptions the Python API page lists outside the
  package (`rp-generate`, `rdf_persistence_generation.testkit`, the schemas under `model/`; section
  "Outside the top-level package").
- Neither `for-agents.adoc` nor the Python API page names `__all__` itself: the answer is "the names
  the page lists", which matches the expected one in substance.

M1 passes as a whole: three of three, each from the page the scenario names; the two gaps of the
2026-12-07 run (settings entry, referrers route) are closed.
