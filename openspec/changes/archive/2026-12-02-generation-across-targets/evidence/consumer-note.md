Subject: rdf-persistence `generation-across-targets`: what changes for your project

The toolkit change `generation-across-targets` (#648, #651, #649) is merged into `develop` and
ships in the next release after 0.24.0 (version not cut yet). Three things change for you.

1. The converter names the package (#648)
   Add one key to the settings file you pass to `rp-uml2linkml --prefixes`:

       python_package: <the package of the rp-generate target that generates these schemas>

   Every converted module and the root schema then carry the `python_package` annotation, so
   your value targets import the converted classes instead of generating a second copy. Drop the
   annotations you add by hand after conversion. The value must equal that target's `package`
   (a different value fails the import check); a value that is not a dotted Python name stops
   the converter with exit 2.

2. The lock reset replaces deleting the lock (#651)
   On the `[[tool.rp-generate]]` entry of each target whose deployments are re-seeded, never
   migrated, add:

       reseeds = true

   In the re-seed runbook, replace the step that deletes `schema.lock.json` with:

       rp-generate --reset-lock     (or your generate target with the flag passed through)

   It accepts, at an unchanged version, the changes the lock refuses, prints one line per change
   (`rp-generate: --reset-lock: <schema>: accepted at version <v>: <change>`) and records them in
   the lock's `reset_changes`. Commit the lock. It is refused when the migrations folder holds a
   migration file, when the version changed, with `--check`, or when no target has both
   `migrations` and `reseeds = true`. Only the targets that declare `reseeds` are reset.
   Runbook: howto/migrate.adoc, section "Accept a change at the same version, for a project that
   re-seeds". Note: a lock with `reset_changes`, or an entry with `reseeds`, is refused by an
   older toolkit.

3. One IRI, one element, across the project (#649) - BREAKING
   `rp-generate` now checks every target's schemas together before writing anything (rule
   `project_iri`, `--check` included): two classes or enums, a class or enum and a slot or enum
   value, a slot and an enum value, or slots of two ranges on one IRI are refused, inside one
   target too. Technical schemas are left out; a schema several targets import counts once.
   Two slots with different names but one range on one IRI pass across targets, so your
   `release_tag` / `tag` pair passes. You may drop your own IRI guard test once you are on this
   release. If the check refuses something, the line names the IRI and each element with its
   schema: give each its own IRI, or import the module that defines it.

Docs: user-manual/generate.adoc (the `reseeds` key, `--reset-lock`, the section "One IRI names one
element across the targets"), howto/uml-to-linkml.adoc (the `python_package` key), CHANGELOG.
