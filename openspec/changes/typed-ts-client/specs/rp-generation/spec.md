## ADDED Requirements

### Requirement: A TypeScript target may hold the client runtime

An entry that sets `typescript-client = true` SHALL get `rp_client.ts`, the client runtime, in its
TypeScript folder, written the same on every run and not exported from `index.ts`. The key SHALL be
refused, before any step runs, on an entry without `typescript`, on an entry that does not hold
`rp_service.ts` when several entries write TypeScript, and on more than one entry. Without the key
nothing a target writes SHALL change. The module name `rp_client` SHALL be reserved.

#### Scenario: the toy asks for the runtime
- **GIVEN** the toy's domain entry with `typescript-client = true`
- **WHEN** `rp-generate` runs twice
- **THEN** its folder holds the same `rp_client.ts` both times, beside `rp_service.ts`, and
  `index.ts` does not name it

#### Scenario: the key on the wrong entry
- **GIVEN** two TypeScript entries, the first owning the toolkit's TypeScript
- **WHEN** the second sets `typescript-client = true` and `rp-generate` runs
- **THEN** it fails before writing anything, naming the second entry and `toolkit-typescript`

#### Scenario: no key, no change
- **GIVEN** a consumer that does not set `typescript-client`
- **WHEN** `rp-generate` runs
- **THEN** it writes the same files as before this change
