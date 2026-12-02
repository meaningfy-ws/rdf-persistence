# Attack on the PLAN of tenant-prefix-registry

Planner, inline, 2026-12-01, before the self-check. Each counterexample: the input, state or order
of events under which the PLAN fails, and what it became.

| # | Counterexample | Outcome |
|---|---|---|
| A1 | **The sinking assumption:** the tenant-scoped key holds for a toolkit-written class. Checked: `aggregate_keys(view)` (`schema_structure.py:653-673`) takes every keyed root of the view outside the system database, `rp_writes` not consulted; `tenancy.py:189` gives it to every kit session. It holds. But `fake_session` defaults to `keys=()` (`testkit/fakes.py:541`): a keyless session stores a prefix twice | E10 (fail loud on read), RISK-6, D-6's docstring, task 1.3 builds its session with the keys |
| A2 | Both fields wrong in one body: which field is named? | D-3: `prefix_name` first; task 1.3 tests it |
| A3 | Patterns on the request body would turn E1/E2 into the parser's 400 without a field | D-2: the body has no pattern; anti-pattern row; task 2.1 tests `a.` is taken by the body |
| A4 | Two people rename A→B and B→A at once | the key guard runs in each commit; one 409 `prefix-taken` or 409 `conflict`; T7 covers the concurrent create on Fuseki |
| A5 | An `{id}` of another aggregate class (or another tenant's IRI shape) on `PUT`/`DELETE` | D-3 resolve: `iris.aggregate` then `heads` must name `rp:PrefixDeclaration`, else 404 (E6) |
| A6 | A `\U` escape for the astral range of `PN_CHARS_BASE` breaks the ECMAScript regex of a consumer's generated JSON Schema | D-1: BMP only, accepted as RISK-3, put to the owner (task 0.0) |
| A7 | YAML double quotes would decode `À` before the generator sees it | plan-detail §1: single-quoted YAML; either form compiles the same in Python, the single quotes keep the schema readable as a pattern |
| A8 | The consumer does not import the module and its job silently resolves nothing | DEC-10, E8, RISK-5 |
| A9 | The generic router or a consumer write rule also writes the class | `served_roots` leaves `rp_writes: toolkit` out (PD-11); no consumer rule runs on these writes (DEC-5) |
| A10 | `router.py`/`collaboration.py`/`problems.py` past a ceiling if `module-size-and-layers` merged | RISK-1; new code in new modules; the tasks raise the ceilings in their own diff |
| A11 | A dump/restore drops the declarations | not so: the dump holds every named graph of the tenant database (`tenant_dump.py:3-4`); no task |
| A12 | Adding the module breaks a consumer's schema lock | adding a class is additive (`rp-schema-migrations`, "A schema change that stored data must follow…"); D-1 states it |
| A13 | `é` sent in NFC and in NFD are two prefixes | accepted: prefixes are compared as sent (spec "Prefixes SHALL be compared as sent"); no normalisation |
| A14 | One undecodable stored graph blocks every read of the mapping | accepted as E9 (fail loud); a skip would hide data loss and bring back false findings |
