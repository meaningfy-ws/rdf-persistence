"use client";
import { createElement, useEffect, useId, useState } from "react";
import type { ReactNode } from "react";
import { Controller } from "react-hook-form";
import type { Control, FieldValues } from "react-hook-form";

import { useRegistered, useRenderers, useResourceList } from "./resources";
import type { Item } from "./resources";
import type { Field, FieldKind } from "./shapes";

// The fields (react-layer D-5): one input for each field, chosen by the application's renderer for its key,
// else its renderer for its editor name, else the plain labelled HTML input of its kind. No class name, key or
// role is written here: the application styles the elements by their tags and `data-testid`.

export interface FieldProps {
  field: Field;
  name: string;
  control: Control<FieldValues>;
  disabled: boolean;
}

export type FieldRenderer = (props: FieldProps) => ReactNode;
export type ViewRenderer = (props: { field: Field; value: unknown }) => ReactNode;

/** The application's own renderers; the provider's `renderers` prop. */
export interface Renderers {
  byKey?: Record<string, FieldRenderer>;
  byEditor?: Record<string, FieldRenderer>;
  byViewer?: Record<string, ViewRenderer>;
}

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

const LANGUAGE = "^[a-zA-Z]{2,3}(-[a-zA-Z0-9]+)*$";

interface Lang {
  "@value": string;
  "@language": string;
}

/** The attributes every element of a field may carry. */
interface Attrs {
  id?: string;
  "aria-describedby"?: string;
  "aria-invalid"?: boolean;
  "aria-label"?: string;
  "data-testid"?: string;
  disabled?: boolean;
}

const known = (editor: string | undefined): editor is string => editor !== undefined && Object.hasOwn(EDITOR_KINDS, editor);

/** The kind that decides the input: the editor's when it is known, and a plain URL for an unregistered target. */
function kindFor(field: Field, registered: boolean): FieldKind {
  const kind = known(field.editor) ? (EDITOR_KINDS[field.editor] as FieldKind) : field.kind;
  return kind === "reference" && !registered ? "url" : kind;
}

const toList = (value: unknown): unknown[] =>
  Array.isArray(value) ? value : value === undefined || value === null || value === "" ? [] : [value];

const emptyOf = (kind: FieldKind): unknown => (kind === "boolean" ? false : "");

const labelOf = (item: Item): string => (typeof item.label === "string" ? item.label : item.id);

const ZONED = /(Z|[+-]\d{2}:?\d{2})$/i;

/**
 * What a `datetime-local` input can show of a stored date and time: one with a `Z` or an offset is shown as
 * that instant in the browser's zone; the stored value is left as it is until the user edits it.
 */
function localInput(text: string): string {
  const instant = ZONED.test(text) ? new Date(text) : undefined;
  if (instant === undefined || Number.isNaN(instant.getTime())) return text;
  return new Date(instant.getTime() - instant.getTimezoneOffset() * 60000).toISOString().slice(0, 16);
}

interface InputProps {
  kind: FieldKind;
  field: Field;
  value: unknown;
  onChange: (value: unknown) => void;
  attrs: Attrs;
}

/** One value, in the plain input of its kind. */
function Input({ kind, field, value, onChange, attrs }: InputProps) {
  const text = value === undefined || value === null ? "" : String(value);
  const set = (event: { target: { value: string } }) => onChange(event.target.value);
  switch (kind) {
    case "multiline":
      return <textarea {...attrs} maxLength={field.maxLength} value={text} onChange={set} />;
    case "boolean":
      return <input {...attrs} type="checkbox" checked={value === true} onChange={(e) => onChange(e.target.checked)} />;
    case "integer":
    case "decimal":
      return (
        <input
          {...attrs}
          type="number"
          step={kind === "integer" ? 1 : "any"}
          min={field.min}
          max={field.max}
          value={text}
          onChange={(e) => onChange(e.target.value === "" ? undefined : Number(e.target.value))}
        />
      );
    case "date":
      return <input {...attrs} type="date" value={text} onChange={set} />;
    case "datetime":
      return <input {...attrs} type="datetime-local" value={localInput(text)} onChange={set} />;
    case "choice":
      return (
        <select {...attrs} value={text} onChange={set}>
          {!field.required && <option value="" />}
          {(field.choices ?? []).map((choice) => (
            <option key={choice} value={choice}>
              {choice}
            </option>
          ))}
        </select>
      );
    default:
      return (
        <input
          {...attrs}
          type={kind === "url" ? "url" : "text"}
          maxLength={field.maxLength}
          pattern={field.pattern}
          value={text}
          onChange={set}
        />
      );
  }
}

interface ListProps {
  kind: FieldKind;
  field: Field;
  items: unknown[];
  emit: (items: unknown[]) => void;
  item: Attrs;
}

const replaceAt = (items: unknown[], index: number, value: unknown) => items.map((old, i) => (i === index ? value : old));
const removeAt = (items: unknown[], index: number) => items.filter((_, i) => i !== index);

/** One input for each value, with Remove for each and one Add. */
function Rows({ kind, field, items, emit, item }: ListProps) {
  return (
    <>
      {items.map((value, i) => (
        <div key={i}>
          <Input
            kind={kind}
            field={field}
            value={value}
            onChange={(next) => emit(replaceAt(items, i, next))}
            attrs={{ ...item, "aria-label": `${field.title} ${i + 1}` }}
          />
          <button type="button" disabled={item.disabled} aria-label={`Remove ${field.title} ${i + 1}`} onClick={() => emit(removeAt(items, i))}>
            Remove
          </button>
        </div>
      ))}
      <button type="button" disabled={item.disabled} aria-label={`Add ${field.title}`} onClick={() => emit([...items, emptyOf(kind)])}>
        Add
      </button>
    </>
  );
}

/** Rows of a text and its language. */
function LangRows({ field, items, emit, item }: ListProps) {
  const rows = items as Partial<Lang>[];
  const patch = (index: number, part: Partial<Lang>) => emit(replaceAt(items, index, { ...rows[index], ...part }));
  return (
    <>
      {rows.map((row, i) => (
        <div key={i}>
          <input
            {...item}
            type="text"
            aria-label={`${field.title} text ${i + 1}`}
            value={row["@value"] ?? ""}
            onChange={(e) => patch(i, { "@value": e.target.value })}
          />
          <input
            {...item}
            type="text"
            aria-label={`${field.title} language ${i + 1}`}
            pattern={LANGUAGE}
            value={row["@language"] ?? ""}
            onChange={(e) => patch(i, { "@language": e.target.value })}
          />
          <button type="button" disabled={item.disabled} aria-label={`Remove ${field.title} ${i + 1}`} onClick={() => emit(removeAt(items, i))}>
            Remove
          </button>
        </div>
      ))}
      <button type="button" disabled={item.disabled} aria-label={`Add ${field.title}`} onClick={() => emit([...items, { "@value": "", "@language": "" }])}>
        Add
      </button>
    </>
  );
}

/** One checkbox for each choice. */
function Checkboxes({ field, items, emit, item }: ListProps) {
  const toggle = (choice: string) => emit(items.includes(choice) ? items.filter((x) => x !== choice) : [...items, choice]);
  return (
    <>
      {(field.choices ?? []).map((choice) => (
        <label key={choice}>
          <input type="checkbox" disabled={item.disabled} checked={items.includes(choice)} onChange={() => toggle(choice)} />
          {choice}
        </label>
      ))}
    </>
  );
}

/** The target's items whose label contains the text, the first ten. */
function Suggestions({ target, text, onPick }: { target: string; text: string; onPick: (item: Item) => void }) {
  const { items } = useResourceList(target, { filters: { "label~": text }, limit: 10 });
  return (
    <ul>
      {items.map((found) => (
        <li key={found.id}>
          <button type="button" onClick={() => onPick(found)}>
            {labelOf(found)}
          </button>
        </li>
      ))}
    </ul>
  );
}

/** A search box over the target's labels; the value is the id of the item picked, each pick shown by its label. */
function RefSearch({ field, items, emit, attrs }: { field: Field; items: unknown[]; emit: (items: unknown[]) => void; attrs: Attrs }) {
  const [text, setText] = useState("");
  const [labels, setLabels] = useState<Record<string, string>>({});
  const pick = (found: Item) => {
    setLabels((old) => ({ ...old, [found.id]: labelOf(found) }));
    emit(field.multiple ? [...items.filter((id) => id !== found.id), found.id] : [found.id]);
    setText("");
  };
  return (
    <>
      {items.length > 0 && (
        <ul>
          {items.map((id) => (
            <li key={String(id)}>
              {labels[String(id)] ?? String(id)}
              <button
                type="button"
                disabled={attrs.disabled}
                aria-label={`Remove ${labels[String(id)] ?? String(id)}`}
                onClick={() => emit(items.filter((x) => x !== id))}
              >
                Remove
              </button>
            </li>
          ))}
        </ul>
      )}
      <input {...attrs} type="text" value={text} onChange={(e) => setText(e.target.value)} />
      {text !== "" && <Suggestions target={field.target as string} text={text} onPick={pick} />}
    </>
  );
}

interface ShellProps {
  field: Field;
  kind: FieldKind;
  disabled: boolean;
  value: unknown;
  onChange: (value: unknown) => void;
  error?: string;
}

/** The label or legend, the input or inputs, the help and the error, wired by `aria-describedby`. */
function Shell({ field, kind, disabled, value, onChange, error }: ShellProps) {
  const id = useId();
  const helpId = `${id}-help`;
  const errorId = `${id}-error`;
  const described = [field.help ? helpId : "", error ? errorId : ""].filter((part) => part !== "").join(" ");
  const state: Attrs = { disabled, "aria-invalid": error ? true : undefined };
  const attrs: Attrs = { ...state, "aria-describedby": described || undefined, "data-testid": `rp-field-${field.key}` };
  const notes = (
    <>
      {field.help && <p id={helpId}>{field.help}</p>}
      {error && <p id={errorId}>{error}</p>}
    </>
  );
  const registered = kind === "reference";
  if (!field.multiple && kind !== "langText") {
    const single = { ...attrs, id };
    const items = toList(value);
    return (
      <div>
        <label htmlFor={id}>{field.title}</label>
        {registered ? (
          <RefSearch field={field} items={items} emit={(next) => onChange(next[0])} attrs={single} />
        ) : (
          <Input kind={kind} field={field} value={value} onChange={onChange} attrs={single} />
        )}
        {notes}
      </div>
    );
  }
  const items = toList(value);
  const emit = (next: unknown[]) => onChange(field.multiple ? next : next[0]);
  const list = { kind, field, items, emit, item: state };
  const body =
    kind === "choice" ? <Checkboxes {...list} /> : kind === "langText" ? <LangRows {...list} /> : registered ? null : <Rows {...list} />;
  return (
    <fieldset {...attrs}>
      <legend>{field.title}</legend>
      {registered ? <RefSearch field={field} items={items} emit={emit} attrs={{ ...state, "aria-label": `Search ${field.title}` }} /> : body}
      {notes}
    </fieldset>
  );
}

function DefaultField({ field, name, control, disabled }: FieldProps) {
  const kind = kindFor(field, useRegistered(field.target));
  if (kind === "part" || kind === "other") return null;
  return (
    <Controller
      name={name}
      control={control}
      render={({ field: bound, fieldState }) => (
        <Shell field={field} kind={kind} disabled={disabled} value={bound.value} onChange={bound.onChange} error={fieldState.error?.message} />
      )}
    />
  );
}

/**
 * The input of one field of a react-hook-form form. A read-only field is disabled unless the model names an
 * editor for it (DEC-7); an editor name the layer does not know falls back to the datatype's default, with one warning.
 */
export function FieldInput(props: Omit<FieldProps, "disabled"> & { disabled?: boolean }) {
  const { field, name, control } = props;
  const renderers = useRenderers();
  const unknown = field.editor !== undefined && !known(field.editor);
  useEffect(() => {
    if (unknown) console.warn(`${field.key}: the editor ${field.editor} is not one of the layer's; using the default`);
  }, [unknown, field.key, field.editor]);
  const disabled = (props.disabled ?? false) || (field.readOnly && field.editor === undefined);
  const own = renderers.byKey?.[field.key] ?? (field.editor === undefined ? undefined : renderers.byEditor?.[field.editor]);
  if (own !== undefined) return createElement(own, { field, name, control, disabled });
  return <DefaultField field={field} name={name} control={control} disabled={disabled} />;
}
