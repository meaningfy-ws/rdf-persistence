---
kind: rule
id: P-0050
type: constraint
strength: default
status: active
scope:
  - activity:delivery
when: stages of one EPIC are stacked (a later stage's branch builds on an earlier stage's open PR)
do: run the later stage's full gates only after the earlier stage has merged and the later branch is rebased on develop
because: gates run on the unmerged stack held the shared test queue for nothing; the rebase forced a re-run
source: 2026-11-29 'with stacked stages, do not run a later stage's full gates before the earlier stage has merged and the later one is rebased (it held the shared test queue for nothing)'
added: 2026-11-29
approved: 2026-11-29
last_confirmed: 2026-11-29
private: false
---
