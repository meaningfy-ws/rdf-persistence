# Hand-over: stage 2 to the close

Written by the lead on 2026-12-05 when stage 2 closed on `feat/scenario-map-from-markers-2`. Stage 1
merged in #842 (released in 0.32.0). A fresh session reads this note, then tasks.md 2.3 and
design.md *Delivery decisions* DD-7 to DD-9 and *Under the floor (stage 2)*.

## Where it stands

- **2.1:** develop held no hand row (`rows kept from the map: 0`). The eight `(part: …)` markers got
  `part=True` (S5, DD-7) (`evidence/equivalence.md`, *Stage 2, task 2.1*).
- **2.2:** the map is generated from `spec` markers only. Rule 2 of D-6, the re-keying, `--moved`,
  `--base`, `make refresh-map` and `mark_from_map.py` are gone. The map model lives in
  `tests/audit/map_model.py` (L3-1, L3-2), and the `check-map` row tests are fed from marked records
  (L2-1) (DD-8).
- **Gates:** `make check-all` green once on `5eb887b4c` (1,196 s). GitNexus `detect_changes`
  against develop: low risk, no flow affected.
- **Review:** the full end-of-epic review (L1, L2, L3, L4+L5) found nothing Critical, so there was
  no fix pass. Its 22 findings are listed under the floor and as four follow-up boxes in tasks.md
  *Open issues*.

## What the close does (2.3, after the stage 2 PR merges)

1. Make a branch from develop and run `openspec archive scenario-map-from-markers --yes`, then
   `make fix-spec-links`. The living `rp-developer-checks` then no longer names `refresh-map` or
   `--moved`.
2. Update the change's row in `openspec/changes/README.md` (*The review's backlog*): delivered
   (#842, the stage 2 PR), archived, and the follow-ups in its tasks.md *Open issues*.
3. Run `make check-spec`, then open the close PR on the owner's yes.
4. Offer the owner a skillery issue for `test-suite-care` (RISK-3). The skill describes a hand-built
   map, but the map is now generated from markers.

## Open branches

Since 2.2 merged, a hand row is no longer generated. B4 stage 4 and B10 stage 3 must give their new
tests `spec` markers and run `make scenario-map` before they merge (D-8). The coordinator has been
told.
