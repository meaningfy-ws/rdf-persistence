"use client";
import { useQueryClient } from "@tanstack/react-query";
import { useEffect, useMemo, useState } from "react";
import type { FormEvent } from "react";
import { useForm, useWatch } from "react-hook-form";
import type { Control, FieldErrors, FieldValues, Resolver, UseFormReturn } from "react-hook-form";

import { ApiError } from "../rp_client";
import type { Problem } from "../rp_service";
import { EDITOR_KINDS, FieldInput } from "./fields";
import { asText } from "./list";
import { useBehaviour, useCreate, useReplace, useResource } from "./resources";
import type { Status } from "./resources";
import type { Field } from "./shapes";

// The form (react-hook-form over the fields; react-layer D-6): the shape's constraints are checked before
// anything is sent; a create posts the keys with a value; an edit sends back the body it read, with only the
// edited keys replaced, against the version it read. No class name, key or role is written here.

type Json = Record<string, unknown>;

const CHANGED = "This was changed since you opened it. Reloading discards your edits.";
const SILENT = "The service did not answer.";

// ---- the shape's constraints

const present = (item: unknown): boolean => {
  if (item === undefined || item === null || item === "") return false;
  if (typeof item === "object" && "@value" in item) return present((item as { "@value": unknown })["@value"]);
  return true;
};

/** The values a field holds: a list without its empty entries, one value as a list of one, nothing as none. */
const itemsOf = (value: unknown): unknown[] => (Array.isArray(value) ? value : [value]).filter(present);

/** A value as it is sent: none when it is empty. */
const compact = (value: unknown): unknown => {
  const items = itemsOf(value);
  if (Array.isArray(value)) return items.length === 0 ? undefined : items;
  return items.length === 0 ? undefined : value;
};

interface Check {
  field: Field;
  items: unknown[];
  pattern?: RegExp;
}

const texts = (items: unknown[]): string[] => items.filter((item): item is string => typeof item === "string");
const numbers = (items: unknown[]): number[] => items.filter((item): item is number => typeof item === "number");

/** The constraint messages in the order they are tried; the first that applies is the field's. */
const RULES: ((check: Check) => string | undefined)[] = [
  ({ field, items }) => (field.required && items.length === 0 ? `${field.title} is required` : undefined),
  ({ field, items }) =>
    field.multiple && items.length > 0 && items.length < field.minCount ? `${field.title} needs at least ${field.minCount} values` : undefined,
  ({ field, items }) =>
    field.multiple && field.maxCount !== undefined && items.length > field.maxCount
      ? `${field.title} holds at most ${field.maxCount} values`
      : undefined,
  ({ field, items }) =>
    field.maxLength !== undefined && texts(items).some((text) => text.length > (field.maxLength as number))
      ? `${field.title} holds at most ${field.maxLength} characters`
      : undefined,
  ({ field, items }) =>
    field.minLength !== undefined && texts(items).some((text) => text.length < (field.minLength as number))
      ? `${field.title} needs at least ${field.minLength} characters`
      : undefined,
  ({ field, items, pattern }) =>
    pattern !== undefined && texts(items).some((text) => !pattern.test(text)) ? `${field.title} does not have the expected form` : undefined,
  ({ field, items }) =>
    typeof field.min === "number" && numbers(items).some((n) => n < (field.min as number))
      ? `${field.title} must be at least ${field.min}`
      : undefined,
  ({ field, items }) =>
    typeof field.max === "number" && numbers(items).some((n) => n > (field.max as number))
      ? `${field.title} must be at most ${field.max}`
      : undefined,
];

const check = (field: Field, value: unknown, pattern?: RegExp): string | undefined => {
  const subject: Check = { field, items: itemsOf(value), ...(pattern === undefined ? {} : { pattern }) };
  for (const rule of RULES) {
    const message = rule(subject);
    if (message !== undefined) return message;
  }
  return undefined;
};

/** A field's `sh:pattern` as an expression; one that does not compile is not checked, with one warning naming the field. */
function compilePattern(field: Field): RegExp | undefined {
  if (field.pattern === undefined) return undefined;
  try {
    return new RegExp(field.pattern);
  } catch {
    console.warn(`${field.key}: the pattern ${field.pattern} does not compile; it is not checked`);
    return undefined;
  }
}

function resolverFor(fields: Field[], patterns: Map<string, RegExp | undefined>): Resolver<FieldValues> {
  return (values) => {
    const errors: Record<string, { type: string; message: string }> = {};
    for (const field of fields) {
      const message = check(field, values[field.key], patterns.get(field.key));
      if (message !== undefined) errors[field.key] = { type: "validate", message };
    }
    return Object.keys(errors).length === 0 ? { values, errors: {} } : { values: {}, errors: errors as FieldErrors };
  };
}

// ---- what a field shows, and what is sent

const noForm = (field: Field): boolean => {
  const kind = field.editor !== undefined && Object.hasOwn(EDITOR_KINDS, field.editor) ? EDITOR_KINDS[field.editor] : field.kind;
  return kind === "part" || kind === "other";
};

/** A field the user may change: not read-only, or read-only with an editor the model names (DEC-7). */
const editable = (field: Field): boolean => !field.readOnly || field.editor !== undefined;

const same = (a: unknown, b: unknown): boolean => JSON.stringify(a) === JSON.stringify(b);

/** The form's values at the start: the body's value of each shown field. */
function baselineOf(fields: Field[], body: Json | undefined): Json {
  return Object.fromEntries(fields.flatMap((field) => (body !== undefined && field.key in body ? [[field.key, body[field.key]]] : [])));
}

/** A create's body: the keys with a value. */
function createdBody(fields: Field[], values: Json): Json {
  const body: Json = {};
  for (const field of fields.filter(editable)) {
    const value = compact(values[field.key]);
    if (value !== undefined) body[field.key] = value;
  }
  return body;
}

/**
 * An edit's body: the body read with the edited keys replaced, an emptied one removed; every other key as read,
 * but for the read-only ones. Read-only keys are left out: the service fills or keeps them (a replace keeps what a
 * body leaves out), and refuses a body that changes them.
 */
function editedBody(read: Json, fields: Field[], values: Json, baseline: Json): Json {
  const body: Json = { ...read };
  for (const field of fields.filter((f) => f.readOnly)) delete body[field.key];
  for (const field of fields.filter(editable)) {
    if (same(values[field.key], baseline[field.key])) continue;
    const value = compact(values[field.key]);
    if (value === undefined) delete body[field.key];
    else body[field.key] = value;
  }
  return body;
}

// ---- the service's refusals

interface Refusal {
  applies: (status: number, type: string) => boolean;
  text: (problem: Problem | undefined) => string;
  conflict?: true;
}

/** How a refusal reads, the first row that applies; the last row applies to every other. */
const REFUSALS: Refusal[] = [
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

/** How a failed write reads to the user (shared with the detail's delete). */
export function refusalOf(error: unknown): Refused {
  const status = error instanceof ApiError ? error.status : 0;
  const problem = error instanceof ApiError ? error.problem : undefined;
  const row = REFUSALS.find((candidate) => candidate.applies(status, problem?.type ?? "")) as Refusal;
  return { text: row.text(problem), conflict: row.conflict === true };
}

// ---- the hook

export type Saved = { created: string } | { saved: string };

export interface ResourceFormState {
  form: UseFormReturn<FieldValues>;
  /** The fields the form shows, those it cannot change among them. */
  fields: Field[];
  submit: (event?: FormEvent) => Promise<Saved | undefined>;
  /** The refusal to show above the form, or why the member could not be read. */
  problem?: string;
  conflict: boolean;
  /** Reads the member again and discards the edits. */
  reload: () => Promise<void>;
  status: Status | "saving";
  /** The values the form started with, by key. */
  baseline: Json;
}

/** The form of a class: to create a member, or, with an `id`, to edit it. */
export function useResourceForm(className: string, id?: string): ResourceFormState {
  const behaviour = useBehaviour();
  const resource = useResource(className, id);
  const create = useCreate(className);
  const replace = useReplace(className);
  const queries = useQueryClient();
  const [refused, setRefused] = useState<Refused | undefined>();
  const [epoch, setEpoch] = useState(0);
  const fields = useMemo(() => (behaviour.forms.get(className)?.fields ?? []).filter((field) => !noForm(field)), [behaviour.forms, className]);
  const inputs = useMemo(() => fields.filter(editable), [fields]);
  const patterns = useMemo(() => new Map(inputs.map((field) => [field.key, compilePattern(field)])), [inputs]);
  const resolver = useMemo(() => resolverFor(inputs, patterns), [inputs, patterns]);
  const baseline = useMemo(() => baselineOf(fields, resource.body), [fields, resource.body]);
  const form = useForm<FieldValues>({ resolver, defaultValues: baseline });
  const { reset } = form;
  useEffect(() => reset(baseline), [reset, baseline, epoch]);

  const send = async (values: Json): Promise<Saved> => {
    if (id === undefined) return { created: await create.mutateAsync(createdBody(fields, values)) };
    const body = editedBody(resource.body ?? {}, fields, values, baseline);
    return { saved: await replace.mutateAsync({ id, body, version: resource.version ?? "" }) };
  };
  const submit = async (event?: FormEvent): Promise<Saved | undefined> => {
    let saved: Saved | undefined;
    await form.handleSubmit(async (values) => {
      setRefused(undefined);
      try {
        saved = await send(values);
      } catch (error) {
        setRefused(refusalOf(error));
      }
    })(event);
    return saved;
  };
  const reload = async () => {
    setRefused(undefined);
    await queries.refetchQueries({ queryKey: ["rp", className, "member", id] });
    setEpoch((n) => n + 1);
  };

  const unread = resource.status === "error" ? (resource.problem?.title ?? SILENT) : undefined;
  const status: ResourceFormState["status"] =
    behaviour.status === "error" || resource.status === "error"
      ? "error"
      : form.formState.isSubmitting
        ? "saving"
        : behaviour.status === "loading" || (id !== undefined && resource.status === "loading")
          ? "loading"
          : "ready";
  const problem = refused?.text ?? unread;
  return { form, fields, submit, ...(problem === undefined ? {} : { problem }), conflict: refused?.conflict === true, reload, status, baseline };
}

// ---- the component

export interface ResourceFormProps {
  className: string;
  id?: string;
  onCreated?: (id: string) => void;
  onSaved?: (version: string) => void;
  onCancel?: () => void;
}

/** A field the user cannot change, as its title and its value. */
function ReadOnly({ field, control }: { field: Field; control: Control<FieldValues> }) {
  const value = useWatch({ control, name: field.key });
  return (
    <div data-testid={`rp-field-${field.key}`}>
      <span>{field.title}</span> <span>{asText(value)}</span>
    </div>
  );
}

/** The form of a class, to create a member or, with an `id`, to edit it. */
export function ResourceForm({ className, id, onCreated, onSaved, onCancel }: ResourceFormProps) {
  const { form, fields, submit, problem, conflict, reload, status } = useResourceForm(className, id);
  if (status === "error") return <p role="alert">{problem ?? SILENT}</p>;
  if (status === "loading") return <p aria-busy="true">Loading</p>;
  const notify = (saved: Saved | undefined) => {
    if (saved === undefined) return;
    if ("created" in saved) onCreated?.(saved.created);
    else onSaved?.(saved.saved);
  };
  return (
    <form noValidate onSubmit={(event) => void submit(event).then(notify)}>
      {problem !== undefined && <p role="alert">{problem}</p>}
      {conflict && (
        <button type="button" onClick={() => void reload()}>
          Reload
        </button>
      )}
      {fields.map((field) =>
        editable(field) ? (
          <FieldInput key={field.key} field={field} name={field.key} control={form.control} />
        ) : id === undefined ? null : (
          <ReadOnly key={field.key} field={field} control={form.control} />
        ),
      )}
      <button type="submit" disabled={status === "saving"}>
        Save
      </button>
      {onCancel && (
        <button type="button" onClick={onCancel}>
          Cancel
        </button>
      )}
    </form>
  );
}
