# Acceptance: uml-converter-restructure

**Not offered (2026-11-30, the lead).** The EPIC delivers and changes no use case. It restructures
`rdf_persistence_generation/uml/` and keeps the converter's output byte-identical (No-gos,
DEC-10), so there is no use case to demonstrate. The proof is verification:

- the characterisation goldens recorded before each move (S1, S2, sharpened in task 2.0);
- `make check-generated` green at each stage close;
- `make check-all` green before each PR and after each fix pass (PRs #580, #585, #589).

The owner may still ask for a walkthrough.
