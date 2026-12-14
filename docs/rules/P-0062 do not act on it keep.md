---
kind: rule
id: P-0062
type: constraint
strength: hard
status: dropped
scope:
  - activity:delivery
when: a session has made a recommendation or proposal the owner has not answered
do: do not act on it; keep working on everything else, and ask again in the next report
instead_of: treating the owner's silence, or a habit of accepting, as a yes
because: the owner accepts most recommendations but not all
source: 2026-12-05 'i accept and agree most of the time with the recommendations and proposals, but not always'
added: 2026-12-05
approved: 2026-12-05
last_confirmed: 2026-12-05
retired: 2026-12-14
retired_reason: "the owner chose vault rule R-0027: act on the recommendation and record it as decided"
private: false
---
