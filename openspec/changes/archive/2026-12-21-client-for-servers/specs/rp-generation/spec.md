## MODIFIED Requirements

### Requirement: A TypeScript target may hold the client runtime

An entry that sets `typescript-client = true` SHALL get `rp_client.ts`, the client runtime, and
`rp_client_fake.ts`, its test fake, in its TypeScript folder; an entry that sets `typescript-client`
to a folder path, relative to the folder of the `pyproject.toml` with the form of `typescript`,
SHALL get them in that folder instead. Both files SHALL be written the same on every run and not
exported from `index.ts`. The key SHALL be refused, before any step runs, on an entry without
`typescript`, on an entry that does not hold `rp_service.ts` when several entries write TypeScript,
on more than one entry, and when its folder path is not a relative path. Without the key nothing a
target writes SHALL change. The module names `rp_client` and `rp_client_fake` SHALL be reserved.

#### Scenario: the toy asks for the runtime
- **GIVEN** the toy's domain entry with `typescript-client = true`
- **WHEN** `rp-generate` runs twice
- **THEN** its folder holds the same `rp_client.ts` and `rp_client_fake.ts` both times, beside
  `rp_service.ts`, and `index.ts` names neither

#### Scenario: the key on the wrong entry
- **GIVEN** two TypeScript entries, the first owning the toolkit's TypeScript
- **WHEN** the second sets `typescript-client = true` and `rp-generate` runs
- **THEN** it fails before writing anything, naming the second entry and `toolkit-typescript`

#### Scenario: no key, no change
- **GIVEN** a consumer that does not set `typescript-client`
- **WHEN** `rp-generate` runs
- **THEN** it writes the same files as before this change

#### Scenario: the runtime in a folder of its own
- **GIVEN** an entry with `typescript = "web/src/domain/generated"` and
  `typescript-client = "web/src/adapters/api/generated"`
- **WHEN** `rp-generate` runs
- **THEN** `rp_client.ts` and `rp_client_fake.ts` are in `web/src/adapters/api/generated`, the
  TypeScript folder holds neither, and the entry's manifest lists both at their new place

#### Scenario: the runtime moved from the TypeScript folder
- **GIVEN** a project generated with `typescript-client = true`
- **WHEN** the key becomes a folder path and `rp-generate` runs again
- **THEN** the files are written in the new folder and the copies the previous run wrote in the
  TypeScript folder are deleted

#### Scenario: a folder that is not a relative path
- **GIVEN** an entry with `typescript-client` set to `/abs/folder`, `../outside` or `""`
- **WHEN** `rp-generate` runs
- **THEN** it fails before writing anything, naming the entry and `typescript-client`

### Requirement: A TypeScript target may hold the React layer

An entry that sets `react-layer = true` SHALL get the folder `rp_react/`, the generic React layer, in
the folder that receives its `rp_client.ts`, the same on every run, the same for every model but
for the path its modules import `rp_service` by, and not exported from `index.ts`. The key SHALL be
refused, before any step runs, on an entry without `typescript-client`. Without the key nothing a
target writes SHALL change. The module name `rp_react` SHALL be reserved.

#### Scenario: the toy asks for the layer
- **GIVEN** the toy's domain entry with `typescript-client = true` and `react-layer = true`
- **WHEN** `rp-generate` runs twice
- **THEN** its folder holds the same `rp_react/` both times, beside `rp_client.ts`, and `index.ts`
  does not name it

#### Scenario: the layer without the client
- **GIVEN** an entry with `react-layer = true` and no `typescript-client`
- **WHEN** `rp-generate` runs
- **THEN** it fails before writing anything, naming the entry and `typescript-client`

#### Scenario: the layer follows the client's folder
- **GIVEN** an entry with `typescript = "web/src/domain/generated"`,
  `typescript-client = "web/src/adapters/api/generated"` and `react-layer = true`
- **WHEN** `rp-generate` runs
- **THEN** `rp_react/` is in `web/src/adapters/api/generated`, its modules import `"../rp_client"`
  as before and `"../../../../domain/generated/rp_service"` in place of `"../rp_service"`
