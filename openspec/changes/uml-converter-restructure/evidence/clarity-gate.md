# Clarity gate: uml-converter-restructure PLAN

run 1 (fresh reviewer), 2026-11-30, 8.08/10, fail
(actionability 8.5, specificity 8.0, consistency 7.5, structure 8.5, disambiguation 8.0,
reference clarity 7.5)

Eighteen gaps, each checked against the code at 6d5187e5, all revised in the PLAN: 1.4 ran beside
1.3 but needs its module; two PD-7 indexes had to keep the first match; the enumeration map's
build site; `_MINIMUM`/`_MAXIMUM` and `_cardinality_text` unplaced; PD-3's import order
incomplete; the wrong list of test files importing `slots.py`; PD-5 ambiguous on
`_is_converted`; the golden count; new stage-2 modules falling outside the purity lists; a
manual red check not written as a check (dropped for PD-8's automated (a) to (c)); S7's
"assigns" undefined; "S6" naming two things; `fill_inside`'s filters; PD-2's importer list;
tasks without anchors; the manifest rule wording; `design.md` over budget.

run 2 (same reviewer, the 18 gaps only), 2026-11-30, 9.11/10, pass
(actionability 9.3, specificity 9.0, consistency 9.2, structure 8.8, disambiguation 9.0,
reference clarity 9.3)

Seventeen gaps fixed, one partly. Folded in after the run, no re-gate (R-0005): the
`typed_attributes` case "two enumerations of one label" dropped (it raises a name clash, so it
pins nothing; PD-7's first-match rule and review cover it); `MANY` made public in
`multiplicity.py` (PD-3's own rule); four budget cuts (PD-5's restated expression, an
anti-pattern row repeating PD-7, the risks to one line each).

Accepted gap, accepted by the owner on 2026-11-30 (`signoff.md`), no re-run: `design.md` is 14.8 KB against the 12 KB MEDIUM budget
(`design-budgets.json`), as `session-and-converter-structure`'s was (17 KB). The PD-3, PD-7 and
PD-9 tables carry it; cutting them would move the symbol lists into the builders' briefs.
