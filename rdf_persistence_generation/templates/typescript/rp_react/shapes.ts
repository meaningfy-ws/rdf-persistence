import { Parser, Store } from "n3";
import type { Term } from "n3";

// The reader: the service's shapes (Turtle) and JSON-LD context, read once, become one ordered field list
// per served class (react-layer D-3). A pure function of its inputs: it fetches nothing and imports no React.

export type FieldKind =
  | "text"
  | "multiline"
  | "boolean"
  | "integer"
  | "decimal"
  | "date"
  | "datetime"
  | "url"
  | "choice"
  | "reference"
  | "langText"
  | "part"
  | "other";

export interface Group {
  iri: string;
  label: string;
  order: number;
}

export interface Field {
  key: string;
  path: string;
  title: string;
  help?: string;
  order: number;
  group?: Group;
  kind: FieldKind;
  required: boolean;
  multiple: boolean;
  minCount: number;
  maxCount?: number;
  minLength?: number;
  maxLength?: number;
  pattern?: string;
  min?: number | string;
  max?: number | string;
  choices?: string[];
  target?: string;
  readOnly: boolean;
  editor?: string;
  viewer?: string;
}

export interface ClassForm {
  name: string;
  classIri: string;
  title: string;
  help?: string;
  fields: Field[];
}

export class ShapeError extends Error {
  constructor(message: string) {
    super(message);
    this.name = "ShapeError";
  }
}

const SH = "http://www.w3.org/ns/shacl#";
const SHUI = "http://www.w3.org/ns/shacl-ui/";
const RDF = "http://www.w3.org/1999/02/22-rdf-syntax-ns#";
const RDFS = "http://www.w3.org/2000/01/rdf-schema#";
const XSD = "http://www.w3.org/2001/XMLSchema#";
const RP = "https://meaningfy.ws/ns/rdf-persistence#";

// The hint IRIs: those of the generator's form_terms.py, plus sh:group and sh:order of SHACL core.
const HINT_IRIS = {
  group: `${SH}group`,
  order: `${SH}order`,
  readOnly: `${SHUI}readOnly`,
  editor: `${SHUI}editor`,
  viewer: `${SHUI}viewer`,
  references: `${RP}references`,
};

const INTEGERS = ["integer", "int", "long", "short", "nonNegativeInteger", "positiveInteger"];
const DECIMALS = ["decimal", "double", "float"];
const MULTILINE_EDITORS = ["textArea", "richText"];
const NO_ORDER = Number.MAX_SAFE_INTEGER;

type Json = Record<string, unknown>;

interface ContextTerm {
  key: string;
  iri: string;
  scoped: Map<string, string>;
}

interface Vocabulary {
  prefixes: Map<string, string>;
  vocab?: string;
  terms: ContextTerm[];
}

const isObject = (value: unknown): value is Json =>
  typeof value === "object" && value !== null && !Array.isArray(value);

const isAbsolute = (value: string): boolean => /^[a-z][a-z0-9+.-]*:\/\//i.test(value);

/** The IRI a context value stands for: absolute, `prefix:local`, or a bare word under `@vocab`. */
function expand(value: string, prefixes: Map<string, string>, vocab?: string): string {
  if (isAbsolute(value)) return value;
  const colon = value.indexOf(":");
  if (colon > 0) {
    const base = prefixes.get(value.slice(0, colon));
    if (base !== undefined) return base + value.slice(colon + 1);
  }
  return vocab !== undefined ? vocab + value : value;
}

const isNamespace = (value: string): boolean => isAbsolute(value) && /[/#]$/.test(value);

function idOf(definition: unknown): string | undefined {
  if (typeof definition === "string") return definition;
  if (isObject(definition) && typeof definition["@id"] === "string") return definition["@id"];
  return undefined;
}

function readContext(document: Json): Vocabulary {
  const inner = document["@context"];
  const context = isObject(inner) ? inner : document;
  const prefixes = new Map<string, string>();
  for (const [name, value] of Object.entries(context)) {
    if (typeof value === "string" && !name.startsWith("@") && isNamespace(value)) prefixes.set(name, value);
  }
  const vocab = typeof context["@vocab"] === "string" ? (context["@vocab"] as string) : undefined;
  const terms: ContextTerm[] = [];
  for (const [key, definition] of Object.entries(context)) {
    if (key.startsWith("@") || prefixes.has(key)) continue;
    const id = idOf(definition);
    if (id === undefined || id.startsWith("@")) continue;
    const scoped = new Map<string, string>();
    const inside = isObject(definition) ? definition["@context"] : undefined;
    if (isObject(inside)) {
      for (const [name, value] of Object.entries(inside)) {
        const target = idOf(value);
        if (target !== undefined) scoped.set(expand(target, prefixes, vocab), name);
      }
    }
    terms.push({ key, iri: expand(id, prefixes, vocab), scoped });
  }
  return { prefixes, vocab, terms };
}

/** The shortest `prefix:local` form of an IRI under the context's prefixes, else the IRI itself. */
function compact(iri: string, prefixes: Map<string, string>): string {
  let best: string | undefined;
  let length = 0;
  for (const [name, base] of prefixes) {
    if (iri.startsWith(base) && iri.length > base.length && base.length > length) {
      best = `${name}:${iri.slice(base.length)}`;
      length = base.length;
    }
  }
  return best ?? iri;
}

const localName = (iri: string): string => iri.slice(Math.max(iri.lastIndexOf("#"), iri.lastIndexOf("/")) + 1);

/** `TextAreaEditor` is the annotation name `textArea`; `IRIViewer` is `iri`. */
function hintName(iri: string): string {
  const name = localName(iri).replace(/(Editor|Viewer)$/, "");
  return name === name.toUpperCase() ? name.toLowerCase() : name.charAt(0).toLowerCase() + name.slice(1);
}

function kindOfDatatype(datatype: string | undefined, editor: string | undefined): FieldKind {
  if (datatype === `${RDF}langString`) return "langText";
  if (datatype === undefined || !datatype.startsWith(XSD)) return "other";
  const name = datatype.slice(XSD.length);
  if (name === "string") return editor !== undefined && MULTILINE_EDITORS.includes(editor) ? "multiline" : "text";
  if (name === "boolean") return "boolean";
  if (INTEGERS.includes(name)) return "integer";
  if (DECIMALS.includes(name)) return "decimal";
  if (name === "date") return "date";
  if (name === "dateTime") return "datetime";
  if (name === "anyURI") return "url";
  return "other";
}

class Graph {
  constructor(private readonly store: Store) {}

  one(subject: Term, predicate: string): Term | undefined {
    return this.store.getObjects(subject, predicate, null)[0];
  }

  all(subject: Term, predicate: string): Term[] {
    return this.store.getObjects(subject, predicate, null);
  }

  text(subject: Term, predicate: string): string | undefined {
    return this.one(subject, predicate)?.value;
  }

  number(subject: Term, predicate: string): number | undefined {
    const value = this.text(subject, predicate);
    return value === undefined || Number.isNaN(Number(value)) ? undefined : Number(value);
  }

  list(head: Term): Term[] {
    const items: Term[] = [];
    let node: Term | undefined = head;
    while (node !== undefined && node.value !== `${RDF}nil`) {
      const first = this.one(node, `${RDF}first`);
      if (first !== undefined) items.push(first);
      node = this.one(node, `${RDF}rest`);
    }
    return items;
  }

  nodeShapes(): Term[] {
    return this.store.getSubjects(`${RDF}type`, `${SH}NodeShape`, null);
  }
}

/** A bound, either a number or the text of a non-numeric literal such as a date. */
function bound(graph: Graph, subject: Term, predicate: string): number | string | undefined {
  return graph.number(subject, predicate) ?? graph.text(subject, predicate);
}

function groupOf(graph: Graph, property: Term): Group | undefined {
  const node = graph.one(property, HINT_IRIS.group);
  if (node === undefined) return undefined;
  return {
    iri: node.value,
    label: graph.text(node, `${RDFS}label`) ?? localName(node.value),
    order: graph.number(node, HINT_IRIS.order) ?? NO_ORDER,
  };
}

function choicesOf(graph: Graph, property: Term, term: ContextTerm | undefined, vocabulary: Vocabulary): string[] {
  const head = graph.one(property, `${SH}in`);
  if (head === undefined) return [];
  return graph
    .list(head)
    .map((item) => term?.scoped.get(item.value) ?? compact(item.value, vocabulary.prefixes));
}

function pickKey(shape: Term, path: string, vocabulary: Vocabulary, keys: Record<string, string>): ContextTerm | string | undefined {
  const named = keys[`${localName(shape.value)}.${path}`];
  if (named !== undefined) return named;
  const matches = vocabulary.terms.filter((term) => term.iri === path);
  if (matches.length > 1) {
    const names = matches.map((term) => term.key).join(", ");
    throw new ShapeError(`${shape.value}: ${path} is the IRI of terms ${names}; name the key in keys`);
  }
  return matches[0];
}

function readField(
  graph: Graph,
  shape: Term,
  property: Term,
  vocabulary: Vocabulary,
  keys: Record<string, string>,
  classNames: Map<string, string>,
): Field | undefined {
  const pathNode = graph.one(property, `${SH}path`);
  if (pathNode === undefined || pathNode.termType !== "NamedNode") {
    throw new ShapeError(`${shape.value}: a property shape has no sh:path that is an IRI`);
  }
  const path = pathNode.value;
  const picked = pickKey(shape, path, vocabulary, keys);
  if (picked === undefined) {
    console.warn(`${shape.value}: no context term has the IRI ${path}; the property is skipped`);
    return undefined;
  }
  const term = typeof picked === "string" ? vocabulary.terms.find((t) => t.key === picked) : picked;
  const key = typeof picked === "string" ? picked : picked.key;

  const editorIri = graph.text(property, HINT_IRIS.editor);
  const viewerIri = graph.text(property, HINT_IRIS.viewer);
  const editor = editorIri === undefined ? undefined : hintName(editorIri);
  const viewer = viewerIri === undefined ? undefined : hintName(viewerIri);

  const datatype = graph.text(property, `${SH}datatype`);
  const reference = graph.text(property, HINT_IRIS.references);
  const field: Field = {
    key,
    path,
    title: graph.text(property, `${SH}name`) ?? key,
    order: graph.number(property, HINT_IRIS.order) ?? NO_ORDER,
    kind: "other",
    required: false,
    multiple: true,
    minCount: graph.number(property, `${SH}minCount`) ?? 0,
    readOnly: graph.text(property, HINT_IRIS.readOnly) === "true",
  };
  field.required = field.minCount >= 1;
  field.maxCount = graph.number(property, `${SH}maxCount`);
  field.multiple = field.maxCount === undefined || field.maxCount > 1;
  const help = graph.text(property, `${SH}description`);
  if (help !== undefined) field.help = help;
  field.group = groupOf(graph, property);
  field.minLength = graph.number(property, `${SH}minLength`);
  field.maxLength = graph.number(property, `${SH}maxLength`);
  field.pattern = graph.text(property, `${SH}pattern`);
  field.min = bound(graph, property, `${SH}minInclusive`);
  field.max = bound(graph, property, `${SH}maxInclusive`);
  if (editor !== undefined) field.editor = editor;
  if (viewer !== undefined) field.viewer = viewer;

  if (graph.one(property, `${SH}node`) !== undefined) {
    field.kind = "part";
  } else if (graph.one(property, `${SH}in`) !== undefined) {
    field.kind = "choice";
    field.choices = choicesOf(graph, property, term, vocabulary);
  } else if (graph.text(property, `${SH}nodeKind`) === `${SH}IRI`) {
    field.kind = "reference";
    if (reference !== undefined) field.target = classNames.get(reference) ?? reference;
  } else {
    field.kind = kindOfDatatype(datatype, editor);
  }
  return Object.fromEntries(Object.entries(field).filter(([, value]) => value !== undefined)) as unknown as Field;
}

const groupRank = (field: Field): number => (field.group === undefined ? -1 : field.group.order);

function byPlace(a: Field, b: Field): number {
  return (
    groupRank(a) - groupRank(b) ||
    (a.group?.iri ?? "").localeCompare(b.group?.iri ?? "") ||
    a.order - b.order ||
    a.key.localeCompare(b.key)
  );
}

/**
 * Read the served shapes and context into one form per class, by class name (the local name of its node shape).
 * `keys` names the key of a property whose IRI two terms share: `{ "<class>.<path IRI>": "<term>" }`.
 */
export function readShapes(
  turtle: string,
  context: Record<string, unknown>,
  keys: Record<string, string> = {},
): Map<string, ClassForm> {
  const graph = new Graph(new Store(new Parser().parse(turtle)));
  const vocabulary = readContext(context);
  const shapes = graph.nodeShapes();
  const classNames = new Map<string, string>();
  for (const shape of shapes) {
    const classIri = graph.text(shape, `${SH}targetClass`);
    if (classIri === undefined) throw new ShapeError(`${shape.value}: the node shape has no sh:targetClass`);
    classNames.set(classIri, localName(shape.value));
  }
  const forms = new Map<string, ClassForm>();
  for (const shape of shapes) {
    const name = localName(shape.value);
    const fields = graph
      .all(shape, `${SH}property`)
      .map((property) => readField(graph, shape, property, vocabulary, keys, classNames))
      .filter((field): field is Field => field !== undefined)
      .sort(byPlace);
    const form: ClassForm = {
      name,
      classIri: graph.text(shape, `${SH}targetClass`) as string,
      title: graph.text(shape, `${RDFS}label`) ?? name,
      fields,
    };
    const help = graph.text(shape, `${RDFS}comment`);
    if (help !== undefined) form.help = help;
    forms.set(name, form);
  }
  return forms;
}
