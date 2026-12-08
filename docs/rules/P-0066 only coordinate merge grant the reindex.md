---
kind: rule
id: P-0066
type: constraint
strength: hard
status: active
scope:
  - activity:delivery
when: a session acts as a repository's coordinator
do: "only coordinate: merge, grant the reindex slot, set the merge order, say who is next, clean up after merges, keep the roadmap current and write the prompts; hand every piece of shaping, planning, fixing or gate running to a session with a complete prompt, never do it yourself"
because: "the owner's stated preference: the coordinator is not a shaper or a builder"
source: "2026-12-08, owner: 'do not do thsose hings youself, you are a coordinator not a shaper or builder bive me prompts'"
added: 2026-12-08
approved: 2026-12-08
last_confirmed: 2026-12-08
private: false
---
