// @vitest-environment node
import { readFileSync } from "node:fs";
import { describe, expect, it, vi } from "vitest";

import { readShapes, ShapeError } from "../domain/generated/rp_react/shapes";
import type { ClassForm } from "../domain/generated/rp_react/shapes";

// The toy's shapes and context, the documents the service serves at /shapes.ttl and /context.jsonld.
const GENERATED = new URL("../../../domain/generated/", import.meta.url);
const TOY_SHAPES = readFileSync(new URL("shapes.ttl", GENERATED), "utf-8");
const TOY_CONTEXT = JSON.parse(readFileSync(new URL("context.jsonld", GENERATED), "utf-8"));

const NS = "https://example.org/f#";
const PREFIXES = `
@prefix sh: <http://www.w3.org/ns/shacl#> .
@prefix xsd: <http://www.w3.org/2001/XMLSchema#> .
@prefix rdf: <http://www.w3.org/1999/02/22-rdf-syntax-ns#> .
@prefix rdfs: <http://www.w3.org/2000/01/rdf-schema#> .
@prefix shui: <http://www.w3.org/ns/shacl-ui/> .
@prefix ex: <${NS}> .
`;
const CONTEXT = { ex: NS, "@vocab": NS, a: { "@id": "ex:a" }, b: { "@id": "ex:b" } };

/** A turtle document holding one node shape `ex:Note` (class `ex:Note`) with the given property shapes. */
function note(properties: string[], extra = "ex:Note a sh:NodeShape ; sh:targetClass ex:Note ;"): string {
  const refs = properties.map((_, i) => `_:p${i}`).join(" , ");
  const shape = properties.length ? `${extra} sh:property ${refs} .` : `${extra} .`;
  const bodies = properties.map((body, i) => `_:p${i} ${body} .`).join("\n");
  return `${PREFIXES}\n${shape}\n${bodies}`;
}

function form(turtle: string, context: Record<string, unknown> = CONTEXT, keys?: Record<string, string>): ClassForm {
  const found = readShapes(turtle, context, keys).get("Note");
  if (!found) throw new Error("no Note form");
  return found;
}

const keysOf = (f: ClassForm) => f.fields.map((field) => field.key);

describe("the toy's served shapes", () => {
  const book = readShapes(TOY_SHAPES, TOY_CONTEXT).get("Book");
  const fields = new Map((book?.fields ?? []).map((f) => [f.key, f]));

  // TC-1.4-1
  it("reads the book's fields, with their kinds, in the model's order", () => {
    expect(book?.classIri, "the class IRI").toBe("http://purl.org/ontology/bibo/Book");
    expect(book?.title, "the title").toBe("Book");
    expect(fields.get("label"), "label").toMatchObject({ kind: "text", required: true });
    expect(fields.get("titles"), "titles").toMatchObject({ kind: "langText", multiple: true });
    expect(fields.get("genre"), "genre").toMatchObject({
      kind: "choice",
      choices: ["fiction", "nonfiction", "poetry"],
    });
    expect(fields.get("published")?.kind, "published").toBe("date");
    expect(fields.get("sequel_of"), "sequel_of").toMatchObject({ kind: "reference", target: "Book" });
    expect(fields.get("chapters")?.kind, "chapters").toBe("part");
    expect(
      (book?.fields ?? []).map((f) => f.key),
      "the model's order",
    ).toEqual([
      "isbn",
      "titles",
      "authors",
      "published",
      "genre",
      "chapters",
      "shelf",
      "sequel_of",
      "written_by",
      "formats",
      "label",
      "description",
      "created",
      "modified",
      "creator",
      "contributor",
      "workflow_status",
      "assigned_to",
    ]);
  });

  // TC-1.4-10
  it("marks the workflow's state and assignee and the tracking fields read-only", () => {
    expect(fields.get("workflow_status")?.readOnly, "workflow_status").toBe(true);
    expect(fields.get("assigned_to")?.readOnly, "assigned_to").toBe(true);
    for (const key of ["created", "modified", "creator", "contributor"]) {
      expect(fields.get(key)?.readOnly, key).toBe(true);
    }
    expect(fields.get("label")?.readOnly, "label").toBe(false);
  });
});

describe("the hints", () => {
  // TC-1.4-2
  it("reads the read-only hint and the editor and viewer names", () => {
    const f = form(
      note([
        "sh:path ex:a ; sh:datatype xsd:string ; shui:readOnly true ; shui:editor shui:TextAreaEditor ; shui:viewer shui:HTMLViewer",
        "sh:path ex:b ; sh:datatype xsd:string",
      ]),
    );
    const [a, b] = f.fields;
    expect(a, "the hinted field").toMatchObject({
      readOnly: true,
      editor: "textArea",
      viewer: "html",
      kind: "multiline",
    });
    expect(b, "the plain field").toMatchObject({ readOnly: false, kind: "text" });
    expect(b.editor, "no editor").toBeUndefined();
  });

  // TC-1.4-3
  it("puts ungrouped fields first, then the groups by their order", () => {
    const groups = `
      ex:g1 a sh:PropertyGroup ; rdfs:label "First" ; sh:order 1 .
      ex:g2 a sh:PropertyGroup ; rdfs:label "Second" ; sh:order 2 .`;
    const f = form(
      note(
        [
          "sh:path ex:a ; sh:datatype xsd:string ; sh:group ex:g2 ; sh:order 1",
          "sh:path ex:b ; sh:datatype xsd:string ; sh:group ex:g1 ; sh:order 9",
          "sh:path ex:c ; sh:datatype xsd:string ; sh:order 5",
        ],
        `${groups}\nex:Note a sh:NodeShape ; sh:targetClass ex:Note ;`,
      ),
      { ...CONTEXT, c: { "@id": "ex:c" } },
    );
    expect(keysOf(f), "the order").toEqual(["c", "b", "a"]);
    expect(f.fields[1].group, "the group").toEqual({ iri: `${NS}g1`, label: "First", order: 1 });
  });
});

describe("the key of a field", () => {
  const SHARED = { ...CONTEXT, b: { "@id": "ex:a" } };
  const shared = note(["sh:path ex:a ; sh:datatype xsd:string"]);

  // TC-1.4-4
  it("refuses two terms for one path, naming both", () => {
    expect(() => form(shared, SHARED)).toThrow(ShapeError);
    expect(() => form(shared, SHARED)).toThrow(`${NS}a is the IRI of terms a, b`);
  });

  it("takes the key the application names", () => {
    expect(keysOf(form(shared, SHARED, { [`Note.${NS}a`]: "b" }))).toEqual(["b"]);
  });

  // TC-1.4-5
  it("skips a path no term names, with one warning naming it", () => {
    const warn = vi.spyOn(console, "warn").mockImplementation(() => undefined);
    const f = form(note(["sh:path ex:a ; sh:datatype xsd:string", "sh:path ex:unknown ; sh:datatype xsd:string"]));
    expect(keysOf(f), "the known field stays").toEqual(["a"]);
    expect(warn, "one warning").toHaveBeenCalledTimes(1);
    expect(String(warn.mock.calls[0][0]), "names the path").toContain(`${NS}unknown`);
    warn.mockRestore();
  });
});

describe("a shape that cannot be read", () => {
  // TC-1.4-6
  it.each([
    ["no target class", note(["sh:path ex:a ; sh:datatype xsd:string"], "ex:Note a sh:NodeShape ;"), `${NS}Note`],
    ["no path", note(["sh:datatype xsd:string"]), `${NS}Note`],
  ])("refuses a shape with %s, naming it", (_name, turtle, shape) => {
    expect(() => readShapes(turtle, CONTEXT)).toThrow(ShapeError);
    expect(() => readShapes(turtle, CONTEXT)).toThrow(shape);
  });

  it("refuses Turtle that does not parse, as a ShapeError", () => {
    expect(() => readShapes("ex:Note a sh:NodeShape", CONTEXT)).toThrow(ShapeError);
  });
});

describe("the target of a reference", () => {
  const REFERRING = (target: string) => `sh:path ex:a ; sh:nodeKind sh:IRI ; <https://meaningfy.ws/ns/rdf-persistence#references> ${target}`;

  it.each([
    ["a class with a shape", REFERRING("ex:Note"), "Note"],
    ["a class with no shape, kept as its IRI", REFERRING("ex:Other"), `${NS}Other`],
  ])("is %s", (_name, property, target) => {
    expect(form(note([property])).fields[0].target).toBe(target);
  });

  it("is absent when the shape names none", () => {
    expect(form(note(["sh:path ex:a ; sh:nodeKind sh:IRI"])).fields[0].target).toBeUndefined();
  });
});

describe("the kind of a field", () => {
  it.each([
    ["sh:datatype rdf:langString", "langText"],
    ["sh:datatype xsd:string", "text"],
    ["sh:datatype xsd:boolean", "boolean"],
    ["sh:datatype xsd:int", "integer"],
    ["sh:datatype xsd:double", "decimal"],
    ["sh:datatype xsd:date", "date"],
    ["sh:datatype xsd:dateTime", "datetime"],
    ["sh:datatype xsd:anyURI", "url"],
    ["sh:datatype xsd:hexBinary", "other"],
    ["sh:nodeKind sh:IRI", "reference"],
    ["sh:node ex:Note", "part"],
    ["sh:in ( ex:a )", "choice"],
  ])("%s is %s", (constraint, kind) => {
    expect(form(note([`sh:path ex:a ; ${constraint}`])).fields[0].kind).toBe(kind);
  });

  it("reads the cardinality and the value constraints", () => {
    const [a] = form(
      note([
        'sh:path ex:a ; sh:datatype xsd:string ; sh:minCount 1 ; sh:maxCount 1 ; sh:minLength 2 ; sh:maxLength 9 ; sh:pattern "^x"',
      ]),
    ).fields;
    expect(a).toMatchObject({
      required: true,
      multiple: false,
      minCount: 1,
      maxCount: 1,
      minLength: 2,
      maxLength: 9,
      pattern: "^x",
    });
  });
});
