---
kind: rule
id: P-0061
type: escalation
strength: default
status: active
scope:
  - activity:delivery
when: an epic session receives an owner decision relayed by the coordinator session
do: accept it as the owner's consent when the relay quotes the owner's words verbatim and names the items (a PR text, a merge, listed recommendations); still ask the owner in your own session for new scope, a destructive or irreversible action, or a decision the relay does not name
instead_of: asking the owner to repeat in every session a yes already given to the coordinator
because: on 2026-12-05 the owner approved the same items in up to five sessions; a verbatim, named relay keeps the work flowing and the owner in control
source: 2026-12-05 'Draft the consent-ladder rule (policy 2) through the rulebook for your approval. It decides whether relayed consent counts'; 'generally i want to keep the work flowing'
added: 2026-12-05
approved: 2026-12-05
last_confirmed: 2026-12-05
private: false
---
