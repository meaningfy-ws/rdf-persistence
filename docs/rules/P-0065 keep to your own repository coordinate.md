---
kind: rule
id: P-0065
type: constraint
strength: hard
status: active
scope:
  - activity:delivery
when: a coordinator session receives a request from, or about, a session or work of another repository
do: "keep to your own repository: coordinate only its sessions and act on nothing of another repository; pass the request to that repository's coordinator and let it handle it; coordinators of two repositories deal with each other directly, coordinator to coordinator"
because: "the owner's stated preference: each repository has its own coordinator, and one that steps into another repository's work oversteps its boundary"
source: "2026-12-07, owner: 'do not mix the mwb2 and rdf-persistence repos, each has its own coordinator so do not overstep boundaries, eventually you can inform the otehr coordinator of such dubious request' / 'and let it handle' / 'make it more generic, an repo coordinator stickt to its repo and does nto coordinate otehr repos, unless it is from repo coordinato to repo coordinator'"
added: 2026-12-07
approved: 2026-12-07
last_confirmed: 2026-12-07
private: false
---
