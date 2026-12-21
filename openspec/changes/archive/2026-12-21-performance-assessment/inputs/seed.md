<!-- SECONDARY INPUT: preserved, never groomed. Not shaped yet: no proposal.md. -->

# Seed of performance-assessment

**Origin:** the owner's order of 2026-12-09 (`../../README.md`, § The review's backlog): "clean,
maintainable code first, then a performance assessment, then optimisations". No open change owns
the assessment. Named as an EPIC candidate by the portfolio review of 2026-12-18.

**The need:** measure the toolkit under a real load first, then fix what the measurement ranks
highest. Five open issues each hold one suspected cost; two of them wait for exactly this trigger
("a profile under load").

**Issues it takes:**

- #1052: one POST of 1,000 chapters takes 110 to 131 s, against 1.3 s at 100.
- #971: the stream of 1,226 misses its budget by 17 to 29 per cent.
- #963: no cap on the members a listing resolves for `held_by` and `not_held_by`.
- #252: the referrer guard's query costs (trigger: a profile under load).
- #125: the event stream's load items h1 to h5 (trigger: a real load).

**Not taken:** #1053 is `file-routes-per-class` task 3.4. #1051 goes with `second-store` (a
`Store` port change). #1015 stays in `react-layer-follow-ups`. #1056 (several processes) stays
trigger-gated.

**Appetite (the review's estimate):** MEDIUM, in two stages: the assessment (a load profile and a
ranked list), then the fixes the owner picks from it.

**Waits for:** `split-the-themes` (the owner's order: structure first), so that a fix lands in a
module at its final place.

**Questions for its shaping session:** which load is "real" (the consumer's sizes, or the toy's
scaled up); Fuseki or the fake store for each figure (#1052 says measure Fuseki first); whether
stage 2 is one change or one fix session per finding.
