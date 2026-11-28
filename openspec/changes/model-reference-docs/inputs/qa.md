# Q&A record of `model-reference-docs` (secondary; never deleted or groomed)

The planner ran as a subagent and could not ask the developer. Each question below has the
planner's recommendation, taken as a provisional decision (`DEC-n (provisional: Q-n)`) so the PLAN
could be derived. The developer's answers, when given, are added under each question with the
date; a reversed answer is a logged re-shape of the EPIC.

## Round 1 (asked 2026-11-28; answered by the developer 2026-11-28, through the coordinator)

Answers: Q-1 (b), Q-2 (a), Q-4 (a), Q-5 (a), each as recommended. **Q-3 (b), not the
recommendation (a)**: the reference reads the roles file and adds a roles table to the page of the
access module. The developer's brief for it: locate the roles file the way it is located today,
never by a second rule; carry the table in the module that defines the access classes, else the
root schema's module; show what the roles file holds, deterministically; make the roles file a
manifest input when `docs` is set; fail the docs step on a broken roles file. Recorded as DEC-6
and design D-9; DEC-2, DEC-5, DEC-7, DEC-8 lose "provisional".

What the planner found for Q-3: the converter writes `<root-name>.roles.yaml` (`ROLES_SUFFIX`,
`uml/roles.py`) into its `--out`, beside the schemas, and treats any other `*.roles.yaml` there as
stale; no generator key names the file, and the service is given its path. The reference reuses
that rule (the suffix beside the root schema). A roles file holds only `role`, `level` and
`actions` (`RoleDefinition`): no IRI, no description, so the table shows neither; it adds the
transitions that name each role, read from the workflow files. The toy's `library_roles.yaml` does
not follow the rule and is renamed `library.roles.yaml`.

Scenario sign-off: the developer signed off the scenarios of round 1 on 2026-11-28, except the
roles scenarios added after it (spec requirement "The reference shows the roles of the roles file
beside the schema", features S5 and S6), which are signed off with the gate result. The
developer signed off S5 and S6 on 2026-11-28, after the gate (9.1).

**Q-1. How do we build the AsciiDoc writer: the stock `gen-doc` with AsciiDoc templates, a
subclass of `DocGenerator`, or our own code?**

- (a) Stock `gen-doc --template-directory` with `*.adoc.jinja2` templates. It does not fit:
  `DocGenerator` accepts only the formats markdown, rst, html and latex, writes one file per
  class, slot, enum, type, subset and schema plus an index, straight to disk, and its link helpers
  write Markdown. We need one file per module, in memory, for the staging folder.
- (b) Subclass `DocGenerator` as `mermaid.py` subclasses `MermaidClassDiagramGenerator`: keep its
  `name`, `uri` and `cardinality` helpers, open the schema through the metamodel import map, render
  one `<module>.adoc` per module from the toolkit's own template and view-models. Never call
  `serialize`.
- (c) Our own code over `SchemaView`, no stock generator.

Recommendation: (b). It is the rung AGENTS.md asks for (extend the stock generator where it falls
short) and the pattern the diagrams already use, so the cardinality text matches the diagram's.
Taken as DEC-2.

**Q-2. Where does the generator find the workflow files?**

- (a) By convention: `*.workflow.yaml` in the root schema's folder and in its `workflows/`
  subfolder, which is where `rp-uml2linkml` writes them and where the toy keeps its one.
- (b) A new target key `workflows = "<folder>"` (and a flag). The toy keeps its file beside the
  schema, which a `relative_path` cannot name (`.` is refused), so the toy would move its file.
- (c) Workflow name only, from the class's `workflow` annotation; no file read.

Recommendation: (a). No new key; it finds both layouts in use today; a class whose workflow has no
file still shows the name. Taken as DEC-5.

**Q-3. Does the reference read the roles file?**

- (a) No. A class's reference needs the role names on its workflow's transitions, which the
  workflow file carries. A table of roles (level, actions) is an access reference, not a class
  reference; a follow-up issue if wanted.
- (b) A `roles` key; its roles table is appended to the fragment of the module that defines the
  tenant access class.
- (c) A separate fragment `<roles-file-stem>.adoc` beside the module fragments.

Recommendation: (a). It keeps the fragment per module and the appetite MEDIUM; the issue's need
list names no role facts beyond the workflow. Was DEC-6 provisionally; the developer chose (b), see the answers above.

**Q-4. How do the fragments link a range to its class, and which anchors do they set?**

- (a) Each class and enum section gets the anchor `<default_prefix>_<Name>` of the module that
  defines it (`lib_Book`); a range defined in the target's own modules links with `<<lib_Book,Book>>`,
  which resolves when every fragment of the target is included on one page (as MWB2 does with the
  diagrams); a range defined elsewhere (the toolkit's classes, `string`) is plain code text.
- (b) As (a), but links are `xref:{rp-model-page}#lib_Book[Book]`, the page set by an attribute the
  consumer defines, so fragments may be spread over several pages.
- (c) Anchors from the class IRI (`bibo_Book`). Two classes may share one class IRI, so anchors
  could clash.

Recommendation: (a). It works for the one consumer's layout with no attribute to set; (b) can be
added later without changing anchors. Taken as DEC-7.

**Q-5. Which slots does a class's table list?**

- (a) The slots the class declares or narrows (`slots`, `attributes`, `slot_usage`), without the
  `internal` ones, as the diagram does; the parent and the mixins are named, so inherited slots
  are one link away.
- (b) Every induced slot, the toolkit's (`label`, `description`, `created_by`, ...) included.

Recommendation: (a). It matches the diagram and MWB2's own tables ("the tables list only what the
model adds"); (b) repeats the toolkit's slots on every class. Taken as DEC-8.

## Test-scenario interview (planner's own, for the developer to sign off)

What the change must prove, drafted from the issue's acceptance and the error matrix; the
scenarios are in `features/model_reference.feature`:

1. The toy library's reference equals the committed pages (the golden file).
2. One page per module that defines a class or an enum; none for the metamodel's modules.
3. A root, a part, a dependent root, a tenant root and an abstract root each say so.
4. A class under a workflow shows its states, initial state and transitions with roles.
5. A changed workflow file, a changed schema and a page edited by hand each make `--check` fail.
6. A table cell survives a description holding `|` and `{name}`.
7. An invalid or duplicated workflow file fails the run and writes nothing.

## Risk question (planner's own)

What outside could change: LinkML's `DocGenerator` helpers (an upgrade changes cardinality text);
the consumer's page layout (fragments split over pages); UML notes gaining AsciiDoc-like text.
Who is hurt: the consumer's readers (a broken table or link), never the running service. What we
do: golden test, escaping, documented include. What we accept: rare markup quirks in free text.
Recorded as RISK-1 to RISK-7 in `design.md`.
