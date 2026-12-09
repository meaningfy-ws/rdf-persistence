"use client";
import { useEffect, useMemo } from "react";
import type { KeyboardEvent } from "react";
import { useForm } from "react-hook-form";
import type { Control, FieldValues } from "react-hook-form";

import { useBehaviour } from "./behaviour";
import { asText, referenceId } from "./common";
import { FieldInput } from "./fields";
import { useResourceList } from "./hooks";
import type { Item } from "./hooks";
import { useRegistered } from "./layer";
import { itemId } from "./routes";
import type { Field, FieldKind } from "./shapes";

// The list (react-layer D-7): a class's items a page at a time, by cursor; filtered by the listing's own
// parameters; the state (filters and the cursors of the pages passed) lives where the application puts it.
// No class name, key or role is written here.

export interface ListState {
  filters: Record<string, string>;
  /** The cursors of the pages passed; the last is the cursor of the page shown, none for the first page. */
  cursors: string[];
}

export interface ResourceListProps {
  className: string;
  state: ListState;
  onState: (state: ListState) => void;
  onOpen: (className: string, id: string) => void;
  /** The filter names: a field's key, or a key ending `~` for "contains". */
  filters?: string[];
  /** The field keys shown as columns; by default the first four simple single-valued fields. */
  columns?: string[];
  limit?: number;
}

const DEFAULT_LIMIT = 20;
const DEFAULT_COLUMNS = 4;
const SIMPLE: FieldKind[] = ["text", "choice", "date", "datetime", "boolean", "integer", "decimal"];
/** The graph stamps a listing shows only when asked; these mirror the service's `STAMPS`. */
const STAMPS = ["created", "modified"];
const FILTER = "f.";
const CURSOR = "c";

/** A state as a query string (no leading `?`): `f.<name>` for each filter, `c` for each cursor, in order. */
export function listStateToSearch(state: ListState): string {
  const search = new URLSearchParams();
  for (const [name, value] of Object.entries(state.filters)) search.append(`${FILTER}${name}`, value);
  for (const cursor of state.cursors) search.append(CURSOR, cursor);
  return search.toString();
}

/** The state a query string stands for, with or without its leading `?`. */
export function listStateFromSearch(search: string): ListState {
  const state: ListState = { filters: {}, cursors: [] };
  for (const [name, value] of new URLSearchParams(search)) {
    if (name.startsWith(FILTER)) state.filters[name.slice(FILTER.length)] = value;
    else if (name === CURSOR) state.cursors.push(value);
  }
  return state;
}

function defaultColumns(fields: Field[]): Field[] {
  return fields.filter((field) => !field.multiple && !field.readOnly && SIMPLE.includes(field.kind)).slice(0, DEFAULT_COLUMNS);
}

function Cell({ field, item, onOpen }: { field: Field; item: Item; onOpen: ResourceListProps["onOpen"] }) {
  const value = item[field.key];
  const target = field.kind === "reference" ? field.target : undefined;
  const registered = useRegistered(target);
  const id = registered ? referenceId(value) : undefined;
  if (target === undefined || id === undefined) return <td>{asText(value)}</td>;
  return (
    <td>
      <button
        type="button"
        onClick={(event) => {
          event.stopPropagation();
          onOpen(target, id);
        }}
      >
        {id}
      </button>
    </td>
  );
}

interface FiltersProps {
  names: string[];
  fields: Field[];
  state: ListState;
  onState: (state: ListState) => void;
}

/** The field a filter name stands for: its single-value input is the field's, never required. */
function filterField(name: string, fields: Field[]): Field {
  const known = fields.find((field) => field.key === name);
  if (known !== undefined) return { ...known, multiple: false, required: false, minCount: 0, readOnly: false };
  return { key: name, path: name, title: name, order: 0, kind: "text", required: false, multiple: false, minCount: 0, readOnly: false };
}

const sent = (value: unknown): string => (value === false || value === undefined || value === null ? "" : String(value));

function Filters({ names, fields, state, onState }: FiltersProps) {
  const form = useForm<FieldValues>({ defaultValues: state.filters });
  const { reset } = form;
  const applied = JSON.stringify(state.filters);
  useEffect(() => reset(JSON.parse(applied) as FieldValues), [reset, applied]);
  const apply = form.handleSubmit((values) => {
    const filters: Record<string, string> = {};
    for (const name of names) {
      const value = sent(values[name]);
      if (value !== "") filters[name] = value;
    }
    onState({ filters, cursors: [] });
  });
  return (
    <form
      noValidate
      onSubmit={(event) => {
        void apply(event);
      }}
    >
      {names.map((name) => {
        if (!name.endsWith("~")) {
          return <FieldInput key={name} field={filterField(name, fields)} name={name} control={form.control as Control<FieldValues>} />;
        }
        const title = filterField(name.slice(0, -1), fields).title;
        return (
          <label key={name}>
            {`${title} contains`}
            <input type="text" data-testid={`rp-filter-${name}`} {...form.register(name)} />
          </label>
        );
      })}
      <button type="submit">Apply</button>
    </form>
  );
}

const NO_FILTERS: string[] = [];

/** A class's items, a page at a time, with the filters the application names. */
export function ResourceList({ className, state, onState, onOpen, filters = NO_FILTERS, columns, limit = DEFAULT_LIMIT }: ResourceListProps) {
  const behaviour = useBehaviour();
  const fields = useMemo(() => behaviour.forms.get(className)?.fields ?? [], [behaviour.forms, className]);
  const cursor = state.cursors.at(-1);
  const shown = useMemo(
    () => (columns === undefined ? defaultColumns(fields) : columns.flatMap((key) => fields.filter((field) => field.key === key))),
    [columns, fields],
  );
  // A plain listing leaves the graph stamps out; they come back only when `fields` names them. `fields` also
  // narrows what the service accepts, so it is sent only for a stamp column, with the keys of the shown columns
  // it takes: the service refuses a bookkeeping or internal slot, read-only in the shapes. The cost: a derived
  // (read-only) column is left out too, so it shows empty in this mode.
  const keys = useMemo(() => {
    if (!shown.some((field) => STAMPS.includes(field.key))) return undefined;
    return shown.filter((field) => !field.readOnly || STAMPS.includes(field.key)).map((field) => field.key);
  }, [shown]);
  const page = useResourceList(className, {
    filters: state.filters,
    ...(cursor === undefined ? {} : { cursor }),
    limit,
    ...(keys === undefined ? {} : { fields: keys }),
  });
  const open = (event: KeyboardEvent, id: string) => {
    if (event.key === "Enter" && event.target === event.currentTarget) onOpen(className, id);
  };
  const busy = page.status === "loading" || behaviour.status === "loading";
  return (
    <div>
      {filters.length > 0 && <Filters names={filters} fields={fields} state={state} onState={onState} />}
      {page.problem !== undefined && <p role="alert">{page.problem.title}</p>}
      <table aria-busy={busy}>
        <thead>
          <tr>
            {shown.map((field) => (
              <th key={field.key}>{field.title}</th>
            ))}
          </tr>
        </thead>
        <tbody>
          {page.items.map((item) => {
            const id = itemId(item);
            return (
              <tr key={item.id} data-testid={`rp-row-${id}`} tabIndex={0} onClick={() => onOpen(className, id)} onKeyDown={(event) => open(event, id)}>
                {shown.map((field) => (
                  <Cell key={field.key} field={field} item={item} onOpen={onOpen} />
                ))}
              </tr>
            );
          })}
        </tbody>
      </table>
      {page.status === "ready" && page.items.length === 0 && <p>Nothing here yet.</p>}
      {state.cursors.length > 0 && (
        <button type="button" onClick={() => onState({ ...state, cursors: state.cursors.slice(0, -1) })}>
          Previous
        </button>
      )}
      {page.nextCursor !== undefined && (
        <button type="button" onClick={() => onState({ ...state, cursors: [...state.cursors, page.nextCursor as string] })}>
          Next
        </button>
      )}
    </div>
  );
}
