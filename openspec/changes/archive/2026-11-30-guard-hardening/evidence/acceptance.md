# Acceptance: guard-hardening

**Skipped**, 2026-11-30, by the owner. The demo (the six signed-off scenarios of
`features/guard_hardening.feature`: the two nesting races, the cascade race, a Python cascade over
a service-written member, the 413 before any member is read, a hand-built context that fails
closed) was offered after the last build stage; the owner asked to skip it and archive. SMALL
appetite: the demo may be skipped.

What stands in for it: every scenario is proven by its test (T1 to T7, `design.md#tests`), red
first where a race or a refusal was new (T2, T5, T6, T7, and FR-1's test), T4 on Fuseki.
`make check-all` and `make test-containers` green on stage 1's merged code (#566) and on stage
2's fix-pass head `93ff409b` (#571), merged on the local gates at the owner's request (D-9).
