# Equivalent mutants

The mutants `make mutation` leaves alive, each with why no test should kill it (test-debt-paydown
PD-12). The selection is `setup.cfg [mutmut]` (mutmut 3.8.1); after stage 3 it leaves exactly the 33
of the first two sections; later themes have their own. A survivor that is not in this file is a gap to close or to add here with its reason.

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

<<<<<<< HEAD
## Access services (assurance-retrofit 5.4)

Names below are under `rdf_persistence.access.services.`.

### No legal input tells them apart

- `body_completion.x_completed_body__mutmut_11`, `__mutmut_30`: `seen` is none exactly when
  `stored` is, so `and` and `or` between the two tests agree.
- `body_completion.x__with__mutmut_6`, `hidden_statements.x_without_hidden__mutmut_5`:
  `override=None` is as false as `override=False`.
- `role_permissions.xǁRolePermissionsǁhidden__mutmut_5`, `__mutmut_10`: `implied` only adds the ban of
  `read` to the actions that imply it, and `read` is asked here.
- `guard.xǁCallerGuardǁ_require_not_prohibited__mutmut_9`: `implied=None` is as false as `False`.
- `guard.xǁCallerGuardǁ_decide__mutmut_7`: `{None}` and the empty set both lack the assignee.
- `caller_access.x__caller_access__mutmut_8`, `__mutmut_14`, `__mutmut_15`: the graph IRI only says
  where the tracking slots are read; the query selects no statement about it, and `CallerAccess`
  keeps none of those slots.
- `policy_contracts.x_no_prohibition_applies_to_the_verb__mutmut_1`: the condition it delegates to
  never reads its `self`.
- `role_permissions.xǁRolePermissionsǁrelation_actions__mutmut_10`,
  `role_permissions.xǁRolePermissionsǁgranted__mutmut_11`: a direct grant has no role; `""` and
  `"XXXX"` differ only for a policy that defines a role of mutmut's own marker as its name.

### Never ends, so no assertion can reach it

- `hidden_statements.x__reachable__mutmut_6`: the walk stops popping its queue, so any graph with a
  subject to walk from loops; mutmut reports the timeout.

Not equivalent, but reported as a timeout in some runs:

- `hidden_statements.x__reachable__mutmut_10`: following only links to subjects already seen loops
  on a graph that links back, and otherwise walks too little. It is killed when a test of the latter
  runs first, and times out when the former does.

### Only the prefix a namespace is written with changes

Prefixes are no part of a graph. With `override`, a namespace that rdflib binds by default takes the
source graph's prefix instead of rdflib's: no statement changes.

- `body_completion.x__with__mutmut_9`, `__mutmut_10`
- `hidden_statements.x_without_hidden__mutmut_8`, `__mutmut_9`

### Only a message's wording changes (DEC-3)

- `body_completion.x__require_whole__mutmut_23`, `body_completion.x__require_none_stated__mutmut_4`
- `agent_ceilings.xǁAgentCeilingsǁrequire__mutmut_4`
- `role_permissions.xǁRolePermissionsǁvalidate_ends__mutmut_12`, `__mutmut_15`
- `role_permissions.xǁRolePermissionsǁscope__mutmut_7`
- `access.xǁAccessRulesǁ_require__mutmut_8`, `__mutmut_17`, `__mutmut_26`, `__mutmut_42`
- `access.xǁAccessRulesǁ_require_tenant_creation__mutmut_7`, `__mutmut_8`, `__mutmut_9`
- `slot_rules.xǁSlotRulesǁ_resolved__mutmut_2`, `__mutmut_3`, `__mutmut_4`
- `identity.x__warn_without_names__mutmut_1`, `__mutmut_5`, `__mutmut_6`: the log message; its step
  and error type are asserted
- `policy_file.x_load_policy__mutmut_3`, `__mutmut_8`, `__mutmut_9`: what an unreadable file is
  called; the file's path is still named
- `policy_file.x_load_policy__mutmut_25`, `__mutmut_26`,
  `policy_file.x__definition__mutmut_27`, `__mutmut_28`,
  `policy_file.x__validated__mutmut_4`, `__mutmut_6`: separators and sentence text

## Persistence, read side (assurance-retrofit 5.5)

Names are under `rdf_persistence.persistence.services.`.

### Only an error message's wording changes (DEC-3)

- `sparql_catalogue.xǁSparqlCatalogueǁwalk__mutmut_6`, `_7`, `_11`
- `typed_values.x_refuse_lang_string__mutmut_7`, `_8`
- `list_parameters.x__refuse__mutmut_7`, `_8`
- `list_request.x_list_request__mutmut_5`, `_6`, `_7`
- `keyset_query.x_keyset_split__mutmut_9`, `_10`, `_11`
- `schema_lookup.xǁSchemaLookupǁcheck_value__mutmut_10`
- `listing_query.x_total_of__mutmut_8`, `_9`, `_10`, `_11`: assertions on the store's own answer
- `aggregate_reads.xǁAggregateReadsǁ_walk_plan__mutmut_3`
- `loading.x__parse_jsonld__mutmut_11`, `loading.x__parse__mutmut_13`: the type name that stands in
  for an error with no text
- `jsonld.x_triples_of__mutmut_32`, `_33`, `_34`
- `listing.xǁListingsǁ_hop__mutmut_13`, `_14`, `_22`, `_23`
- `cursor.x__key_term__mutmut_7`, `_19`, `_20`, `_21`, `_24`, `_25`, `_26`
- `cursor.x_decode__mutmut_12`, `_13`, `_14`, `_16`, `_17`, `_18`, `_22`, `_23`, `_24`
- `cursor.x_cursor_page__mutmut_14`

### No legal input tells them apart

- `sparql_catalogue.xǁSparqlCatalogueǁpage__mutmut_12`, `_13`: `roots_query` given no limit or
  offset reads the plan's own, which are the values passed
- `search_query.x_search_query__mutmut_12`: SPARQL keywords have no case
- `keyset_query.x_keys_of__mutmut_2`: `cast` ignores its type at run time
- `aggregate_reads.xǁAggregateReadsǁ_root_values__mutmut_18`, `_22`: as above
- `aggregate_reads.xǁAggregateReadsǁgraphs_with__mutmut_19`: `?ANY` is as free a variable as `?any`
- `schema_lookup.xǁSchemaLookupǁidentifier__mutmut_3`, `_5`: `use_key` of `None`, or left to its
  default, is `False`
- `typed_values.x_typed_value__mutmut_7`: every slot the callers pass is induced, so it has a range
- `listing_query.x__membership_parts__mutmut_36`: `_asked_roots` treats `None` as the empty list
- `listing_query.x__order_key__mutmut_3`: an IRI or blank node sorts as its text either way
- `listing_query.x__order_key__mutmut_11`, `_13`, `listing_query.x__stamp_order_key__mutmut_12`:
  the keys keep their order, a root with no value still first
- `list_request.x__paging__mutmut_7`, `_9`: `_number` treats `None` like the empty list
- `decoding.x_error_text__mutmut_5`, `_6`, `_7`, `_8`, `_9`, `_10`: they change which other fields
  a fault carries, and only `loc` and `msg` are read
- `jsonld.x_expand_id__mutmut_2`, `_3`: they differ only for an empty prefix, which no context can
  define
- `jsonld.x_term_map__mutmut_20`: PyLD maps a term set to null to an `@id` of null, never to `None`
- `cursor.x_encode__mutmut_6`, `_8`, `_10`, `_11`, `cursor.x__dumped__mutmut_2`, `_4`, `_6`, `_7`:
  every field is a text, number, boolean or list of them, dumped the same in any mode
- `cursor.x_encode__mutmut_18`: the base64 of a JSON object never ends in `X`
- `cursor.x__key_term__mutmut_11`, `_12`, `_14`: the one triple parsed always has that subject and
  predicate
- `cursor.x_decode__mutmut_7`: the padding differs only by what the decoder ignores or refuses
  either way

### Only a timeout detects them

- `jsonld.x__refuse_unreadable_iris__mutmut_2`, `jsonld.x__refuse_dropped_properties__mutmut_2`:
  the walk never ends, which mutmut's own timeout reports

## Persistence, write side (assurance-retrofit 5.5)

Names are under `rdf_persistence.persistence.services.`.

### Only an error message's wording changes (DEC-3)

- `unit_of_work.xǁUnitOfWorkǁ_refuse_batches__mutmut_2`, `_3`, `_4`, `_7`
- `store.xǁToolkitStoreǁquery__mutmut_5`, `_6`, `_7`
- `store.xǁToolkitStoreǁupdate__mutmut_5`, `_6`, `_7`
- `guard_port.x__unwired_absence_guard__mutmut_2`, `_3`, `_4`, `_5`
- `transaction.xǁTransactionǁ_require_open_of__mutmut_2`, `_3`, `_4`, `_5`, `_6`, `_7`
- `dependence.x_pointed_whole__mutmut_12`, `_13`, `_14`, `_15`, `_16`, `_17`, `_18`: how many values
  are wanted; the refusal still names the part
- `mapper.xǁMapperǁserved__mutmut_4`, `_5`
- `cascade.xǁCascadeǁ_discover__mutmut_28`, `_29`
- `unique_keys.x_key_conflict__mutmut_11`, `_13`, `_15`, `_16`: the separator and which sentence
- `commit_refusals.xǁCommitRefusalsǁ_refused_by_store__mutmut_6`: `within_commit` words the message
- `commit_refusals.xǁCommitRefusalsǁ_reasons__mutmut_3`, `_5`: the result is sorted by root again;
  only which of two reasons of one root is kept changes
- `part_class.xǁPartClassesǁof__mutmut_31`, `_32`, `_33`, `_36`: the separators and the word for
  "no type"
- `part_class.x__refuse_twins__mutmut_7`, `_8`: the advice of the refusal
- `graph_reader.xǁGraphReaderǁ_value__mutmut_41`, `_43`, `_45`, `_53`, `_54`, `_55`

### No legal input tells them apart

- `unit_of_work.xǁUnitOfWorkǁ_write_batch__mutmut_6`, `_9`, `_10`: `zip` over lists of one length
- `unit_of_work.x__same_triples__mutmut_6`: `cast` ignores its type at run time
- `mapper.xǁMapperǁ_triples__mutmut_1`: the same value by another spelling
- `dependence.x__key__mutmut_13`, `_16`, `_17`, `_20`: no IRI holds a space
- `dependence.x_holding_wholes_query__mutmut_3`, `_5`, `_7`: the order of the `VALUES` rows
- `unique_keys.x__values__mutmut_4`, `_7`, `_12`: predicates and values of a claim have one length
- `unique_keys.x_duplicates__mutmut_12`: splitting on any blank is splitting on a space for IRIs
- `outbox.x__mark_key__mutmut_4`, `_5`: only invalid marks are compared with each other
- `commit_request.xǁCommitRequestǁ_change__mutmut_13`, `_15`: a created or replaced root always has
  collected triples
- `commit_request.xǁCommitRequestǁ_overtaken_is_stored__mutmut_2`: `send` publishes only with an
  activity
- `commit_refusals.xǁCommitRefusalsǁ_refused_by_store__mutmut_3`: `None` is as false as `False`
- `part_class.x__stored_types__mutmut_2`, `_4`: IRIs sort as their text does
- `mapper.xǁMapperǁto_triples__mutmut_1`: `cast` ignores its type at run time
- `graph_writer.xǁGraphWriterǁ_term__mutmut_1`, `graph_writer.xǁGraphWriterǁ_write_part__mutmut_1`:
  the defaults of private methods whose callers all pass `values`
- `graph_reader.xǁGraphReaderǁread_root__mutmut_15`: `None` is as false as `False`
- `graph_reader.xǁGraphReaderǁ_value__mutmut_57`, `_58`: they differ only for a blank node in a
  text slot, which no toolkit write stores; a test would pin the label it reads as
- `graph_reader.x__by_text_and_tag__mutmut_10`: a valid slot never holds both a tagged and an
  untagged literal, so the key of "no tag" is only compared with itself
