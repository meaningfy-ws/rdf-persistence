# Acceptance: uml-converter-followups

**Demo: not owed (skip recorded by the lead, 2026-12-01).** The change delivers and changes no use
case: `rp-uml-import` holds unchanged and the converter's output is byte-identical (proposal.md,
*Capabilities*). The proof is the 16 characterisation goldens and `test_uml_golden.py`, untouched
and green on every stage's `make check-all` and CI (PRs #618, #622 to #628).

The one consumer-visible change is the reader's import path,
`rdf_persistence_generation.uml.adapters.qea.read_qea` (DEC-10), announced in `CHANGELOG.md`
(*Unreleased*, *Changed*) and the how-to.
