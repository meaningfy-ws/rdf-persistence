# Docs owed: floor-behaviour-fixes

Updated in the change's own PRs (no docs stage needed):
- `architecture/api.adoc`, `user-manual/access.adoc`: the refusal components (PD-7, F6).
- `architecture/data-flows.adoc`: `GuardContext` names the absence guard (235-k).
- `user-manual/test.adoc` "Hear a commit": the follower wait as code (PD-18).
- `howto/reference-collections.adoc`: the member-class race and "k counts the shortest way back".
- CHANGELOG `[Unreleased]`: stage 1 and stage 2 lines, BREAKING for 252-d.

Owed, not written (under the floor, stage 1 review):
- F2 `architecture/generation.adoc:254-260, :415-417` do not show E-2's new failure text
  (`<module> names python_package <pkg>, whose target <root> does not generate it`). Trigger: the
  next change that touches E-2 or that page.

No new page, so `questions.adoc` is unchanged.
