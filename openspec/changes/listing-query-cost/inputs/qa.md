<!-- SECONDARY INPUT: the question rounds of the shaping session, 2026-12-22. Never groomed. -->

# Q&A record for listing-query-cost

Two rounds, both answered by the owner on 2026-12-22. The answers that concern the two sibling
EPICs (`event-stream-faults`, `write-path-cost`) are kept here, because this session asked them.

## Round 1

## Q: Which findings of the performance assessment should the fixes cover?
- Asked because: the assessment ranked three findings and left others unranked.
- Answer: all of it: the three ranked findings, the two #125 stream faults, and the #252 figures to
  watch (the referrers page and the refused cascade).
- → DEC-1 (the part that belongs to this EPIC)

## Q: How should the #963 `held_by` and `not_held_by` listings be bounded?
- Asked because: #963 asks for a cap with a 400 problem; a filter inside the query is the other way.
- Answer: filter in the query, so large collections keep working.
- → DEC-2

## Q: What should be done about the #971 stream, over budget since `25291d760`?
- Asked because: the commit is a correctness fix, so a revert is not a fix.
- Answer: fix, with a re-baseline as the fallback; the correctness fix is never reverted.
- → DEC-4

## Q: What should happen to #1052 (a `POST` of 1,000 chapters)?
- Asked because: on Fuseki it is not a finding by the assessment's rule.
- Answer: take it into the fixes: SHACL validation and JSON-LD framing of the response.
- → `write-path-cost` (a sibling EPIC, not this one)

## Round 2

## Q: How should the four concerns be cut into EPICs?
- Asked because: round 1 widened the scope to listing queries, stream faults and the write path.
- Answer: three EPICs in parallel: `listing-query-cost` (MEDIUM), `event-stream-faults` (SMALL),
  `write-path-cost` (MEDIUM). This session shapes `listing-query-cost`; the other two are named on
  the roadmap as seeds.
- → DEC-1

## Q: What counts as fixed for the costs with no budget?
- Asked because: the referrers page, the refused cascade and the 1,000-chapter write have none, and
  no figure may be invented.
- Answer: the referrers page takes the existing page budget (300 ms median) at 10,000. The cascade
  and the write count as fixed when the cost the profile named is removed and three before and
  after runs do not overlap; the after figure plus headroom becomes a new budget test.
- → DEC-5

## Q: How far may the write-path work go on SHACL validation?
- Asked because: the assessment's no-gos and `robustness-at-run-time` DEC-4 left validation alone.
- Answer: cheaper, same verdicts; an invariant test proves the same report for every fixture. This
  overrules the earlier no-go on the record.
- → `write-path-cost` (a sibling EPIC, not this one)

## Q: Are the four invariants and the one risk right?
- Asked because: the method asks which facts must stay true and what could go wrong.
- The invariants put to the owner: (1) a filtered listing returns the same items, order and count
  as today; (2) a caller never sees or counts a member they may not read; (3) every committed
  activity reaches an open stream once and in order, also while the bus is down, and a stream ends
  at shutdown; (4) the #971 correctness fix is never reverted. The risk: the shared machine is
  loaded, so figures are noisy; before and after in one session, three runs, ranges must not
  overlap.
- Answer: right, and the final figures must also be taken on a quiet machine before acceptance.
- → DEC-6, RISK-1; invariants 1, 2 and 4 belong to this EPIC, invariant 3 to `event-stream-faults`

## Assumed, not asked (the lead's choices, open to the owner's overrule)

- A-1: the readability of a member can be decided inside the query from the same visible graphs the
  listing already uses. If it cannot, the PLAN stops and returns to the owner (DEC-2).
- A-2: the delete's opening of a collaboration (#252, first item) is left as it is: the profile
  measured 5 to 15 ms of a 150 to 310 ms delete and called it "not a cost" (no-go).
- A-3: the size of 100,000 is tried and reported, but is not a criterion (DEC-5).
