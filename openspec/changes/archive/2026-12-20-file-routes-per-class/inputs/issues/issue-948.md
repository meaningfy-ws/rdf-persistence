# #948 refactor: harden the file, dump and in-process write code of stage 5

**Why.** Stage 5's review (design.md "Stage 5 review") left these under the floor: repeated
helpers that already drift, a lookup by equality where identity is meant, a check the docs do not
name, and documented branches with no test.

**What.**

- [ ] Shared response helpers for the file and dump routes (stage 5 review, L1 S1, L4 W5, L4 W3,
  W4, S2): one `Content-Disposition` helper and header constant, one blob-delete helper taking the
  face's `log`, the family names declared once, `max_file_bytes` from the kit's limits. Why: each
  is written two to four times and already drifts.
- [ ] `lift_fixed_routes` finds the toolkit's routes by identity, as `refuse_shadowed` does, and
  the how-to says a lifted route is the consumer's, outside the toolkit's gate, moved at start-up
  only (stage 5 review, L1 S2, S3, L3 S2). Why: an equal route would move the splice point.
- [ ] The restorer's agent ceiling in the docs and a `[]` case (stage 5 review, L2 W4). Why: the
  check applies `modify` on the agent too, which no page says.
- [ ] Stage 5's untested branches (stage 5 review, L2 S1 to S4): the 409 of a dump that a deletion
  overtakes, a base64 part, TC-5.8c's `NotFound`; TC-5.7a's test lives in
  `test_kit_aggregates_with.py`. Why: each is documented behaviour with no test.
- [ ] One call of `Aggregates.write_all` for the transaction route and `KitWrites` (stage 5
  review, L3 S1). Why: two copies of the guard wiring drift.

From: split-the-api-kit (archived)



