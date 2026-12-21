import { ApiError } from "../rp_client";
import type { Problem } from "../rp_service";
import { itemId } from "./routes";
import type { Field, FieldKind } from "./shapes";

// What the components share (react-layer DD-7 L3 W2, W3): the text of a value, the id a reference names, how a
// refused write reads, and the kind each editor and viewer name stands for. No component imports a helper from
// another component: it imports it from here.

export type Json = Record<string, unknown>;

export type Status = "loading" | "ready" | "error";

/** A query's status in the layer's words. */
export const toStatus = (status: "pending" | "success" | "error"): Status =>
  status === "pending" ? "loading" : status === "success" ? "ready" : "error";

/** What a refusal says when the service gave no problem to read. */
export const SILENT = "The service did not answer.";

export const asText = (value: unknown): string => {
  if (value === undefined || value === null) return "";
  if (Array.isArray(value)) return value.map(asText).join(", ");
  return typeof value === "object" ? JSON.stringify(value) : String(value);
};

/** The id a reference value names: the last segment of its IRI or address; none when it is empty. */
export function referenceId(value: unknown): string | undefined {
  const raw = typeof value === "object" && value !== null ? (value as { "@id"?: unknown })["@id"] : value;
  if (typeof raw !== "string" || raw === "") return undefined;
  const id = itemId({ id: raw });
  return id === "" ? undefined : id;
}

/** The name of a workflow state as served: an IRI, a fragment IRI or a CURIE (`review:draft`) all give `draft`. */
export const stateName = (served: unknown): string =>
  typeof served === "string" ? (served.split(/[/#:]/).filter((part) => part.length > 0).pop() ?? "") : "";

// ---- the editors and viewers

// The kind each editor name stands for, held equal to the generator's form terms by a test.
export const EDITOR_KINDS: Record<string, FieldKind> = {
  autoComplete: "reference",
  blankNode: "part",
  boolean: "boolean",
  datePicker: "date",
  dateTimePicker: "datetime",
  details: "part",
  enumSelect: "choice",
  instancesSelect: "reference",
  iri: "url",
  numberField: "decimal",
  richText: "multiline",
  subClass: "reference",
  textArea: "multiline",
  textAreaWithLang: "langText",
  textField: "text",
  textFieldWithLang: "langText",
};

// The kind each viewer name stands for, held equal to the generator's form terms by a test.
export const VIEWER_KINDS: Record<string, FieldKind> = {
  blankNode: "part",
  details: "part",
  html: "multiline",
  hyperlink: "url",
  image: "url",
  iri: "url",
  label: "text",
  langString: "langText",
  literal: "text",
  valueTable: "other",
};

export const knownEditor = (editor: string | undefined): editor is string => editor !== undefined && Object.hasOwn(EDITOR_KINDS, editor);

export const knownViewer = (viewer: string | undefined): viewer is string => viewer !== undefined && Object.hasOwn(VIEWER_KINDS, viewer);

/** The kind that decides the input: the editor's when it is known, and a plain URL for an unregistered target. */
export function kindFor(field: Field, registered: boolean): FieldKind {
  const kind = knownEditor(field.editor) ? (EDITOR_KINDS[field.editor] as FieldKind) : field.kind;
  return kind === "reference" && !registered ? "url" : kind;
}

/** A field with no input in a form: a part or another shape the layer does not edit. */
export const noForm = (field: Field): boolean => {
  const kind = kindFor(field, true);
  return kind === "part" || kind === "other";
};

// ---- the service's refusals

const CHANGED = "This was changed since you opened it. Reloading discards your edits.";

interface RefusalRow {
  applies: (status: number, type: string) => boolean;
  text: (problem: Problem | undefined) => string;
  conflict?: true;
}

/** How a refusal reads, the first row that applies; the last row applies to every other. */
const REFUSALS: RefusalRow[] = [
  { applies: (status, type) => status === 412 || (status === 409 && /\/problems\/conflict$/.test(type)), text: () => CHANGED, conflict: true },
  { applies: (status) => status === 422 || status === 400, text: (problem) => problem?.detail ?? problem?.title ?? SILENT },
  { applies: (status) => status === 409, text: (problem) => problem?.title ?? SILENT },
  { applies: (status) => status === 403, text: () => "You may not change this." },
  { applies: () => true, text: (problem) => problem?.title ?? SILENT },
];

export interface Refused {
  text: string;
  conflict: boolean;
}

/** How a failed write reads to the user. */
export function refusalOf(error: unknown): Refused {
  const status = error instanceof ApiError ? error.status : 0;
  const problem = error instanceof ApiError ? error.problem : undefined;
  const row = REFUSALS.find((candidate) => candidate.applies(status, problem?.type ?? "")) as RefusalRow;
  return { text: row.text(problem), conflict: row.conflict === true };
}
