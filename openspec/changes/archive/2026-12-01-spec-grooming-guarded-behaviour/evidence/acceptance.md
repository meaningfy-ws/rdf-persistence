# Acceptance of spec-grooming-guarded-behaviour

Not offered (lead, 2026-12-01): the change delivers and changes no use case. It states behaviour
the tests already guarded and moves test-control requirements between two capabilities; no code,
test or generated file changed (proposal, No-gos). The proof is the strict validation,
`make check-map` before and after the archive, and the checker's two stage checks (#657, #658).
