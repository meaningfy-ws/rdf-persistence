# Sign-off: generation-across-targets

DEC-1 to DEC-8, RISK-1 to RISK-7 and Q-10 decided by the owner on 2026-12-01, as recommended
("all as recommended"). Q-10: (c), `--reset-lock` is refused when a migration file exists, and a
target must declare `reseeds = true` before it may reset.

The owner signed off the scenarios the same day: `features/generation_across_targets.feature`
and the spec deltas of `rp-generation`, `rp-schema-migrations` and `rp-uml-import`. The breaking
clause (an IRI clash inside one target is refused too) is part of that sign-off.
