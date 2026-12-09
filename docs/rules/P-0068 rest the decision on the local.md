---
kind: rule
id: P-0068
type: preference
strength: default
status: active
scope:
  - repo:rdf-persistence
when: deciding whether a PR may merge
do: rest the decision on the local gates (make check-all, make test-containers, make check-example, make check-spec)
instead_of: GitHub CI, which is ignored
supersedes: P-0021
because: "the owner's decision: GitHub CI is ignored"
source: "2026-12-09 the owner: 'ignore the CI, use only local tests'"
added: 2026-12-09
approved: 2026-12-09
last_confirmed: 2026-12-09
private: false
---
