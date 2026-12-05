<!-- SECONDARY INPUT: preserved, never groomed. -->

# Questions and answers of model-extension

One round, asked by the lead on the planner's behalf; the developer answered on 2026-12-05. Each
answer is the recommended option. The questions as asked are in the planner's report; the evidence
is in [recheck.md](recheck.md).

| Question | Options | Answer (the developer) | Decision |
|---|---|---|---|
| Q-23 How a consumer extends a toolkit class | (a) a declared extension (subclass, same class IRI, `rp_extends`, optional slots); (b) move such links into the toolkit; (c) defer until a consumer names a link | **(a), built now in stage 3.** The developer chose it over deferring (c), knowing that no target link needs it today (the re-check finds none left once the anchor lands) | DEC-7 to DEC-10 |
| Q-24 The tenant as a first-class concept | (a) yes, as modelled; (b) policy only | **(a)**; no work in this EPIC | DEC-11 |
| Q-B12-1 Where the comment's anchor sits | (a) `rp:anchor` to an `oa:SpecificResource` with source and selector, `oa:hasTarget` unchanged; (b) `hasTarget` becomes the specific resource (migration); (c) selector on the annotation | **(a)** | DEC-1 to DEC-3 |
| Q-B12-2 The files' W3C form | (a) keep predicates, add LinkML mappings rendered in the reference; (b) DCAT terms with a 3 → 4 migration; (c) nothing | **(a)** | DEC-4 |
| Q-B12-3 Compact IRIs on write | (a) expand at commit with the listing's rule; (b) refuse; (c) document only | **(a)** | DEC-5 |

The todos of `tasks.md` § Open issues stay as written.
