# Cold read of howto/graphql-client.adoc

Working folder: `~/.cache/rp-stage4/reader/toy-library/`.

## Before you start
- `node --version`: exit 0, `v25.8.1` (page asks for Node 24).
- `npx -y -p node@24 -- node -p 'process.version+" "+process.execPath'`: exit 0, `v24.24.0`. That binary's folder was prefixed to PATH for every npm, npx and node command below. npm is the machine's 11.11.0.
- The first look found the folder still being installed (coordinator confirmed). One combined command (uv add, app.py edit, schema print) was then refused whole by this machine's shell-edit hook. Nothing in it ran. Restarted from step 1. Neither is a page finding.
- Port 8000: free.

## 1. Switch GraphQL on
- `uv add 'rdf-persistence[graphql]'`: exit 0, `+ graphql-core==3.3.2`; the dependency in pyproject.toml became `"rdf-persistence[graphql]"`. `[tool.uv.sources]` unchanged.
- app.py: changed the import and added the `toolkit=ToolkitSettings(...)` argument, as printed.

## 2. Print the schema
- `mkdir web`: exit 0.
- `uv run rp-graphql-schema app:kit --out web/schema.graphql`: exit 0, no output, 115 lines, 1961 bytes.

## 3. Set up the generator
- `cd web && npm init -y`: exit 0.
- `npm pkg set type=module`: exit 0.
- `npm install --save-dev --save-exact ...` (as printed): exit 0, 278 packages; warns `node-domexception` deprecated and `3 moderate severity vulnerabilities`.
- Wrote codegen.ts, operations.graphql, tsconfig.json, src/call.ts as printed.

## 4. Generate and compile
- `npx graphql-codegen --config codegen.ts`: exit 0; wrote src/gql/ (4 files).
- `npx tsc --noEmit`: exit 0, prints nothing.
- Misspelt `lable` in operations.graphql (the first `label`, in `items`): codegen exit 1, src/gql unchanged (checksums OK):
  `GraphQL Document Validation failed with 1 errors; Error 0: Cannot query field "lable" on type "Book". Did you mean "label"? at ~/.cache/rp-stage4/reader/toy-library/web/operations.graphql:4:24` ... `no files were generated`
- File restored.
- `book.lable` in call.ts: tsc exit 2, identical to the page, character for character:
  `src/call.ts(26,60): error TS2551: Property 'lable' does not exist on type '{ id: string; version: string; label: string | null; author: string[] | null; }'. Did you mean 'label'?`
- File restored; tsc exit 0.

## 5. Call the service
- `uv run python app.py` (background): listening on 127.0.0.1:8000, PID 3606400.
- `ADA=$(uv run python sign_token.py ada)`: `<token>`.
- curl POST /libraries: `LIB=/libraries/65971628-1d1f-4943-8215-7c33ee38987d` (echo added by me).
- curl POST $LIB/books: exit 0.
- `cd web; GRAPHQL_URL=... TOKEN=<token> node src/call.ts`: exit 0
  ```
  total: 1
  Dune [ 'Frank Herbert' ]
  ```
- Server stopped with `kill 3606400`; port free. No 4xx/5xx or error lines in its log.

## When the model changes
- Printed the schema a second time: exit 0; `cmp` with the first copy: exit 0 (same bytes).
- codegen exit 0, tsc exit 0, src/gql unchanged.
- Not tried: an actual model change, and the CI `git diff` (the folder is not a git repository).

## Left behind
toy-library holds the page's result (app.py, pyproject.toml, uv.lock changed; web/ added). My helper copies were removed.
