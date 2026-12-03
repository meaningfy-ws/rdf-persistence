# Q&A record (secondary, never groomed)

Round 1, 2026-12-02. Asked by the planner, answered by the owner.

- **Q-1** (#710) Where does a consumer name a deliberate prefix binding? Options: a
  `[tool.rp-generate]` key (a new `GenerationTarget` slot) *(recommended)*; a schema annotation;
  both. **Answer: the pyproject key** → DEC-3.
- **Q-2** Risks: (1) a linkml upgrade changes the `canonical_prefixes` message the filter matches
  (mitigation: a test that lints through real linkml); (2) a consumer reads or writes `class_`.
  Options: accept as stated, not BREAKING *(recommended)*; mark it BREAKING. **Answer: mark it
  BREAKING** → DEC-5, RISK-2.
- **Q-3** Scenarios (a) to (e), unit tier, no new `.feature`. **Answer: signed off as listed** →
  DEC-6.

The #695 item's "after `module-size-and-layers`" is overridden by the owner's row 41 ("joins
it"): DEC-4 keeps `pydantic_split.py` within its ceiling, so the order no longer matters.
