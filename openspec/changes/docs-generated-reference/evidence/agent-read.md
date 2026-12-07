# M1: a fresh agent reads the docs from llms.txt

Run 2026-12-07 at the stage head 9884368c0, by a fresh general-purpose agent with no context of the
toolkit. The branch was not pushed yet, so it got the local path of `llms.txt` at that commit in
place of a URL, and was told the installed release is 0.39.0 (`VERSION`). It could only follow links
from `llms.txt` and the pages it reached: no search, no source, no spine. It opened 6 files in all.

| Question | Its answer | Its source | Expected | Verdict |
|---|---|---|---|---|
| How long does the token verifier keep the provider's keys? | `jwks.ttl_seconds`, 600 seconds by default, then fetched again | `reference/settings.adoc` (the included `settings-groups` partial) | 600 seconds, `ttl_seconds` of `JwksSettings`; `reference/settings.adoc` | pass |
| What does a client need to list who refers to an aggregate? | a token with `read` on that aggregate; `GET …/{rp_path}/{id}/referrers` | `howto/reverse-references.adoc#over-http` | `read` on the aggregate; `reference/http-api.adoc` | answer right, other page |
| What may my code import from the toolkit? | only the names the Python API page lists, from the package, never a module path | `for-agents.adoc` rule 3, then `reference/python-api.adoc` | only the names of `rdf_persistence.__all__`; `for-agents.adoc` | pass |

## Its paths

1. `llms.txt` → `reference/settings.adoc` (Reference entry "The settings", a guess: no description
   names JWKS or keys) → `partials/reference/settings-groups.adoc` (the page's include).
2. `llms.txt` → `howto/reverse-references.adoc` (entry "Find who points at a resource"). It never
   opened `reference/http-api.adoc`; the how-to states the same need for the route.
3. `llms.txt` → `for-agents.adoc` (Read first, "For coding agents", rule 3) →
   `reference/python-api.adoc` (the rule's xref).

## What slowed it (todos, under the floor)

- No `llms.txt` description names the token verifier or its keys; the settings page was a guess.
- The reverse-references entry names only `Collaboration.referrers`, not its HTTP route.
- `for-agents.adoc` rule 3 does not name the exceptions the Python API page lists outside the
  package (`rp-generate`, `rdf_persistence_generation.testkit`, the schemas under `model/`).

Question 2 is answered right from a page the scenario did not name: the scenario's page is one
source, not the only one. The lead records it as met; the owner may overrule.
