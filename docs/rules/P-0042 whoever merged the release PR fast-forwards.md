---
kind: rule
id: P-0042
type: constraint
strength: default
status: dropped
scope:
  - activity:delivery
when: a release is cut (release-please tags vX.Y.Z on develop)
do: whoever merged the release PR fast-forwards main to the release tag by hand (git push origin vX.Y.Z^{commit}:refs/heads/main) once the release build is green; no workflow job moves main, since GITHUB_TOKEN cannot push workflow-file changes and the owner chose no extra credential
because: main must always show the last release, and the owner keeps the move manual rather than add a token with workflow rights
source: "2026-11-28: the owner chose 'Keep it manual' for moving main forward at release"
added: 2026-11-28
approved: 2026-11-28
last_confirmed: 2026-11-28
retired: 2026-12-17
retired_reason: covered by the release steps in develop/index.adoc; groomed 2026-12-17
private: false
---
