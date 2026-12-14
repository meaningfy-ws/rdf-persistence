---
kind: rule
id: P-0044
type: preference
strength: default
status: dropped
scope:
  - activity:coding
when: several gated EPICs are ready to deliver at once
do: deliver them in parallel, one session per EPIC, each started from a self-contained prompt the lead writes ready to paste (no shared block to merge in), with the merge order and the rebase steps stated in it
because: the owner's stated preference
source: "2026-11-27: 'can teh delivery be done in paralle? give the parallel sesison epic prompts'; 2026-11-28: 'give me self contained prompts please'"
added: 2026-11-28
approved: 2026-11-28
last_confirmed: 2026-11-28
retired: 2026-12-14
retired_reason: covered by develop/agents.adoc (moved)
private: false
---
