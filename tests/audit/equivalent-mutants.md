# Equivalent mutants

The mutants `make mutation` leaves alive, each with why no test should kill it (test-debt-paydown
PD-12). The selection is `setup.cfg [mutmut]` (mutmut 3.8.1); after stage 3 it leaves exactly the 33
below. A survivor that is not in this file is a gap to close or to add here with its reason.

## No legal input tells them apart

- `rdf_persistence.iris.services.iris.x_draw_id__mutmut_10`: `spec.length or 1` differs from
  `or 0` only for a random id with no length, which `check_iri_policy` refuses before any id is drawn.
- `rdf_persistence.iris.services.iris.xǁIrisǁ_probe_types__mutmut_6`: the probe type `""` is used
  only when the template has no `{type}`, and such a template ignores the type it is given.
- `rdf_persistence.iris.services.iris.xǁIrisǁprincipal__mutmut_17`: `quote(sub, safe="XXXX")` only
  adds `X` to the characters left unquoted, and letters are never quoted.

## Only an error message's wording changes (DEC-3)

An error message's wording is not behaviour a caller relies on: no code branches on it, and the
values a refusal must name are asserted where they are read. Each mutant below replaces a message,
or a type name inside it, with other text or with `None`.

- `rdf_persistence.iris.domain.layout.x_root_of_graph__mutmut_11`
- `rdf_persistence.core.domain.exceptions.xǁMessageLimitExceededǁ__init____mutmut_6`: the suffix
  when no message is named
- `rdf_persistence.core.domain.sparql.x__literal__mutmut_6`
- `rdf_persistence.core.domain.sparql.x_term__mutmut_10`
- `rdf_persistence.core.domain.sparql.x_term__mutmut_13`
- `rdf_persistence.core.domain.sparql.x__joined__mutmut_3`
- `rdf_persistence.core.domain.sparql.x_join__mutmut_3`
- `rdf_persistence.core.domain.sparql.x_join__mutmut_8`
- `rdf_persistence.core.domain.sparql.x_join__mutmut_9`
- `rdf_persistence.core.domain.sparql.x_union__mutmut_3`
- `rdf_persistence.core.domain.sparql.x_union__mutmut_9`
- `rdf_persistence.core.domain.sparql.x_union__mutmut_10`
- `rdf_persistence.core.domain.sparql.x_match_patterns__mutmut_3`
- `rdf_persistence.core.domain.sparql.x_contains_patterns__mutmut_3`
- `rdf_persistence.core.domain.sparql.x_contains_patterns__mutmut_7`
- `rdf_persistence.core.domain.sparql.x_contains_patterns__mutmut_8`
- `rdf_persistence.core.domain.sparql.x_value_patterns__mutmut_3`
- `rdf_persistence.core.domain.sparql.x_absent_patterns__mutmut_3`
- `rdf_persistence.core.domain.sparql.x_optional_value_patterns__mutmut_3`
- `rdf_persistence.core.domain.sparql.x_count__mutmut_6`
- `rdf_persistence.core.domain.sparql.x_order_by__mutmut_3`
- `rdf_persistence.core.domain.sparql.x_checked_group__mutmut_3`: the refusal reason, which
  `migrations.py` only copies into its own message
- `rdf_persistence.core.domain.sparql.x_checked_group__mutmut_25`: as above
- `rdf_persistence.core.domain.sparql.x__parsed__mutmut_5`: as above
- `rdf_persistence.core.domain.sparql.x__any_node_problem__mutmut_2`: as above
- `rdf_persistence.core.domain.sparql.x__any_node_problem__mutmut_6`: as above
- `rdf_persistence.core.domain.sparql.x__any_node_problem__mutmut_7`: as above
- `rdf_persistence.core.domain.sparql.x__template_node_problem__mutmut_3`: as above
- `rdf_persistence.tenancy.services.tenant_move.x_check_graphs__mutmut_11`
- `rdf_persistence.iris.services.iris.xǁIrisǁ_require_application_apart__mutmut_3`: `IRIs` written
  `iris` in the refusal's sentence

## Tenancy services (assurance-retrofit 5.6)

Names are under `rdf_persistence.tenancy.services.`.

### Only an error message's wording changes (DEC-3)

- `iri_policy_guard.x_guard_iri_policy__mutmut_28`, `_48`, `_49`, `_50`, `_51`, `_54`, `_58`, `_59`
- `iri_policy_guard.x__require_same__mutmut_9`: the separator between the differing field names
- `tenant_roots.xǁTenantRootsǁvet_root__mutmut_7`
- `tenant_roots.xǁTenantRootsǁpart_with_iri__mutmut_3`, `_4`, `_5`, `_6`
- `application_database.xǁApplicationDatabaseǁsession__mutmut_3`
- `application_database.xǁApplicationDatabaseǁiri__mutmut_10`
- `database_migration.xǁDatabaseMigrationǁ_stamp_of__mutmut_46`: the cause "there is no stamp"
  wrapped in other letters
- `database_migration.x_not_forward__mutmut_2`
- `tenant_archive.x__finish__mutmut_3`, `_15`, `_16`, `_17`

### Only a log message's wording changes

A record is found and read by its `rp.step` and its attributes, which are asserted; nothing reads
the sentence.

- `grant_report.x_report_grants__mutmut_2`, `_8`, `_9`
- `tenant_sweep.x__delete_blobs__mutmut_6`, `_10`, `_11`
- `sweep.x__sweep__mutmut_32`, `_44`, `_48`, `_49`
- `sweep.x__report_misplaced__mutmut_5`, `_9`, `_10`
- `sweep.x__drop_orphans__mutmut_31`, `_35`, `_36`
- `database_migration.xǁDatabaseMigrationǁ_apply__mutmut_67`, `_71`, `_72`

### No legal input tells them apart

- `store_wiring.x__refuse_bad_store_name__mutmut_2`, `_3`, `_4`, `_5`, `_6`, `_7`, `_8`, `_9`,
  `_10`, `_11`, `_14`: the placeholders of a probe record of which only `store_name` is validated
- `migration_runner.x_migrate_shared__mutmut_1`, `_2`: `granted` is always assigned from the system
  database, which is always migrated first, before it is returned
- `database_migration.xǁDatabaseMigrationǁ_apply__mutmut_1`: the default of a private method whose
  one caller passes `grants`
- `database_migration.xǁDatabaseMigrationǁ_apply__mutmut_74`: `cast` ignores its type at run time
- `tenant_roots.xǁTenantRootsǁrelabel_root__mutmut_20`, `_21`: a shallow copy is enough, only the
  label is reassigned between the copy and the validators, which get deep copies
- `tenant_roots.xǁTenantRootsǁpart_with_iri__mutmut_15`, `_17`: `use_key` of `None`, or left to its
  default, is `False`
- `tenant_roots.xǁTenantRootsǁvet_root__mutmut_13`, `_18`: the first decode is read only for its
  label, which the tracking graph does not hold
- `tenant_roots.xǁTenantRootsǁvet_root__mutmut_56`, `_61`: they differ only for a body with
  statements about `{tenant}/graph`, which is no graph of the tenant root (its bookkeeping is about
  `{tenant}/meta`); a test would pin that, not a behaviour
- `tenant_archive.x__finish__mutmut_20`, `_21`: another bounded chunk size
- `tenant_lifecycle.xǁTenantLifecycleǁfinish_deletion__mutmut_3`: the session only removes the
  access record, which names no principal
