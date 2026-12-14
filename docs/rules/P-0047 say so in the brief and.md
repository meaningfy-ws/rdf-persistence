---
kind: rule
id: P-0047
type: procedure
strength: default
status: dropped
scope:
  - activity:coding
when: the lead briefs a task that edits a file listed under inputs of an rp-manifest.json (the generator package, rdf_persistence/schema/services/schema.py, schema_structure.py)
do: say so in the brief and give the builder its own worktree, where it runs make generate after each edit; the regenerated code goes into the task's commit
instead_of: a builder in a shared worktree, whose every pytest session stops on a stale input until the lead runs make generate
because: the freshness plugin stops every pytest session once a generator input changes, and only the lead may run make generate in a shared worktree
source: "2026-11-28: 'Worth knowing for future briefs: editing schema_structure.py makes the test suite refuse to run until the lead runs make generate, because the generator reads that file.' then 'add the task please'"
added: 2026-11-28
approved: 2026-11-28
last_confirmed: 2026-11-28
retired: 2026-12-14
retired_reason: covered by the AGENTS.md builder guards
private: false
---
