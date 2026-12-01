# Plan detail of tenant-prefix-registry (secondary)

Detail that `design.md` cites but does not hold, to keep it inside the MEDIUM budget.

## 1. The patterns (design D-1)

Written once, in `rp_prefixes.yaml`, as YAML single-quoted strings so the backslashes reach the
generated `re.compile` unchanged (the generated validator uses `fullmatch`, as `rp_tenancy.py`'s
`pattern_label` does).

`prefix_name`, Turtle 1.1 `PN_PREFIX` (`PN_CHARS_BASE ((PN_CHARS | '.')* PN_CHARS)?`), restricted to
the Basic Multilingual Plane (the range `#x10000-#xEFFFF` of `PN_CHARS_BASE` is left out: `\U`
escapes exist in Python but not in ECMAScript, the dialect of a consumer's generated JSON Schema).
Both patterns sit in `PrefixDeclaration`'s `slot_usage`, never on the global slots, which the
served request body reuses without a pattern (design D-1, D-2):

```
B  = A-Za-zÀ-ÖØ-öø-˿Ͱ-ͽͿ-῿‌-‍⁰-↏Ⰰ-⿯、-퟿豈-﷏ﷰ-�
C  = B + _\-0-9·̀-ͯ‿-⁀
pattern: '^[B](?:[C.]*[C])?$'   (B and C written out in the YAML)
```

`namespace_iri`: an absolute IRI (a scheme, `:`, then no space, control character or one of
`<>"{}|\^` and the backtick), ending in `#` or `/`:

```
pattern: '^[A-Za-z][A-Za-z0-9+.\-]*:[^\x00-\x20<>"{}|\\^`]*[#/]$'
```

## 2. Detail texts of the problems (design D-4)

| Field | `problem_detail` |
|---|---|
| `prefix_name`, form | "the prefix must be a Turtle PN_PREFIX: a letter first, then letters, digits, '_', '-' or '.', not ending in '.'" |
| `namespace_iri`, form | "the namespace must be an absolute IRI ending in '#' or '/'" |
| `prefix_name`, taken | "the tenant already declares the prefix '{prefix}'" |

The value sent is named in the detail; the holder's IRI never is (as `KeyConflict`).

## 3. The rule table of T1 (design, test design)

| Value | Field | Expected |
|---|---|---|
| `epo`, `epo-not`, `dct`, `a.b`, `a_b`, `cccev`, `x1`, `é`, `Ωmega` | prefix | accepted |
| `` (empty), `1a`, `-a`, `_a`, `.a`, `a.`, `a b`, `a:b`, `a/b`, ` epo` | prefix | refused |
| `EPO` beside `epo` | prefix | both accepted (case-sensitive) |
| `http://data.europa.eu/a4g/ontology#`, `http://data.europa.eu/m8g/`, `urn:x:y/` | namespace | accepted |
| `data.europa.eu/m8g/` (relative), `http://ex.org/a` (no end), `http://ex.org/a b/`, `http://ex.org/<a>/`, `` | namespace | refused |

## 4. The service sketch (design D-3)

```python
class PrefixDeclarations:
    def __init__(self, session: Session, *, view: SchemaView, iris: Iris, mapper: Mapper) -> None: ...
    async def entries(self) -> PrefixList: ...
    async def mapping(self) -> dict[str, str]: ...
    async def declare(self, prefix_name: str, namespace_iri: str) -> PrefixEntry: ...
    async def replace(self, object_id: str, prefix_name: str, namespace_iri: str, if_version: str) -> PrefixEntry: ...
    async def remove(self, object_id: str, if_version: str) -> None: ...

class PrefixRegistry:  # the face Collaboration.prefixes answers
    def __init__(self, core: PrefixDeclarations, *, rules: AccessRules, caller: VerifiedCaller, access: CallerAccess) -> None: ...
    # same five methods; READ for entries/mapping, MODIFY for the writes, on the tenant IRI
```

`Collaboration.__init__` stores `session`, `view`, `rules`, `iris`, `caller` and `access`; it
receives `mapper` but does not store it (`collaboration.py:57-62`), so task 1.4 adds
`self._mapper = mapper`. With the property, `collaboration.py` grows by about twelve lines (RISK-1).

W3 in full (design, worked examples):

```python
authorised = await kit.require_principal(t1, member, Action.READ)
async with kit.collaboration(authorised) as collaboration:
    mapping = await collaboration.prefixes.mapping()
```

`entries()` order (design D-3, E11): `find(PrefixDeclaration)` → `heads(iris)` → `graphs_with(RDF.type,
rp:PrefixDeclaration)`; join by IRI. A write after the heads gives a listed version older than the
content read, so a client's `If-Match` with it answers 409, never overwrites unseen content; a removal
after the heads leaves a head with no graph, dropped; a create after it, a graph with no head, dropped.

## 5. Stage boundaries

Stage 1 ends with a Python-only registry (model, service, collaboration, testkit) that a consumer can
call from a job or a service; stage 2 adds the routes, the problem type and the docs. One release
carries both (DEC-11), so a consumer upgrades once.

## 6. Docs and release note (design D-7)

- `docs/modules/ROOT/pages/howto/prefix-registry.adoc`: import the module, the routes, the service
  read, a job's read, the testkit helper, what the toolkit does not do (DEC-9); its question in
  `questions.adoc`; the four route rows in `reference/http-api.adoc`.
- Release note: the consumer's import line; the four names a consumer schema may no longer declare
  (`PrefixDeclarationBody`, `PrefixProblem`, `PrefixEntry`, `PrefixList`; `_clashes`,
  `typescript.py:250-264`; Q-15); `rp_prefixes.ts` written for every consumer, since served schemas
  import the module (`_shared`, `typescript.py:337`; Q-16).
