SHELL = /bin/bash -o pipefail

# A failed recipe must not leave a half-written tar that later looks up to date.
.DELETE_ON_ERROR:

BUILD_PRINT     = \e[1;34m
END_BUILD_PRINT = \e[0m

ICON_DONE     = [done]
ICON_ERROR    = [x]
ICON_WARNING  = [!]
ICON_PROGRESS = [-]

# No-src layout: the top-level package lives at the repo root.
REPO_ROOT    = $(shell pwd)
PACKAGE_NAME = rdf_persistence
GENERATOR_NAME = rdf_persistence_generation
# The test control (run_queue, selection_data, changed_tests, wide_run) is a workspace member of its own,
# `test-control/rdf_persistence_test_control` (robustness-at-run-time D-7, DD-8).
TEST_CONTROL_DIR = test-control
TEST_CONTROL_NAME = rdf_persistence_test_control
TEST_PATH    = $(REPO_ROOT)/tests
PYTHON_PATHS = $(PACKAGE_NAME) $(GENERATOR_NAME) $(TEST_CONTROL_DIR) $(TEST_PATH) $(REPO_ROOT)/docs/tools $(REPO_ROOT)/examples
BUILD_PATH   = $(REPO_ROOT)/dist

# The release version: VERSION is the one source; release-please writes it and mirrors it into
# pyproject.toml and uv.lock, and check-version fails when they drift.
VERSION = $(shell cat $(REPO_ROOT)/VERSION)

# The Fuseki test image: built from the compose file and the fuseki/ files next to it, saved as a
# tar (CI caches the tar).
FUSEKI_COMPOSE   = $(REPO_ROOT)/rdf_persistence/testkit/containers/compose.yaml
FUSEKI_IMAGE_TAR = $(REPO_ROOT)/temp/fuseki-image.tar

# Coverage flags — appended only in coverage-aware targets, never in pytest.ini.
# `make test-containers` drops the floor to zero (PD-16).
# The library's lanes measure `rdf_persistence` alone and the generator's lane `rdf_persistence_generation`
# alone, each against its own pyramid (generator-package PD-10). `make test-containers` measures both.
COV_FLAGS = --cov=$(PACKAGE_NAME) --cov=$(TEST_CONTROL_NAME) \
            --cov-report=xml:$(REPO_ROOT)/coverage.xml \
            --cov-fail-under=80
GENERATOR_COV_FLAGS = --cov=$(GENERATOR_NAME) \
                      --cov-report=xml:$(REPO_ROOT)/coverage-generator.xml \
                      --cov-fail-under=80

# The git ref `check-integrity` and `check-fit` read the changed files against: the remote develop
# where it exists, as a worktree's local one falls behind. `test-changed` takes only a BASE you pass
# (its own default is develop).
BASE ?= $(if $(shell git rev-parse --verify --quiet refs/remotes/origin/develop 2>/dev/null),origin/develop,develop)

# Shared checks (Semgrep rules, ls-lint, checkmake) fetched from skillery at one pin.
# Raise the pin by hand; the tool versions move together with scripts/quality/semgrep.lock and
# scripts/quality/tools.sha256.
QUALITY_VERSION   = v6.0.1
# scripts/quality/external_sources.py assumes QUALITY_DIR is .quality.
QUALITY_DIR       = .quality
SEMGREP_VERSION   = 1.185.0
LS_LINT_VERSION   = 2.3.2
CHECKMAKE_VERSION = 0.3.2
# The spine check (CI runs it too).
OPENSPEC_VERSION  = 2.4.2

QUALITY_OS   = $(shell uname -s | tr '[:upper:]' '[:lower:]')
QUALITY_ARCH = $(shell uname -m | sed -e 's/x86_64/amd64/' -e 's/aarch64/arm64/')
# Outside git Semgrep takes each scanned folder as the root, so a rule that includes or excludes tests/
# never matches it. In git, --project-root would make Semgrep scan the git-ignored files.
SEMGREP      = "$(QUALITY_DIR)/venv/bin/semgrep" scan --metrics=off --quiet $(if $(shell git rev-parse --show-toplevel 2>/dev/null),,--project-root .)
LS_LINT      = "$(QUALITY_DIR)/bin/ls-lint-$(LS_LINT_VERSION)-$(QUALITY_OS)-$(QUALITY_ARCH)"
CHECKMAKE    = "$(QUALITY_DIR)/bin/checkmake-$(CHECKMAKE_VERSION)-$(QUALITY_OS)-$(QUALITY_ARCH)"
# Semgrep fails on these; on tests/ it only reports, into the file, so its findings stay out of the output.
SEMGREP_GATED        = $(PACKAGE_NAME) $(GENERATOR_NAME) $(TEST_CONTROL_DIR)
SEMGREP_TESTS_REPORT = temp/semgrep-tests.txt

# get-tool(name, version, url): save the binary under tool-version-os-arch unless it is there, and
# verify it on every run against scripts/quality/tools.sha256; no line for this platform, a failed
# download or a wrong sum fails naming the cause, and the last two leave no file.
define get-tool
f="$(QUALITY_DIR)/bin/$(1)-$(2)-$(QUALITY_OS)-$(QUALITY_ARCH)"; n=$$(basename "$$f"); \
grep -q "  $$n$$" scripts/quality/tools.sha256 || { echo "$(ICON_ERROR) no checksum for $(1) $(2) on $(QUALITY_OS)-$(QUALITY_ARCH)"; exit 1; }; \
[ -x "$$f" ] || curl -fsSL -o "$$f" $(3) \
  || { rm -f "$$f"; echo "$(ICON_ERROR) cannot download $(1) $(2) for $(QUALITY_OS)-$(QUALITY_ARCH)"; exit 1; }; \
grep "  $$n$$" scripts/quality/tools.sha256 | (cd "$(QUALITY_DIR)/bin" && shasum -a 256 -c - >/dev/null) \
  || { rm -f "$$f"; echo "$(ICON_ERROR) $(1) $(2) checksum mismatch on $(QUALITY_OS)-$(QUALITY_ARCH)"; exit 1; }; \
chmod +x "$$f"
endef

# Where the LinkML model of the shared model targets lives (ours are in the packages: make generate).
MODEL_DIR ?= architecture/model
# The schema `generate-models` and `check-models` read; both write and compare $(MODEL_DIR)/generated/.
MODEL_SCHEMA ?= $(MODEL_DIR)/schema.yaml
PYDANTIC_FLAGS ?= --meta None

# A project's own generators and its ruff pass, run after the four below: one shell command that
# writes into the folder $(1), for example into $(1)/neo4j/. Chain several with && \.
define model-extra
endef

# Every generated file of the model, written into the folder $(1).
define model-files
uv run gen-pydantic $(PYDANTIC_FLAGS) $(MODEL_SCHEMA) > "$(1)/model.py" && \
uv run gen-json-schema $(MODEL_SCHEMA) > "$(1)/schema.json" && \
uv run gen-owl $(MODEL_SCHEMA) > "$(1)/owl.ttl" && \
uv run gen-shacl $(MODEL_SCHEMA) > "$(1)/shacl.ttl" $(if $(strip $(call model-extra,$(1))),&& $(call model-extra,$(1)))
endef

# .importlinter is derived from components.csv once a component has a package (hand-written until then).
DERIVE = python3 scripts/quality/derive_importlinter.py \
         architecture/modules/architecture/examples/components.csv $(PACKAGE_NAME) $(REPO_ROOT)/.importlinter

# The reading of the architecture page: `check-records` checks it, `page-read` writes it.
PAGE_READ_BACK = openspec/architecture-read-back.txt
RECORDS_BASE ?= https://example.org/rdf-persistence/architecture/

# Where `check-setup` reads the current scaffold from.
SETUP_MANIFEST_URL ?= https://raw.githubusercontent.com/meaningfy-ws/skillery/releases/quality/setup-manifest.json

# The unit lane never collects the container tests, so it runs without testcontainers (PD-16).
# The generator's e2e conftest registers the container plugin whenever a session collects it (D-27).
GENERATOR_E2E = --ignore=$(TEST_PATH)/generator/e2e
UNIT_LANE = --ignore=$(TEST_PATH)/integration --ignore=$(TEST_PATH)/e2e --ignore=$(TEST_PATH)/perf $(GENERATOR_E2E)
# The library's lanes leave the generator's pyramid to `make test-generator`.
LIBRARY_LANE = $(UNIT_LANE) --ignore=$(TEST_PATH)/generator

# Every parallel lane distributes by xdist_group, and every lane leaves the quarantined tests out
# (tests/unit/tooling/test_lanes.py checks both).
#
# The heavy lanes queue on the machine and size their workers there (agent-test-control PD-2, PD-3):
# `-n @workers` is replaced by the testkit's run_queue once it holds the lock; PYTEST_N=<n> fixes the count.
# CI runners have no contention: they run plain pytest and count the workers when a lane needs them.
ifdef CI
PYTEST = uv run pytest
SEED_RUN = uv run
# Recursive, so only a target that runs workers counts them; no uv (a lint-only job) leaves it empty
# and xdist decides (test-control-testkit PD-8).
PYTEST_N ?= $(shell uv run --no-sync python -m rdf_persistence_test_control.run_queue --workers 2>/dev/null)
else
PYTEST = uv run python -m rdf_persistence_test_control.run_queue -- pytest
SEED_RUN = uv run python -m rdf_persistence_test_control.run_queue --
# The queue's core slots follow the worker count; empty means the queue sizes them itself (test-queue-core-slots PD-8).
# PYTEST_N=0 means no xdist, which still holds one slot.
export TEST_QUEUE_SLOTS = $(if $(filter 0,$(PYTEST_N)),1,$(PYTEST_N))
endif
# The container lane takes CONTAINERS_MIN to CONTAINERS_MAX workers, a stack each, sized at start by the
# free slots and memory; CONTAINERS_N=<n> fixes it (test-queue-core-slots D-12). CI runs plain pytest:
# the minimum.
CONTAINERS_MIN ?= 2
CONTAINERS_MAX ?= 6
ifdef CONTAINERS_N
CONTAINERS_MIN = $(CONTAINERS_N)
CONTAINERS_MAX = $(CONTAINERS_N)
endif
CONTAINERS_WORKERS = $(if $(CI),$(CONTAINERS_MIN),@workers)
PARALLEL      = -n $(or $(PYTEST_N),$(if $(CI),auto,@workers)) --dist loadgroup
NOT_QUARANTINE = and not quarantine
# MAXFAIL=<n> stops a lane after n failures; check-all sets it so a broken lane fails early.
MAXFAIL_FLAGS = $(if $(MAXFAIL),--maxfail=$(MAXFAIL))
# In CI the nightly lanes print each test's name as it ends, so a cancelled job still names its failures.
NAME_FLAGS = $(if $(CI),-vv)
# A parity test takes up to 128 s on a slow CI runner; everywhere else pytest.ini's 120 s holds.
FEATURE_TIMEOUT = $(if $(CI),--timeout=300)
# The structural guards: cheap tests that catch a layout or size mistake in seconds. check-guards
# runs them first; the unit lane runs them again. Add a file here when it guards the tree's shape.
GUARD_TESTS = $(addprefix $(TEST_PATH)/unit/, \
	tooling/test_module_size.py \
	package/test_theme_layout.py \
	package/test_theme_contracts.py \
	package/test_public_surface.py \
	package/test_no_old_module_paths.py)

# The nightly workflow runs the fast unit lane in SPLITS shards balanced by the durations in .test_durations
# (pytest-split; `make test-durations` refreshes them). A shard keeps its coverage data and has no
# floor; `make coverage-combine` checks the floor on the union. The nightly matrix lists 1..SPLITS.
SPLITS      = 8
SHARD_FLAGS = --splits $(SPLITS) --group $(GROUP) --splitting-algorithm least_duration --cov-fail-under=0
# `make test-generator-ci` splits the generator's tests into GENERATOR_SPLITS groups balanced by the
# durations; no workflow calls it now (the nightly runs `make test-generator`).
GENERATOR_SPLITS = 3
# The nightly workflow splits the feature tests into FEATURE_SPLITS groups balanced by the durations; its
# matrix lists 1..FEATURE_SPLITS, and `make coverage-combine-feature` checks the 50 % floor once.
FEATURE_SPLITS = 3
# STORE_DURATIONS=<name> makes test-unit-ci, test-feature-ci and test-generator record their durations
# (pytest-split) into temp/durations/<name>.json, pass or fail; `make test-durations` runs the three and
# `make durations-combine` merges the files onto .test_durations. The marker tells a run that wrote
# .test_durations from one that died before writing it, so a stale file is never copied.
RECORD_FLAGS = $(if $(STORE_DURATIONS),--store-durations --clean-durations)
# DROP_GONE drops the ids of test files that no longer exist: from the merge, and from the restored
# cache before a lane runs, since the cache may be older than the checkout.
DROP_GONE    = find tests -name '*.py' | jq --rawfile files /dev/stdin '($$files / "\n" | INDEX(.)) as $$kept | with_entries(select($$kept[.key / "::" | first]))' .test_durations > temp/durations.kept && mv temp/durations.kept .test_durations
RECORD_START = $(if $(STORE_DURATIONS),mkdir -p temp/durations; $(DROP_GONE); touch temp/durations/.$(STORE_DURATIONS).start; )
RECORD_COPY  = $(if $(STORE_DURATIONS),; rc=$$?; [ .test_durations -nt temp/durations/.$(STORE_DURATIONS).start ] && cp .test_durations temp/durations/$(STORE_DURATIONS).json; exit $$rc)

# The tests `make profile-tests` times; narrow it, e.g. to the lane without the slow tests.
PROFILE_MARK ?= unit or feature

.DEFAULT_GOAL := help

include test-targets.mk

#-----------------------------------------------------------------------------
# Help — auto-generated from `## ` comments on targets.
#-----------------------------------------------------------------------------
.PHONY: help
help: ## Display available targets
	@ echo -e "$(BUILD_PRINT)Available targets:$(END_BUILD_PRINT)"
	@ grep -hE '^[a-zA-Z0-9_-]+:.*?## .*$$' $(MAKEFILE_LIST) \
		| sort \
		| awk 'BEGIN {FS = ":.*?## "}; {printf "  \033[36m%-22s\033[0m %s\n", $$1, $$2}'

#-----------------------------------------------------------------------------
# Install / build (mutating)
#-----------------------------------------------------------------------------
.PHONY: install-uv install worktree-setup lock generate check-freshness check-generated refresh-snapshot refresh-surface refresh-golden refresh-served-golden refresh-term-models-golden scenario-map roadmap build

install-uv: ## Install uv if not present
	@ command -v uv >/dev/null || curl -LsSf https://astral.sh/uv/install.sh | sh

install: install-uv ## Install project dependencies (all groups and extras; does NOT lock)
	@ echo -e "$(BUILD_PRINT)$(ICON_PROGRESS) Installing dependencies$(END_BUILD_PRINT)"
	@ uv sync --all-extras
	@ echo -e "$(BUILD_PRINT)$(ICON_DONE) Dependencies installed$(END_BUILD_PRINT)"

worktree-setup: install ## Prepare a new worktree (Orca's repo setup command): its own environment, so tests run its code

.PHONY: install-lint install-checks

install-lint: install-uv ## Install only the lint group (what CI's lint job needs; run with UV_NO_SYNC=1 afterwards)
	@ uv sync --only-group lint --locked

install-checks: install-uv ## Install the lint and dev groups (what CI's artefacts job needs; run with UV_NO_SYNC=1 afterwards)
	@ uv sync --only-group lint --only-group dev --locked

lock: ## Update uv.lock
	@ echo -e "$(BUILD_PRINT)$(ICON_PROGRESS) Locking dependencies$(END_BUILD_PRINT)"
	@ uv lock
	@ uv lock --directory examples/toy-library
	@ echo -e "$(BUILD_PRINT)$(ICON_DONE) Lock file updated$(END_BUILD_PRINT)"

TOY_PROJECT = tests/fixtures/library/pyproject.toml
GENERATED_GLOBS = ':(glob)**/generated/**'

generate: ## Regenerate everything from LinkML: the toolkit's own schemas (metamodel, service, generation) and the toy library
	@ echo -e "$(BUILD_PRINT)$(ICON_PROGRESS) Generating from LinkML$(END_BUILD_PRINT)"
	@ uv run rp-generate
	@ uv run rp-generate --project $(TOY_PROJECT)
	@ echo -e "$(BUILD_PRINT)$(ICON_DONE) Generated$(END_BUILD_PRINT)"

check-freshness: ## rp-generate --check on both projects: lint, checks, and the manifest comparison (PD-26)
	@ uv run rp-generate --check
	@ uv run rp-generate --check --project $(TOY_PROJECT)
	@ echo -e "$(BUILD_PRINT)$(ICON_DONE) Generated code matches its sources$(END_BUILD_PRINT)"

check-generated: generate ## Regenerate, type-check the result and fail if it differs from what is committed (PD-19)
	@ $(MAKE) --no-print-directory typecheck-generated
	@ git diff --exit-code --stat -- $(GENERATED_GLOBS)
	@ git ls-files --others --exclude-standard -- $(GENERATED_GLOBS) | grep . && exit 1 || true
	@ echo -e "$(BUILD_PRINT)$(ICON_DONE) Generated output is fresh$(END_BUILD_PRINT)"

refresh-snapshot: ## Rewrite the reviewed model-shape snapshots after a deliberate model change (review the diff); the public-surface baseline: make refresh-surface
	@ RP_REFRESH_SNAPSHOT=1 uv run pytest tests/unit/testkit/test_shape_snapshot.py tests/generator/unit/test_generation_shape.py -q

refresh-surface: ## Rewrite public-surface.json; this resets the move's public-surface baseline (TC-03), so run it only when a stage deliberately moves a public name (review the diff)
	@ RP_REFRESH_SNAPSHOT=1 uv run pytest tests/unit/package/test_public_surface.py -q

scenario-map: ## Generate the scenario map from the tests' spec markers; list the tests with no row (exit 1 while some are unmapped)
	@ uv run python -m tests.audit.refresh_map

refresh-golden: ## Rewrite the golden files of the extensions' schemas that are not the toy (the toy's golden is the committed tree: make generate; the served goldens: make refresh-served-golden)
	@ RP_REFRESH_GOLDEN=1 uv run pytest tests/generator/unit -k "(ext_ or uml_) and not test_the_toy_typescript_equals_the_golden_files" -q

refresh-served-golden: ## Rewrite the served OpenAPI and TypeScript goldens; this resets the baseline that guards the thematic move (review the diff)
	@ RP_REFRESH_GOLDEN=1 uv run pytest tests/unit/api/test_openapi_served.py -q
	@ RP_REFRESH_GOLDEN=1 uv run pytest tests/generator/unit/test_ext_typescript.py -k "test_the_toy_typescript_equals_the_golden_files" -q

refresh-term-models-golden: ## Rewrite the term-models query-text golden (tests/unit/migrations/golden/term_models_sparql.json) after a deliberate change of a listing, guard or migration query (review the diff)
	@ RP_REFRESH_GOLDEN=1 uv run pytest tests/unit/migrations/test_term_models.py -k test_the_query_text_is_what_it_was_before_the_term_models -q

roadmap: ## Regenerate docs/development/roadmap.html from openspec/roadmap.yaml and the change folders (skillery-roadmap; needs network the first time)
	@ uvx --from "git+https://github.com/meaningfy-ws/skillery.git@v6.0.1#egg=skillery-roadmap" skillery-roadmap

build: generate ## Build the package distribution (generates first)
	@ echo -e "$(BUILD_PRINT)$(ICON_PROGRESS) Building package$(END_BUILD_PRINT)"
	@ uv build
	@ echo -e "$(BUILD_PRINT)$(ICON_DONE) Package built successfully$(END_BUILD_PRINT)"

#-----------------------------------------------------------------------------
# Code quality — mutating targets
#-----------------------------------------------------------------------------
.PHONY: format lint-fix pre-commit

format: ## Format code with Ruff
	@ echo -e "$(BUILD_PRINT)$(ICON_PROGRESS) Formatting code$(END_BUILD_PRINT)"
	@ uv run ruff format $(PYTHON_PATHS)
	@ echo -e "$(BUILD_PRINT)$(ICON_DONE) Format complete$(END_BUILD_PRINT)"

lint-fix: ## Run Ruff checks with auto-fix
	@ echo -e "$(BUILD_PRINT)$(ICON_PROGRESS) Running Ruff auto-fix$(END_BUILD_PRINT)"
	@ uv run ruff check --fix $(PYTHON_PATHS)
	@ echo -e "$(BUILD_PRINT)$(ICON_DONE) Ruff auto-fix complete$(END_BUILD_PRINT)"

pre-commit: ## Run pre-commit hooks on all files
	@ echo -e "$(BUILD_PRINT)$(ICON_PROGRESS) Running pre-commit hooks$(END_BUILD_PRINT)"
	@ uv run pre-commit run --all-files
	@ echo -e "$(BUILD_PRINT)$(ICON_DONE) Pre-commit hooks passed$(END_BUILD_PRINT)"

#-----------------------------------------------------------------------------
# Validation — non-mutating targets
#-----------------------------------------------------------------------------
.PHONY: format-check lint typecheck typecheck-generated typecheck-ts typecheck-openapi-ts client-deps typecheck-client web-deps typecheck-web react-copy test-client build-web ui-browsers test-ui check-architecture test test-unit test-feature test-generator test-containers fuseki-image test-e2e test-perf test-fast test-changed test-seed profile-tests test-unit-ci coverage-combine test-feature-ci coverage-combine-feature test-generator-ci coverage-combine-generator test-durations durations-combine

format-check: ## Check formatting with Ruff, without changing files
	@ echo -e "$(BUILD_PRINT)$(ICON_PROGRESS) Checking formatting$(END_BUILD_PRINT)"
	@ uv run ruff format --check $(PYTHON_PATHS)
	@ echo -e "$(BUILD_PRINT)$(ICON_DONE) Formatting is clean$(END_BUILD_PRINT)"

lint: ## Run Ruff formatting and linting checks
	@ echo -e "$(BUILD_PRINT)$(ICON_PROGRESS) Running Ruff checks$(END_BUILD_PRINT)"
	@ uv run ruff format --check $(PYTHON_PATHS)
	@ uv run ruff check $(PYTHON_PATHS)
	@ echo -e "$(BUILD_PRINT)$(ICON_DONE) Ruff checks passed$(END_BUILD_PRINT)"

typecheck: ## Run mypy type checks
	@ echo -e "$(BUILD_PRINT)$(ICON_PROGRESS) Running mypy$(END_BUILD_PRINT)"
	@ uv run mypy $(PACKAGE_NAME) $(GENERATOR_NAME) $(TEST_CONTROL_DIR)/$(TEST_CONTROL_NAME)
	@ echo -e "$(BUILD_PRINT)$(ICON_DONE) Type checks passed$(END_BUILD_PRINT)"

# The Python folders of every [[tool.rp-generate]] entry, so a new entry is checked without an edit here.
# A folder inside another listed folder (the service module's) is checked with its parent.
GENERATED_PY = $(shell { uv run rp-generate --list-python-folders; uv run rp-generate --list-python-folders --project $(TOY_PROJECT); } | sort | awk '{ for (i in kept) if (index($$0, kept[i] "/") == 1) next; kept[NR] = $$0; print }')
# rp_client.ts imports openapi-fetch, which bare npx tsc cannot resolve, and rp_client_fake.ts uses async (ES5 default
# target): make typecheck-client compiles both.
TOY_TS = $(filter-out %/rp_client.ts %/rp_client_fake.ts,$(wildcard tests/fixtures/library/web/src/domain/generated/*.ts)) $(wildcard tests/fixtures/library/web/src/domain/generated/values/*.ts) $(wildcard tests/fixtures/library/web/src/services/generated/*.ts)

typecheck-generated: ## Run mypy on the generated Python only, with mypy-generated.ini (PD-27)
	@ echo -e "$(BUILD_PRINT)$(ICON_PROGRESS) Running mypy on generated code$(END_BUILD_PRINT)"
	@ uv run mypy --config-file rdf_persistence_generation/mypy-generated.ini $(GENERATED_PY)
	@ echo -e "$(BUILD_PRINT)$(ICON_DONE) Generated code type checks passed$(END_BUILD_PRINT)"

typecheck-ts: ## Run tsc --noEmit --strict (typescript 5.9.3) on the generated TypeScript (needs Node)
	@ echo -e "$(BUILD_PRINT)$(ICON_PROGRESS) Running tsc on generated TypeScript$(END_BUILD_PRINT)"
	@ npx -y -p typescript@5.9.3 tsc --noEmit --strict $(TOY_TS)
	@ echo -e "$(BUILD_PRINT)$(ICON_DONE) Generated TypeScript type checks passed$(END_BUILD_PRINT)"

typecheck-openapi-ts: ## Run openapi-typescript (7.13.0) on the toy service's OpenAPI document, then tsc --strict on the result (needs Node)
	@ echo -e "$(BUILD_PRINT)$(ICON_PROGRESS) Running tsc on the TypeScript of the OpenAPI document$(END_BUILD_PRINT)"
	@ mkdir -p temp
	@ uv run python -m tests.dump_openapi temp/toy-openapi.json
	@ npx -y openapi-typescript@7.13.0 temp/toy-openapi.json -o temp/toy-openapi.ts
	@ npx -y -p typescript@5.9.3 tsc --noEmit --strict temp/toy-openapi.ts
	@ echo -e "$(BUILD_PRINT)$(ICON_DONE) OpenAPI TypeScript type checks passed$(END_BUILD_PRINT)"

CLIENT_DIR = tests/client
SERVED_GOLDEN = tests/fixtures/library/golden/openapi/openapi.json

# The Node dependencies of the typed client's tests, installed from the lock only when the lock is newer.
$(CLIENT_DIR)/node_modules/.package-lock.json: $(CLIENT_DIR)/package-lock.json
	@ command -v npm >/dev/null || { echo -e "$(ICON_ERROR) install Node 20 or later"; exit 1; }
	@ npm ci --prefix $(CLIENT_DIR)

client-deps: $(CLIENT_DIR)/node_modules/.package-lock.json ## Install the Node dependencies of tests/client from its lock (needs Node)

typecheck-client: client-deps ## Run tsc --noEmit on the toy's rp_client.ts, the golden's paths and the misuse cases (needs Node)
	@ command -v npx >/dev/null || { echo -e "$(ICON_ERROR) install Node 20 or later"; exit 1; }
	@ echo -e "$(BUILD_PRINT)$(ICON_PROGRESS) Running tsc on the typed client$(END_BUILD_PRINT)"
	@ npx --prefix $(CLIENT_DIR) openapi-typescript $(SERVED_GOLDEN) -o $(CLIENT_DIR)/paths.ts
	@ npx --prefix $(CLIENT_DIR) tsc -p $(CLIENT_DIR)/tsconfig.json --noEmit
	@ echo -e "$(BUILD_PRINT)$(ICON_DONE) Typed client type checks passed$(END_BUILD_PRINT)"

WEB_DIR = tests/fixtures/library/web
REACT_TEMPLATES = rdf_persistence_generation/templates/typescript/rp_react
REACT_COPY = $(WEB_DIR)/src/domain/generated/rp_react

# The Node dependencies of the toy's web project (the React layer's tests), installed from the lock only when the lock is newer.
$(WEB_DIR)/node_modules/.package-lock.json: $(WEB_DIR)/package-lock.json
	@ command -v npm >/dev/null || { echo -e "$(ICON_ERROR) install Node 20 or later"; exit 1; }
	@ npm ci --prefix $(WEB_DIR)

web-deps: $(WEB_DIR)/node_modules/.package-lock.json ## Install the Node dependencies of the toy's web project from its lock (needs Node)

typecheck-web: web-deps ## Run tsc --strict on the toy's web project, over the golden's paths (needs Node)
	@ command -v npx >/dev/null || { echo -e "$(ICON_ERROR) install Node 20 or later"; exit 1; }
	@ echo -e "$(BUILD_PRINT)$(ICON_PROGRESS) Running tsc on the web project$(END_BUILD_PRINT)"
	@ mkdir -p $(WEB_DIR)/src/api
	@ npx --prefix $(WEB_DIR) openapi-typescript $(SERVED_GOLDEN) -o $(WEB_DIR)/src/api/paths.ts
	@ npx --prefix $(WEB_DIR) tsc -p $(WEB_DIR)/tsconfig.json --noEmit
	@ echo -e "$(BUILD_PRINT)$(ICON_DONE) Web project type checks passed$(END_BUILD_PRINT)"

react-copy: ## Copy the React layer's templates, each under its generated header, into the toy's rp_react/ (a loop for template work; no manifest, make generate is the real step)
	@ uv run python -c "from pathlib import Path; from rdf_persistence_generation.extensions.typescript.files import react_files; d = Path('$(REACT_COPY)'); d.mkdir(parents=True, exist_ok=True); [(d / f.name).write_text(f.text, encoding='utf-8') for f in react_files()]"
	@ echo -e "$(BUILD_PRINT)$(ICON_DONE) React layer copied to $(REACT_COPY)$(END_BUILD_PRINT)"

test-client: client-deps web-deps ## Run the typed client's tests against the toy service (needs Node 20)
	@ echo -e "$(BUILD_PRINT)$(ICON_PROGRESS) Running the typed client tests$(END_BUILD_PRINT)"
	@ TEST_QUEUE_LABEL=$@ $(PYTEST) $(TEST_PATH)/integration/client -m "client $(NOT_QUARANTINE)"
	@ echo -e "$(BUILD_PRINT)$(ICON_DONE) Typed client tests passed$(END_BUILD_PRINT)"

build-web: typecheck-web ## Type check, then build the toy's web project into its dist/ (needs Node 20)
	@ echo -e "$(BUILD_PRINT)$(ICON_PROGRESS) Building the web project$(END_BUILD_PRINT)"
	@ npm run build --prefix $(WEB_DIR)
	@ echo -e "$(BUILD_PRINT)$(ICON_DONE) Web project built$(END_BUILD_PRINT)"

ui-browsers: ## Install the Chromium the ui lane drives (CI adds its system dependencies)
	@ echo -e "$(BUILD_PRINT)$(ICON_PROGRESS) Installing Chromium$(END_BUILD_PRINT)"
	@ uv run playwright install chromium $(if $(CI),--with-deps)
	@ echo -e "$(BUILD_PRINT)$(ICON_DONE) Chromium installed$(END_BUILD_PRINT)"

# Two workers, each its own server and browser; the page and its assets are built first (react-layer D-10).
test-ui: build-web ## Run the toy's React app in Chromium, against the built page (needs Node 20 and make ui-browsers)
	@ echo -e "$(BUILD_PRINT)$(ICON_PROGRESS) Running the UI tests$(END_BUILD_PRINT)"
	@ TEST_QUEUE_LABEL=$@ $(PYTEST) $(TEST_PATH)/integration/ui $(PARALLEL) -m "ui $(NOT_QUARANTINE)"
	@ echo -e "$(BUILD_PRINT)$(ICON_DONE) UI tests passed$(END_BUILD_PRINT)"

check-architecture: ## Check architecture constraints with import-linter
	@ echo -e "$(BUILD_PRINT)$(ICON_PROGRESS) Checking architecture constraints$(END_BUILD_PRINT)"
	@ PYTHONPATH="$(TEST_CONTROL_DIR)" uv run lint-imports --config $(REPO_ROOT)/.importlinter
	@ echo -e "$(BUILD_PRINT)$(ICON_DONE) Architecture checks passed$(END_BUILD_PRINT)"

# One process, outside the test queue: the run is a few seconds and must not wait behind a lane.
check-guards: ## The structural guards (module size, layout table, theme contracts, public surface, old paths), in seconds
	@ echo -e "$(BUILD_PRINT)$(ICON_PROGRESS) Running the structural guards$(END_BUILD_PRINT)"
	@ uv run pytest $(GUARD_TESTS) -m "unit $(NOT_QUARANTINE)" -x
	@ echo -e "$(BUILD_PRINT)$(ICON_DONE) Structural guards passed$(END_BUILD_PRINT)"

check-spec: ## Validate the OpenSpec spine (pinned CLI, strict; the long requirements in openspec/long-requirements.txt pass)
	@ { npx -y @fission-ai/openspec@$(OPENSPEC_VERSION) validate --all --strict --json 2>/dev/null || true; } | python3 -I docs/tools/check_spec.py

.PHONY: validate-spine check-features

validate-spine: check-spec ## Validate the openspec/ spine (check-spec, under the shared name)

check-features: ## Check that each feature scenario is bound to a test (pytest-bdd)
	@ [ ! -d $(TEST_PATH)/feature ] || { out=$$(RP_WIDE_RUN=1 TEST_QUEUE_LABEL=$@ $(PYTEST) $(TEST_PATH)/feature -q -p no:cacheprovider \
	  --generate-missing --feature $(TEST_PATH)/feature 2>&1) || { echo "$$out"; exit 1; }; \
	  bad=$$(echo "$$out" | grep -E '^(Scenario "|ERROR )'); [ -z "$$bad" ] || { echo "$$bad"; exit 1; }; }

test: ## Run the generator's tests and the library's feature and unit tests, shortest lane first, each with its coverage floor
	@ echo -e "$(BUILD_PRINT)$(ICON_PROGRESS) Running unit and feature tests$(END_BUILD_PRINT)"
	@ $(MAKE) --no-print-directory test-generator test-feature test-unit
	@ echo -e "$(BUILD_PRINT)$(ICON_DONE) Unit and feature tests passed$(END_BUILD_PRINT)"

test-containers: ## Run the integration and e2e tests against Docker containers (no coverage floor)
	@ echo -e "$(BUILD_PRINT)$(ICON_PROGRESS) Running container tests$(END_BUILD_PRINT)"
	@ TEST_QUEUE_LABEL=$@ $(PYTEST) $(TEST_PATH) -n $(CONTAINERS_WORKERS) --dist loadgroup -m "(integration or e2e) and not client and not ui $(NOT_QUARANTINE)" $(COV_FLAGS) --cov=$(GENERATOR_NAME) --cov-report=xml:$(REPO_ROOT)/coverage-containers.xml --cov-fail-under=0 --junitxml=$(REPO_ROOT)/test-results-containers.xml
	@ echo -e "$(BUILD_PRINT)$(ICON_DONE) Container tests passed$(END_BUILD_PRINT)"

$(FUSEKI_IMAGE_TAR): $(FUSEKI_COMPOSE) $(shell find $(dir $(FUSEKI_COMPOSE))fuseki -type f)
	@ echo -e "$(BUILD_PRINT)$(ICON_PROGRESS) Building the Fuseki image$(END_BUILD_PRINT)"
	@ mkdir -p $(dir $@)
	@ docker compose -f $(FUSEKI_COMPOSE) build fuseki && docker save -o $@ $$(docker compose -f $(FUSEKI_COMPOSE) config --images fuseki)

fuseki-image: $(FUSEKI_IMAGE_TAR) ## Load the Fuseki test image from its tar, building and saving the tar first when it is missing or older than its inputs
	@ echo -e "$(BUILD_PRINT)$(ICON_PROGRESS) Loading the Fuseki image$(END_BUILD_PRINT)"
	@ docker load -i $<
	@ echo -e "$(BUILD_PRINT)$(ICON_DONE) Fuseki image ready$(END_BUILD_PRINT)"

test-unit: ## Run the library's unit tests in parallel, slow ones included, with the 80 % coverage floor over rdf_persistence
	@ echo -e "$(BUILD_PRINT)$(ICON_PROGRESS) Running unit tests$(END_BUILD_PRINT)"
	@ TEST_QUEUE_LABEL=$@ $(PYTEST) $(TEST_PATH) $(LIBRARY_LANE) $(PARALLEL) -m "unit $(NOT_QUARANTINE)" $(COV_FLAGS) $(MAXFAIL_FLAGS) --junitxml=$(REPO_ROOT)/test-results.xml
	@ echo -e "$(BUILD_PRINT)$(ICON_DONE) Unit tests passed$(END_BUILD_PRINT)"

test-unit-ci: ## Run the unit tests not marked slow in parallel, with the 80 % floor; GROUP=i runs nightly shard i of SPLITS, without it
	@ echo -e "$(BUILD_PRINT)$(ICON_PROGRESS) Running the fast unit tests $(GROUP)$(END_BUILD_PRINT)"
	@ $(RECORD_START)COVERAGE_FILE=.coverage$(if $(GROUP),.$(GROUP)) TEST_QUEUE_LABEL=$@ $(PYTEST) $(TEST_PATH) $(LIBRARY_LANE) $(PARALLEL) -m "unit and not slow $(NOT_QUARANTINE)" $(COV_FLAGS) $(if $(GROUP),$(SHARD_FLAGS)) $(RECORD_FLAGS) $(NAME_FLAGS) --junitxml=$(REPO_ROOT)/test-results$(if $(GROUP),-$(GROUP)).xml$(RECORD_COPY)
	@ echo -e "$(BUILD_PRINT)$(ICON_DONE) Fast unit tests passed$(END_BUILD_PRINT)"

coverage-combine: ## Combine the coverage data of the CI unit shards and check the 80 % floor
	@ uv run coverage combine
	@ uv run coverage xml --include='$(PACKAGE_NAME)/*,$(TEST_CONTROL_DIR)/$(TEST_CONTROL_NAME)/*' -o $(REPO_ROOT)/coverage.xml
	@ uv run coverage report --include='$(PACKAGE_NAME)/*,$(TEST_CONTROL_DIR)/$(TEST_CONTROL_NAME)/*' --fail-under=80

test-durations: ## Refresh .test_durations, which balance the CI shards, from the fast unit, feature and generator lanes
	@ rm -rf temp/durations; mkdir -p temp/durations; cp .test_durations temp/durations.base
	@ $(MAKE) --no-print-directory test-unit-ci STORE_DURATIONS=unit && $(MAKE) --no-print-directory test-feature-ci STORE_DURATIONS=feature && $(MAKE) --no-print-directory test-generator STORE_DURATIONS=generator && $(MAKE) --no-print-directory durations-combine || { cp temp/durations.base .test_durations; echo ".test_durations restored: the refresh failed" >&2; exit 1; }

durations-combine: ## Merge temp/durations/*.json onto .test_durations (later files win, unreported tests keep their value, files that are gone drop out)
	@ ls temp/durations/*.json > /dev/null 2>&1 || { echo "no durations in temp/durations" >&2; exit 1; }
	@ jq -s add .test_durations temp/durations/*.json > temp/durations.merged && mv temp/durations.merged .test_durations
	@ $(DROP_GONE)
	@ echo "$$(jq length .test_durations) test ids in .test_durations"

test-feature: ## Run the library's BDD feature tests in parallel, with a 50 % coverage floor over rdf_persistence (the nightly runs it in shards: test-feature-ci)
	@ echo -e "$(BUILD_PRINT)$(ICON_PROGRESS) Running feature tests$(END_BUILD_PRINT)"
	@ TEST_QUEUE_LABEL=$@ $(PYTEST) $(TEST_PATH) $(LIBRARY_LANE) $(PARALLEL) -m "feature $(NOT_QUARANTINE)" $(COV_FLAGS) $(MAXFAIL_FLAGS) --cov-report=xml:$(REPO_ROOT)/coverage-feature.xml --cov-fail-under=50
	@ echo -e "$(BUILD_PRINT)$(ICON_DONE) Feature tests passed$(END_BUILD_PRINT)"

test-feature-ci: ## Run the feature tests; GROUP=i runs shard i of FEATURE_SPLITS without the floor, no GROUP keeps the 50 % floor (nightly workflow "feature-shard")
	@ echo -e "$(BUILD_PRINT)$(ICON_PROGRESS) Running feature tests $(GROUP)$(END_BUILD_PRINT)"
	@ $(RECORD_START)COVERAGE_FILE=.coverage.feature$(if $(GROUP),.$(GROUP)) TEST_QUEUE_LABEL=$@ $(PYTEST) $(TEST_PATH) $(LIBRARY_LANE) $(PARALLEL) -m "feature $(NOT_QUARANTINE)" $(COV_FLAGS) --cov-report=xml:$(REPO_ROOT)/coverage-feature.xml $(if $(GROUP),--splits $(FEATURE_SPLITS) --group $(GROUP) --splitting-algorithm least_duration --cov-fail-under=0,--cov-fail-under=50) $(RECORD_FLAGS) $(NAME_FLAGS) $(FEATURE_TIMEOUT) --junitxml=$(REPO_ROOT)/test-results-feature$(if $(GROUP),-$(GROUP)).xml$(RECORD_COPY)
	@ echo -e "$(BUILD_PRINT)$(ICON_DONE) Feature tests passed$(END_BUILD_PRINT)"

coverage-combine-feature: ## Combine the coverage data of the feature shards and check the 50 % floor over rdf_persistence
	@ COVERAGE_FILE=.coverage.feature uv run coverage combine
	@ COVERAGE_FILE=.coverage.feature uv run coverage xml --include='$(PACKAGE_NAME)/*,$(TEST_CONTROL_DIR)/$(TEST_CONTROL_NAME)/*' -o $(REPO_ROOT)/coverage-feature.xml --fail-under=50
	@ COVERAGE_FILE=.coverage.feature uv run coverage report --include='$(PACKAGE_NAME)/*,$(TEST_CONTROL_DIR)/$(TEST_CONTROL_NAME)/*' --fail-under=50

test-generator: ## Run the generator's own tests (tests/generator, unit, feature and integration) in parallel, with the 80 % floor over rdf_persistence_generation (nightly job "test-generator")
	@ echo -e "$(BUILD_PRINT)$(ICON_PROGRESS) Running the generator tests$(END_BUILD_PRINT)"
	@ $(RECORD_START)COVERAGE_FILE=.coverage.generator TEST_QUEUE_LABEL=$@ $(PYTEST) $(TEST_PATH)/generator $(GENERATOR_E2E) $(PARALLEL) -m "(unit or feature or integration) $(NOT_QUARANTINE)" $(GENERATOR_COV_FLAGS) $(MAXFAIL_FLAGS) $(RECORD_FLAGS) $(NAME_FLAGS) --junitxml=$(REPO_ROOT)/test-results-generator.xml$(RECORD_COPY)
	@ echo -e "$(BUILD_PRINT)$(ICON_DONE) Generator tests passed$(END_BUILD_PRINT)"

test-generator-ci: ## Run shard GROUP of GENERATOR_SPLITS of the generator's tests, slow ones included, without the floor (PR workflow "generator")
	@ echo -e "$(BUILD_PRINT)$(ICON_PROGRESS) Running generator tests, group $(GROUP)$(END_BUILD_PRINT)"
	@ COVERAGE_FILE=.coverage.generator.$(GROUP) TEST_QUEUE_LABEL=$@ $(PYTEST) $(TEST_PATH)/generator $(GENERATOR_E2E) $(PARALLEL) -m "(unit or feature or integration) $(NOT_QUARANTINE)" $(GENERATOR_COV_FLAGS) --splits $(GENERATOR_SPLITS) --group $(GROUP) --splitting-algorithm least_duration --cov-fail-under=0 --junitxml=$(REPO_ROOT)/test-results-generator-$(GROUP).xml
	@ echo -e "$(BUILD_PRINT)$(ICON_DONE) Generator tests, group $(GROUP), passed$(END_BUILD_PRINT)"

coverage-combine-generator: ## Combine the coverage data of the generator shards and check the 80 % floor over rdf_persistence_generation
	@ uv run coverage combine .coverage.generator.*
	@ uv run coverage xml --include='$(GENERATOR_NAME)/*' -o $(REPO_ROOT)/coverage-generator.xml
	@ uv run coverage report --include='$(GENERATOR_NAME)/*' --fail-under=80

test-perf: ## Run the wall-clock budget tests alone (no coverage, no xdist); not part of check-all
	@ echo -e "$(BUILD_PRINT)$(ICON_PROGRESS) Running perf tests$(END_BUILD_PRINT)"
	@ uv run pytest $(TEST_PATH)/perf -m "perf $(NOT_QUARANTINE)"
	@ echo -e "$(BUILD_PRINT)$(ICON_DONE) Perf tests passed$(END_BUILD_PRINT)"

# Developer lanes (test-lanes): no coverage; the floors are checked by test, test-unit, test-feature.
test-fast: ## Run the unit and feature tests not marked slow, in parallel, without coverage (developer lane)
	@ echo -e "$(BUILD_PRINT)$(ICON_PROGRESS) Running the fast unit and feature tests$(END_BUILD_PRINT)"
	@ TEST_QUEUE_LABEL=$@ $(PYTEST) $(TEST_PATH) $(UNIT_LANE) $(PARALLEL) -m "(unit or feature) and not slow $(NOT_QUARANTINE)"
	@ echo -e "$(BUILD_PRINT)$(ICON_DONE) Fast tests passed$(END_BUILD_PRINT)"

test-changed: ## Run the tests of the files changed against BASE (default develop), slow ones included, without coverage; PYTEST_CHANGED_N sets the worker count (default 4)
	@ echo -e "$(BUILD_PRINT)$(ICON_PROGRESS) Running the tests of the changed files$(END_BUILD_PRINT)"
	@ uv run --no-sync python -m tests.changed; status=$$?; \
	  if [ $$status -eq 75 ]; then $(MAKE) --no-print-directory test-fast; \
	  elif [ $$status -ne 0 ]; then exit $$status; \
	  else echo -e "$(BUILD_PRINT)$(ICON_DONE) Changed-file tests passed$(END_BUILD_PRINT)"; fi

test-seed: ## The lead's: record the test selection data of this worktree (slow tests included, queued), then swap it in
	@ echo -e "$(BUILD_PRINT)$(ICON_PROGRESS) Seeding the test selection data$(END_BUILD_PRINT)"
	@ uv run python -m rdf_persistence_test_control.selection_data restore; code=$$?; if [ $$code -eq 75 ]; then TEST_QUEUE_LABEL=$@ $(SEED_RUN) python -m rdf_persistence_test_control.selection_data seed -- pytest $(TEST_PATH) $(UNIT_LANE) -m "(unit or feature) $(NOT_QUARANTINE)" --testmon --testmon-forceselect $(PARALLEL) -p no:randomly; else exit $$code; fi

profile-tests: ## Print the 15 slowest unit and feature tests, set-up and call apart, without coverage (PROFILE_MARK narrows)
	@ echo -e "$(BUILD_PRINT)$(ICON_PROGRESS) Profiling the unit and feature tests$(END_BUILD_PRINT)"
	@ TEST_QUEUE_LABEL=$@ $(PYTEST) $(TEST_PATH) $(UNIT_LANE) $(PARALLEL) -q -p no:randomly -m "($(PROFILE_MARK)) $(NOT_QUARANTINE)" --durations=15
	@ echo -e "$(BUILD_PRINT)$(ICON_DONE) Profile complete$(END_BUILD_PRINT)"

test-e2e: ## Run end-to-end tests only
	@ echo -e "$(BUILD_PRINT)$(ICON_PROGRESS) Running e2e tests$(END_BUILD_PRINT)"
	@ uv run pytest $(TEST_PATH) -m "e2e $(NOT_QUARANTINE)"
	@ echo -e "$(BUILD_PRINT)$(ICON_DONE) E2e tests passed$(END_BUILD_PRINT)"

#-----------------------------------------------------------------------------
# Groups — one per job of the PR gate (.github/workflows/ci.yaml), each runnable alone
#-----------------------------------------------------------------------------
.PHONY: check-spec check-style check-types check-spec-docs check-generation check-version check-quality check-guards check-map check-all

check-style: lint clean-code ## Formatting, lint and the complexity thresholds (CI job "style")
	@ python3 scripts/quality/check_style.py
	@ echo -e "$(BUILD_PRINT)$(ICON_DONE) Style checks passed$(END_BUILD_PRINT)"

check-types: typecheck typecheck-generated typecheck-ts typecheck-openapi-ts typecheck-client typecheck-web ## mypy on the code and the generated code, tsc on the generated TypeScript, on that of the OpenAPI document, on the typed client and on the web project (CI job "types")
	@ echo -e "$(BUILD_PRINT)$(ICON_DONE) Type checks passed$(END_BUILD_PRINT)"

check-spec-docs: check-spec check-docs check-version ## The OpenSpec spine and the docs checks (CI job "spec, docs and generation")
	@ echo -e "$(BUILD_PRINT)$(ICON_DONE) Spec and docs checks passed$(END_BUILD_PRINT)"

check-generation: check-freshness check-generated ## Generated code is fresh and regenerates unchanged (CI job "spec, docs and generation")
	@ echo -e "$(BUILD_PRINT)$(ICON_DONE) Generation checks passed$(END_BUILD_PRINT)"

check-version: ## pyproject.toml carries the version in VERSION (CI job "spec, docs and generation")
	@ grep -qx 'version = "$(VERSION)"' $(REPO_ROOT)/pyproject.toml \
	  || { echo -e "$(ICON_ERROR) pyproject.toml's version differs from VERSION ($(VERSION))"; exit 1; }
	@ echo -e "$(BUILD_PRINT)$(ICON_DONE) Version $(VERSION) in sync$(END_BUILD_PRINT)"

#-----------------------------------------------------------------------------
# Bindings and code intelligence
#-----------------------------------------------------------------------------
.PHONY: check-bindings reindex reindex-graph

check-bindings: ## Check that CLAUDE.md carries no GitNexus block (the block lives in AGENTS.md only)
	@ echo -e "$(BUILD_PRINT)$(ICON_PROGRESS) Checking the bindings$(END_BUILD_PRINT)"
	@ if grep -qiE 'gitnexus:start|^#+ .*GitNexus' CLAUDE.md 2>/dev/null; then \
	    echo "$(ICON_ERROR) check-bindings: CLAUDE.md carries a GitNexus block; keep it in AGENTS.md only"; exit 1; fi
	@ echo -e "$(BUILD_PRINT)$(ICON_DONE) CLAUDE.md carries no GitNexus block$(END_BUILD_PRINT)"

# --skip-agents-md leaves AGENTS.md and CLAUDE.md untouched.
reindex: ## Re-index GitNexus with embeddings, for the query tool's search by meaning (on demand only)
	@ npx gitnexus analyze --embeddings --skip-agents-md --skip-skills

# The graph alone (symbols, calls, flows) serves impact and detect_changes; it skips the embeddings
# phase, the slow part, and keeps the stored embeddings.
reindex-graph: ## Re-index the GitNexus graph only (the lead, at stage start and after the stage's last code edit)
	@ npx gitnexus analyze --index-only

#-----------------------------------------------------------------------------
# Shared checks — fetched from skillery at QUALITY_VERSION into .quality/ (git-ignored)
#-----------------------------------------------------------------------------
.PHONY: quality-fetch quality-tools check-semgrep check-layout check-makefile

# Only a folder with a .version file is replaced: this recipe made it. The file says `incomplete` until
# the copy is whole, so the next run repairs an interrupted one.
quality-fetch: ## Fetch the shared checks at the pinned skillery release
	@ if [ "$$(cat "$(QUALITY_DIR)/.version" 2>/dev/null)" != "$(QUALITY_VERSION)" ]; then \
	    [ -f "$(QUALITY_DIR)/.version" ] || [ -z "$$(ls -A "$(QUALITY_DIR)" 2>/dev/null)" ] \
	      || { echo "$(ICON_ERROR) $(QUALITY_DIR) is not empty and has no .version file: not replaced; move it away or delete it"; exit 1; }; \
	    tmp=$$(mktemp -d) || exit 1; \
	    { curl -fsSL "https://github.com/meaningfy-ws/skillery/archive/$(QUALITY_VERSION).tar.gz" \
	      | tar -xz -C "$$tmp" --strip-components=1; } \
	      || { echo "$(ICON_ERROR) cannot download skillery at $(QUALITY_VERSION)"; rm -rf "$$tmp"; exit 1; }; \
	    test -d "$$tmp/quality" || { echo "$(ICON_ERROR) no quality/ at $(QUALITY_VERSION)"; rm -rf "$$tmp"; exit 1; }; \
	    { rm -rf "$(QUALITY_DIR)" && mkdir -p "$(QUALITY_DIR)" && echo incomplete > "$(QUALITY_DIR)/.version" && \
	      cp -R "$$tmp/quality/." "$(QUALITY_DIR)/" && echo "$(QUALITY_VERSION)" > "$(QUALITY_DIR)/.version"; } \
	      || { echo "$(ICON_ERROR) cannot write $(QUALITY_DIR)"; rm -rf "$(QUALITY_DIR)" "$$tmp"; exit 1; }; \
	    rm -rf "$$tmp"; fi

quality-tools: quality-fetch ## Install Semgrep, ls-lint and checkmake into .quality/ (checksum-verified)
	@ echo -e "$(BUILD_PRINT)$(ICON_PROGRESS) Installing the shared check tools$(END_BUILD_PRINT)"
	@ grep -q "^semgrep==$(SEMGREP_VERSION) " scripts/quality/semgrep.lock \
	    || { echo "$(ICON_ERROR) scripts/quality/semgrep.lock does not hold semgrep $(SEMGREP_VERSION)"; exit 1; }
	@ { cmp -s scripts/quality/semgrep.lock "$(QUALITY_DIR)/venv/semgrep.lock" \
	    && [ "$$("$(QUALITY_DIR)/venv/bin/semgrep" --version 2>/dev/null)" = "$(SEMGREP_VERSION)" ]; } \
	    || { rm -rf "$(QUALITY_DIR)/venv" && python3 -m venv "$(QUALITY_DIR)/venv" \
	    && "$(QUALITY_DIR)/venv/bin/pip" install --quiet --require-hashes --only-binary :all: -r scripts/quality/semgrep.lock \
	    && cp scripts/quality/semgrep.lock "$(QUALITY_DIR)/venv/semgrep.lock"; }
	@ mkdir -p "$(QUALITY_DIR)/bin"
	@ $(call get-tool,ls-lint,$(LS_LINT_VERSION),https://github.com/loeffel-io/ls-lint/releases/download/v$(LS_LINT_VERSION)/ls-lint-$(QUALITY_OS)-$(QUALITY_ARCH))
	@ $(call get-tool,checkmake,$(CHECKMAKE_VERSION),https://github.com/checkmake/checkmake/releases/download/v$(CHECKMAKE_VERSION)/checkmake-v$(CHECKMAKE_VERSION).$(QUALITY_OS).$(QUALITY_ARCH))
	@ python3 scripts/quality/external_sources.py fetch
	@ echo -e "$(BUILD_PRINT)$(ICON_DONE) Shared check tools installed$(END_BUILD_PRINT)"

check-semgrep: quality-tools ## Run the shared Semgrep rules (gating and reasons fail on the packages, tests/ only reports)
	@ echo -e "$(BUILD_PRINT)$(ICON_PROGRESS) Running Semgrep rules$(END_BUILD_PRINT)"
	@ mkdir -p $(dir $(SEMGREP_TESTS_REPORT))
	@ gate=$$(python3 scripts/quality/external_sources.py paths gate) || exit 1; \
	    $(SEMGREP) --config "$(QUALITY_DIR)/semgrep/rules" $$gate "$(TEST_PATH)" > $(SEMGREP_TESTS_REPORT) && \
	    $(SEMGREP) --config "$(QUALITY_DIR)/semgrep/rules" $$gate --error $(SEMGREP_GATED)
	@ $(SEMGREP) --config "$(QUALITY_DIR)/semgrep/suppressions" --disable-nosem "$(TEST_PATH)" >> $(SEMGREP_TESTS_REPORT)
	@ $(SEMGREP) --config "$(QUALITY_DIR)/semgrep/suppressions" --disable-nosem --error $(SEMGREP_GATED)
	@ report=$$(python3 scripts/quality/external_sources.py paths report-only) || exit 1; \
	    $(SEMGREP) --config "$(QUALITY_DIR)/semgrep/report-only" $$report "$(TEST_PATH)" >> $(SEMGREP_TESTS_REPORT) && \
	    $(SEMGREP) --config "$(QUALITY_DIR)/semgrep/report-only" $$report $(SEMGREP_GATED)
	@ echo "tests/ is report-only: its findings are in $(SEMGREP_TESTS_REPORT)"
	@ echo -e "$(BUILD_PRINT)$(ICON_DONE) Semgrep rules passed$(END_BUILD_PRINT)"

check-layout: quality-tools ## Check banned file names (ls-lint) and required files
	@ echo -e "$(BUILD_PRINT)$(ICON_PROGRESS) Checking file layout$(END_BUILD_PRINT)"
	@ $(LS_LINT) --config "$(QUALITY_DIR)/ls-lint/python-project.yml" --config .ls-lint.yml
	@ for f in $(PACKAGE_NAME)/__init__.py $(TEST_PATH)/conftest.py ruff.toml .importlinter; do \
	    test -f "$$f" || { echo "$(ICON_ERROR) missing $$f"; exit 1; }; done
	@ echo -e "$(BUILD_PRINT)$(ICON_DONE) File layout checks passed$(END_BUILD_PRINT)"

check-makefile: quality-tools ## Check Makefile hygiene and required targets (checkmake)
	@ echo -e "$(BUILD_PRINT)$(ICON_PROGRESS) Checking the Makefile$(END_BUILD_PRINT)"
	@ $(CHECKMAKE) --config "$(QUALITY_DIR)/checkmake/python-project.ini" Makefile
	@ twice=$$(LC_ALL=C $(MAKE) -n help 2>&1 >/dev/null | { grep "overriding" || true; }); \
	    [ -z "$$twice" ] || { echo "$(ICON_ERROR) a target is defined twice:"; echo "$$twice"; exit 1; }
	@ echo -e "$(BUILD_PRINT)$(ICON_DONE) Makefile checks passed$(END_BUILD_PRINT)"

#-----------------------------------------------------------------------------
# Integrity, architecture records, specs, models and profile (scripts/quality/)
#-----------------------------------------------------------------------------
.PHONY: check-integrity check-records page-read records-rdf specs-project specs-absorb check-specs

check-integrity: ## Check that no test, scenario, contract or gate was weakened without a decision
	@ echo -e "$(BUILD_PRINT)$(ICON_PROGRESS) Checking test integrity$(END_BUILD_PRINT)"
	@ python3 scripts/quality/check_test_integrity.py $(patsubst %,'%',$(subst ','\'',$(BASE)))$(if $(filter -%,$(BASE)),$(error BASE names a branch or commit, not an option: $(BASE)))
	@ echo -e "$(BUILD_PRINT)$(ICON_DONE) No test, scenario, contract or gate was weakened$(END_BUILD_PRINT)"

check-records: quality-fetch ## Check the architecture record tables against their schema
	@ echo -e "$(BUILD_PRINT)$(ICON_PROGRESS) Checking the architecture records$(END_BUILD_PRINT)"
	@ uv run python scripts/quality/check_records.py architecture $(QUALITY_DIR)/architecture-records/records.yaml openspec/changes
	@ uv run python scripts/quality/check_page.py architecture $(PAGE_READ_BACK)
	@ echo -e "$(BUILD_PRINT)$(ICON_DONE) The architecture records pass$(END_BUILD_PRINT)"

page-read: ## Record that a listed person read the architecture page (READER="<name>")
	@ uv run python scripts/quality/check_page.py architecture $(PAGE_READ_BACK) --record "$(READER)"

records-rdf: check-records ## Render the architecture records as Turtle
	@ mkdir -p build
	@ uv run python scripts/quality/render_records.py architecture \
	  $(QUALITY_DIR)/architecture-records/records.yaml $(RECORDS_BASE) build/architecture.ttl

specs-project: ## Write openspec/specs/ from the use cases in architecture/use-cases/
	@ python3 scripts/quality/project_specs.py architecture openspec

specs-absorb: ## Bring an archived change into the use cases (CHANGE=<id>)
	@ python3 scripts/quality/project_specs.py architecture openspec --absorb "$(CHANGE)"

check-specs: ## Check that openspec/specs/ is the projection of the use cases
	@ echo -e "$(BUILD_PRINT)$(ICON_PROGRESS) Checking the specs$(END_BUILD_PRINT)"
	@ python3 scripts/quality/project_specs.py architecture openspec --check
	@ echo -e "$(BUILD_PRINT)$(ICON_DONE) The specs match the use cases$(END_BUILD_PRINT)"

.PHONY: check-fit records-flip generate-models check-models check-profile check-setup check-artefacts

check-fit: ## Check that a development change does not edit the architecture source (CHANGE=<id>)
	@ echo -e "$(BUILD_PRINT)$(ICON_PROGRESS) Checking the fit of the change$(END_BUILD_PRINT)"
	@ python3 scripts/quality/check_fit.py $(BASE) $(CHANGE)
	@ echo -e "$(BUILD_PRINT)$(ICON_DONE) The change keeps to its kind$(END_BUILD_PRINT)"

records-flip: ## Make the planned records of an archived change present (CHANGE=<id>)
	@ python3 scripts/quality/flip_records.py "$(CHANGE)" architecture/modules/architecture/examples openspec/changes
	@ [ ! -f scripts/quality/derive_importlinter.py ] || $(DERIVE) --if-generated

# The new files are written aside and swapped in only when every generator passed.
generate-models: ## Generate the model files into $(MODEL_DIR)/generated/ from $(MODEL_SCHEMA)
	@ test -f "$(MODEL_SCHEMA)" || { echo "$(ICON_ERROR) no model schema: $(MODEL_SCHEMA)"; exit 2; }
	@ tmp=$$(mktemp -d) && trap 'rm -rf "$$tmp"' EXIT && mkdir "$$tmp/generated" && \
	  { $(call model-files,$$tmp/generated); } && mkdir -p "$(MODEL_DIR)" && \
	  rm -rf "$(MODEL_DIR)/generated" && mv "$$tmp/generated" "$(MODEL_DIR)/generated"
	@ echo -e "$(BUILD_PRINT)$(ICON_DONE) Model files written to $(MODEL_DIR)/generated/$(END_BUILD_PRINT)"

check-models: ## Check that $(MODEL_DIR)/generated/ is what the generators give for $(MODEL_SCHEMA)
	@ if [ ! -f "$(MODEL_SCHEMA)" ]; then \
	    [ ! -d "$(MODEL_DIR)/generated" ] || { echo "$(ICON_ERROR) $(MODEL_DIR)/generated/ is there, but no model schema: $(MODEL_SCHEMA)"; exit 1; }; \
	    echo "$(ICON_DONE) no model schema at $(MODEL_SCHEMA): nothing to check"; \
	  elif [ ! -d "$(MODEL_DIR)/generated" ]; then \
	    echo "$(ICON_DONE) no $(MODEL_DIR)/generated/: nothing to check (make generate-models writes it)"; \
	  else \
	    tmp=$$(mktemp -d) && trap 'rm -rf "$$tmp"' EXIT && mkdir "$$tmp/generated" && \
	    { $(call model-files,$$tmp/generated); } && \
	    { diff -rq -x __pycache__ "$(MODEL_DIR)/generated" "$$tmp/generated" || { echo "$(ICON_ERROR) the generated model files are stale: run make generate-models"; exit 1; }; } && \
	    echo "$(ICON_DONE) The generated model files match the schema"; \
	  fi

check-profile: ## Check that the enforced checks are in CHECKS and the config floors hold (skillery-conf.toml)
	@ echo -e "$(BUILD_PRINT)$(ICON_PROGRESS) Checking the quality profile$(END_BUILD_PRINT)"
	@ python3 scripts/quality/check_profile.py
	@ echo -e "$(BUILD_PRINT)$(ICON_DONE) The profile is honoured$(END_BUILD_PRINT)"

# On demand, never in CHECKS or ADVISORY: it needs the network and reports drift, it does not gate.
# FAN=1 adds the component fan figures, RUBRIC=1 the gap rubric.
check-setup: ## Report drift from the current scaffold (FAN=1 fan figures, RUBRIC=1 gap rubric); not a gate
	@ url='$(subst ','\'',$(SETUP_MANIFEST_URL))'; tmp=$$(mktemp) && trap 'rm -f "$$tmp"' EXIT; \
	curl -fsSL --connect-timeout 10 --max-time 60 "$$url" -o "$$tmp" \
	  || { echo "$(ICON_ERROR) cannot download $$url"; exit 2; }; \
	python3 scripts/quality/check_setup.py "$$tmp" . $(if $(FAN),--fan) $(if $(RUBRIC),--rubric)

# The list is made first, so a list that cannot be made fails the recipe instead of running nothing.
check-artefacts: ## Run the checks of CHECKS that the artefact registry cites (CI runs this on pull requests)
	@ lane=$$(python3 scripts/quality/artefact_checks.py architecture/modules/architecture/examples/artefacts.csv \
	      scripts/quality/assurance-tiers.tsv $(CHECKS)) || exit $$?; \
	  if [ -z "$$lane" ]; then echo "$(ICON_DONE) no artefact check to run"; else $(MAKE) -k -O $$lane; fi

#-----------------------------------------------------------------------------
# Aggregates — run locally before a PR
#-----------------------------------------------------------------------------
# Cheapest first, so a quick mistake fails in seconds: make stops at the first failing prerequisite.
check-quality: lint check-architecture check-bindings check-version check-guards check-style check-types check-spec-docs check-freshness ## All static checks and the structural guards, cheapest first, without the slower check-generated
	@ echo -e "$(BUILD_PRINT)$(ICON_DONE) All quality checks passed$(END_BUILD_PRINT)"

check-map: ## Fail on any stale, unmapped, unknown-name or inconsistent row of the scenario map (writes nothing; collects the suite, about 40 s); CHANGE=<id> also fails on that change's ADDED scenarios no test marks
	@ uv run python -m tests.audit.refresh_map --check $(if $(CHANGE),--change $(CHANGE))

check-example: ## The toy-library and first-api examples generate and run as their tutorials show, against this tree (CI job "example")
	@ echo -e "$(BUILD_PRINT)$(ICON_PROGRESS) Running the toy-library and first-api examples$(END_BUILD_PRINT)"
	@ python3 -I docs/tools/check_example.py examples/toy-library
	@ python3 -I docs/tools/check_example.py examples/first-api
	@ echo -e "$(BUILD_PRINT)$(ICON_DONE) The examples passed$(END_BUILD_PRINT)"

check-example-release: ## The first-api example runs against its pinned release, over the network (nightly job "example-release")
	@ echo -e "$(BUILD_PRINT)$(ICON_PROGRESS) Running the first-api example against its release$(END_BUILD_PRINT)"
	@ python3 -I docs/tools/check_example.py examples/first-api --against=release
	@ echo -e "$(BUILD_PRINT)$(ICON_DONE) The first-api example passed against its release$(END_BUILD_PRINT)"

# Never in CHECKS: it needs Docker and the image that `trial.py prepare <release>` builds.
.PHONY: check-trials
check-trials: ## Prove the checks of the developer trial on its prepared image, at no cost; RELEASE=<release> (default: VERSION)
	@ echo -e "$(BUILD_PRINT)$(ICON_PROGRESS) Proving the checks of the developer trial$(END_BUILD_PRINT)"
	@ python3 -I docs/tools/developer_trial/trial.py prove $(or $(RELEASE),$(VERSION))
	@ echo -e "$(BUILD_PRINT)$(ICON_DONE) The checks of the developer trial are proven$(END_BUILD_PRINT)"


# The profile's checks (skillery-conf.toml; `make check-profile` reads this one literal line), cheapest
# first, `test` last. -k reports every failure, -O keeps each target's output together.
CHECKS = lint check-bindings check-profile check-architecture check-specs check-records check-integrity check-fit check-models check-layout check-makefile check-features validate-spine typecheck check-semgrep test
ADVISORY =
JOBS ?= 1

# The prerequisites are what CHECKS does not run; no test lane is in both.
check-all: check-map check-example test-client test-ui check-version check-guards check-style check-spec-docs check-freshness typecheck-generated typecheck-ts typecheck-openapi-ts typecheck-client typecheck-web ## Full local gate: static checks, examples, client and UI tests, then CHECKS (containers, locally only: make test-containers); JOBS=n to change
	@ $(MAKE) -k -O -j$(JOBS) $(CHECKS)
	@ $(if $(strip $(ADVISORY)),$(MAKE) -k -O -j$(JOBS) $(ADVISORY) || echo "$(ICON_WARNING) advisory checks failed: $(ADVISORY) (not blocking)")
	@ echo -e "$(BUILD_PRINT)$(ICON_DONE) Full verification suite passed$(END_BUILD_PRINT)"

#-----------------------------------------------------------------------------
# Reports (opt-in)
# Note: radon (and xenon, which uses it) cannot read a pyproject.toml whose [[tool.*]] is an array of
# tables (the rp-generate entries), so they run from inside the package, away from it.
#-----------------------------------------------------------------------------
.PHONY: coverage-report quality-report mutation

mutation: ## Mutate the domain layer, the iris services and the access, persistence and tenancy services and print the killed, survived and untested counts (selection in setup.cfg; slow)
	@ echo -e "$(BUILD_PRINT)$(ICON_PROGRESS) Running mutmut (see setup.cfg for the selection)$(END_BUILD_PRINT)"
	@ uv run mutmut run
	@ uv run mutmut results
	@ echo -e "$(BUILD_PRINT)$(ICON_DONE) Mutation run complete$(END_BUILD_PRINT)"

coverage-report: ## Generate HTML coverage report in reports/
	@ echo -e "$(BUILD_PRINT)$(ICON_PROGRESS) Generating coverage report$(END_BUILD_PRINT)"
	@ mkdir -p $(REPO_ROOT)/reports
	@ uv run pytest $(TEST_PATH) $(UNIT_LANE) $(COV_FLAGS) --cov=$(GENERATOR_NAME) --cov-report=html:$(REPO_ROOT)/reports/htmlcov -m "(unit or feature) $(NOT_QUARANTINE)"
	@ echo -e "$(BUILD_PRINT)$(ICON_DONE) Coverage report at reports/htmlcov/index.html$(END_BUILD_PRINT)"

quality-report: ## Generate Radon quality report in reports/
	@ echo -e "$(BUILD_PRINT)$(ICON_PROGRESS) Generating quality report$(END_BUILD_PRINT)"
	@ mkdir -p $(REPO_ROOT)/reports
	@ uv run --directory $(PACKAGE_NAME) radon cc . -s -a -j > $(REPO_ROOT)/reports/complexity.json
	@ uv run --directory $(PACKAGE_NAME) radon mi . -s -j > $(REPO_ROOT)/reports/maintainability.json
	@ uv run --directory $(GENERATOR_NAME) radon cc . -s -a -j > $(REPO_ROOT)/reports/complexity-generator.json
	@ uv run --directory $(GENERATOR_NAME) radon mi . -s -j > $(REPO_ROOT)/reports/maintainability-generator.json
	@ uv run --directory $(TEST_CONTROL_DIR)/$(TEST_CONTROL_NAME) radon cc . -s -a -j > $(REPO_ROOT)/reports/complexity-test-control.json
	@ uv run --directory $(TEST_CONTROL_DIR)/$(TEST_CONTROL_NAME) radon mi . -s -j > $(REPO_ROOT)/reports/maintainability-test-control.json
	@ echo -e "$(BUILD_PRINT)$(ICON_DONE) Quality reports at reports/$(END_BUILD_PRINT)"

#-----------------------------------------------------------------------------
# Clean code analysis (clean-code runs in check-style)
#-----------------------------------------------------------------------------
.PHONY: complexity maintainability clean-code

complexity: ## Radon cyclomatic complexity analysis
	@ echo -e "$(BUILD_PRINT)$(ICON_PROGRESS) Checking cyclomatic complexity$(END_BUILD_PRINT)"
	@ uv run --directory $(PACKAGE_NAME) radon cc . -s -a
	@ uv run --directory $(GENERATOR_NAME) radon cc . -s -a
	@ uv run --directory $(TEST_CONTROL_DIR)/$(TEST_CONTROL_NAME) radon cc . -s -a
	@ echo -e "$(BUILD_PRINT)$(ICON_DONE) Complexity analysis complete$(END_BUILD_PRINT)"

maintainability: ## Radon maintainability index
	@ echo -e "$(BUILD_PRINT)$(ICON_PROGRESS) Checking maintainability index$(END_BUILD_PRINT)"
	@ uv run --directory $(PACKAGE_NAME) radon mi . -s
	@ uv run --directory $(GENERATOR_NAME) radon mi . -s
	@ uv run --directory $(TEST_CONTROL_DIR)/$(TEST_CONTROL_NAME) radon mi . -s
	@ echo -e "$(BUILD_PRINT)$(ICON_DONE) Maintainability analysis complete$(END_BUILD_PRINT)"

clean-code: ## Xenon threshold checks
	@ echo -e "$(BUILD_PRINT)$(ICON_PROGRESS) Running Xenon threshold checks$(END_BUILD_PRINT)"
	@ uv run --directory $(PACKAGE_NAME) xenon . --exclude '*/generated/*' --max-absolute B --max-modules A --max-average A
	@ uv run --directory $(GENERATOR_NAME) xenon . --exclude '*/generated/*' --max-absolute B --max-modules A --max-average A
	@ uv run --directory $(TEST_CONTROL_DIR)/$(TEST_CONTROL_NAME) xenon . --exclude '*/generated/*' --max-absolute B --max-modules A --max-average A
	@ echo -e "$(BUILD_PRINT)$(ICON_DONE) Clean code checks passed$(END_BUILD_PRINT)"

#-----------------------------------------------------------------------------
# Docs (Antora) — see references/antora-docs.md. Remove this block if --no-docs.
#-----------------------------------------------------------------------------
.PHONY: install-antora build-docs preview-docs clean-docs slides check-docs fix-spec-links check-diagrams

DOCS_DIR  = $(REPO_ROOT)/docs
DOCS_SITE = $(DOCS_DIR)/build/site
# An unregistered port, so the preview does not clash with the usual dev ports; override with DOCS_PORT=
DOCS_PORT ?= 47381
# One mermaid for the site (both playbooks; check-docs enforces it) and for check-diagrams.
MERMAID_VERSION = 12.3.0
MERMAID_CLI_VERSION = 12.2.0
DIAGRAMS_DIR = $(REPO_ROOT)/temp/diagrams

install-antora: ## Install the Antora doc toolchain (npm) in docs/
	@ echo -e "$(BUILD_PRINT)$(ICON_PROGRESS) Installing Antora toolchain$(END_BUILD_PRINT)"
	@ cd $(DOCS_DIR) && npm install

build-docs: ## Build the documentation site to docs/build/site/
	@ echo -e "$(BUILD_PRINT)$(ICON_PROGRESS) Building docs$(END_BUILD_PRINT)"
	@ playbook=antora-playbook.local.yml; \
	if [ -f $(REPO_ROOT)/.git ]; then \
		playbook=.playbook.worktree.yml; \
		main=$$(dirname "$$(git rev-parse --path-format=absolute --git-common-dir)"); \
		sed -e "s|url: ./..|url: $$main|" -e "s|branches: \[HEAD\]|branches: [$$(git branch --show-current)]|" \
			$(DOCS_DIR)/antora-playbook.local.yml > $(DOCS_DIR)/$$playbook; \
	fi; \
	cd $(DOCS_DIR) && npx antora --fetch --log-failure-level=warn $$playbook; code=$$?; rm -f .playbook.worktree.yml; exit $$code
	@ echo -e "$(BUILD_PRINT)$(ICON_DONE) Docs built at $(DOCS_SITE)$(END_BUILD_PRINT)"

preview-docs: build-docs ## Build then serve docs at http://localhost:$(DOCS_PORT) (47381 by default)
	@ python3 -m http.server --directory $(DOCS_SITE) $(DOCS_PORT)

SLIDES_CHROME ?= $(HOME)/.local/share/quarto/chrome-headless-shell/chrome-headless-shell-linux64/chrome-headless-shell

slides: ## Render the decks in docs/presentations to HTML, and print each to PDF, in docs/build/slides/ (needs Quarto)
	@ command -v quarto >/dev/null || { echo -e "$(ICON_ERROR) quarto not found; see docs/presentations/README.md"; exit 1; }
	@ test -x "$(SLIDES_CHROME)" || { echo -e "$(ICON_ERROR) no headless browser: run quarto install chrome-headless-shell, or set SLIDES_CHROME"; exit 1; }
	@ echo -e "$(BUILD_PRINT)$(ICON_PROGRESS) Rendering slides$(END_BUILD_PRINT)"
	@ mkdir -p $(REPO_ROOT)/temp/quarto-tmp
	@ cd $(DOCS_DIR)/presentations && TMPDIR=$(REPO_ROOT)/temp/quarto-tmp quarto render --quiet
	@ out=$(abspath $(DOCS_DIR))/build/slides; for html in $$out/*.html; do \
		profile=$$(mktemp -d -p $(REPO_ROOT)/temp); \
		"$(SLIDES_CHROME)" --no-sandbox --user-data-dir=$$profile --run-all-compositor-stages-before-draw \
			--virtual-time-budget=120000 --no-pdf-header-footer --print-to-pdf=$${html%.html}.pdf \
			"file://$$html?print-pdf" 2>/dev/null; \
		rm -rf $$profile; \
	done
	@ echo -e "$(BUILD_PRINT)$(ICON_DONE) Slides at $(DOCS_DIR)/build/slides$(END_BUILD_PRINT)"

check-docs: ## No consumer terms in architecture pages, the package or the tests; every page in the nav; one mermaid version; every link resolves; the generated reference is fresh
	@ python3 -I docs/tools/check_docs.py
	@ uv run python docs/tools/reference.py --check

fix-spec-links: ## Rewrite the relative links of openspec/specs that a change's archive left pointing at a moved or renamed file
	@ python3 -I docs/tools/check_docs.py --fix-spec-links

docs-reference: ## Rewrite the generated reference partials (public API, rp-generate usage) of the docs and llms.txt
	@ uv run python docs/tools/reference.py

check-diagrams: ## Render every [mermaid] block of the docs with the site's mermaid (MERMAID_VERSION)
	@ mkdir -p $(DIAGRAMS_DIR)
	@ python3 -I docs/tools/check_docs.py --mermaid-markdown $(DIAGRAMS_DIR)/all.md
	@ npx -y -p @mermaid-js/mermaid-cli@$(MERMAID_CLI_VERSION) -p mermaid@$(MERMAID_VERSION) \
		mmdc -q -p $(DOCS_DIR)/tools/puppeteer.json -i $(DIAGRAMS_DIR)/all.md -o $(DIAGRAMS_DIR)/rendered.md
	@ echo -e "$(BUILD_PRINT)$(ICON_DONE) Every diagram renders with mermaid $(MERMAID_VERSION)$(END_BUILD_PRINT)"

clean-docs: ## Remove built docs + node_modules
	@ rm -rf $(DOCS_DIR)/build $(DOCS_DIR)/node_modules

#-----------------------------------------------------------------------------
# Utilities
#-----------------------------------------------------------------------------
.PHONY: clean

clean: ## Remove build artifacts and caches
	@ echo -e "$(BUILD_PRINT)$(ICON_PROGRESS) Cleaning build artifacts and caches$(END_BUILD_PRINT)"
	@ rm -rf $(BUILD_PATH) $(REPO_ROOT)/reports
	@ rm -rf $(REPO_ROOT)/.pytest_cache $(REPO_ROOT)/.mypy_cache $(REPO_ROOT)/.ruff_cache
	@ rm -rf $(REPO_ROOT)/.import_linter_cache
	@ rm -rf $(REPO_ROOT)/coverage.xml $(REPO_ROOT)/coverage-containers.xml $(REPO_ROOT)/test-results.xml $(REPO_ROOT)/test-results-containers.xml $(REPO_ROOT)/.coverage
	@ rm -rf $(REPO_ROOT)/*.egg-info
	@ uv run ruff clean 2>/dev/null || true
	@ find . -type d -name __pycache__ -exec rm -rf {} + 2>/dev/null || true
	@ find . -type f -name "*.pyc" -delete 2>/dev/null || true
	@ echo -e "$(BUILD_PRINT)$(ICON_DONE) Clean complete$(END_BUILD_PRINT)"
