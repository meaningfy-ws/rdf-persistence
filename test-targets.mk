# The target-specific variables of the Makefile's test targets, included by it (checkmake reads such a
# line as a second target).

test-ui: export PYTEST_N = 2

# A worker and its stack take 3072 MB and one core slot (test-queue-core-slots D-7, D-12); the range is
# CONTAINERS_MIN to CONTAINERS_MAX in the Makefile.
test-containers: export TEST_QUEUE_SLOTS = $(CONTAINERS_MIN)-$(CONTAINERS_MAX)
test-containers: export PYTEST_WORKER_MB = 3072
test-containers: export TEST_QUEUE_MB = 3072

# The seed run records into its own file; `selection_data seed` cleans the earlier files, runs
# pytest and swaps the file over .testmondata, all inside the queue (PD-7 of agent-test-control
# and test-control-testkit).
test-seed: export TESTMON_DATAFILE = .testmondata.seed

# test-changed never syncs, and neither does its test-fast fallback (test-control-testkit PD-6).
test-changed: export UV_NO_SYNC = 1

check-all: export MAXFAIL ?= 5
