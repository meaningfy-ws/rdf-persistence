"use client";
import { useQueryClient } from "@tanstack/react-query";
import { createElement, useEffect, useState } from "react";
import type { ReactNode } from "react";

import { ApiError, orThrow } from "../rp_client";
import type { InUseProblem, Referrer } from "../rp_service";
import { useBehaviour } from "./behaviour";
import { SILENT, asText, knownViewer, referenceId, refusalOf, stateName } from "./common";
import type { Json, Refused } from "./common";
import { useReferrerLabels, useRemove, useResource } from "./hooks";
import { useLayer, useRegistered, useRenderers } from "./layer";
import { Refusal } from "./refusal";
import { fillPath, itemId } from "./routes";
import type { Field, Group } from "./shapes";

// The detail (react-layer D-8): a member's fields by group, viewers honoured, with Edit and Delete as the
// caller's `Allowed-Actions` allow. A delete refused as in use lists the referrers. No class name, key or role
// is written here, except the one toolkit key `workflow_status`, shown as its state's name.

export interface ResourceDetailProps {
  className: string;
  id: string;
  onOpen: (className: string, id: string) => void;
  onEdit: () => void;
  onDeleted: () => void;
}

const IN_USE = /\/problems\/in-use$/;

const items = (value: unknown): unknown[] => (Array.isArray(value) ? value : [value]).filter((v) => v !== undefined && v !== null && v !== "");

/** A part's label: its `label`, else the last segment of its `@id`. */
function partLabel(part: unknown): string {
  if (typeof part !== "object" || part === null) return asText(part);
  const { label, "@id": iri } = part as Json;
  if (typeof label === "string") return label;
  return typeof iri === "string" ? itemId({ id: iri }) : asText(part);
}

function langText(entry: unknown): string {
  if (typeof entry !== "object" || entry === null) return asText(entry);
  const { "@value": text, "@language": language } = entry as Json;
  return language === undefined ? asText(text) : `${asText(text)} (${asText(language)})`;
}

/** A reference's button: the target's label when its read gives one (the cache the target's detail shares), else the id. */
function ReferenceButton({ target, id, onOpen }: { target: string; id: string; onOpen: ResourceDetailProps["onOpen"] }) {
  const known = useBehaviour().forms.has(target);
  const { body } = useResource(target, known ? id : undefined);
  const label = body?.label;
  return (
    <button type="button" onClick={() => onOpen(target, id)}>
      {typeof label === "string" ? label : id}
    </button>
  );
}

/** One field's value: the application's viewer for it, else by its kind. */
function Value({ field, value, onOpen }: { field: Field; value: unknown; onOpen: ResourceDetailProps["onOpen"] }) {
  const renderers = useRenderers();
  const target = field.kind === "reference" ? field.target : undefined;
  const registered = useRegistered(target);
  const viewer = field.viewer === undefined ? undefined : renderers.byViewer?.[field.viewer];
  const unknown = field.viewer !== undefined && viewer === undefined && !knownViewer(field.viewer);
  useEffect(() => {
    if (unknown) console.warn(`${field.key}: the viewer ${field.viewer} is not one of the layer's; using the default`);
  }, [unknown, field.key, field.viewer]);
  if (viewer !== undefined) return createElement(viewer, { field, value });
  if (field.key === "workflow_status") return <>{stateName(value)}</>;
  const list = items(value);
  switch (field.kind) {
    case "langText":
      return <>{list.map(langText).join(", ")}</>;
    case "part":
      return <>{`${list.length}: ${list.map(partLabel).join(", ")}`}</>;
    case "other":
      return <>{JSON.stringify(value)}</>;
    case "reference":
      return (
        <>
          {list.map((entry, index) => {
            const id = registered ? referenceId(entry) : undefined;
            return (
              <span key={index}>
                {index > 0 && ", "}
                {target !== undefined && id !== undefined ? (
                  <ReferenceButton target={target} id={id} onOpen={onOpen} />
                ) : (
                  asText(typeof entry === "object" && entry !== null ? (entry as Json)["@id"] : entry)
                )}
              </span>
            );
          })}
        </>
      );
    default:
      return <>{asText(value)}</>;
  }
}

/** The fields in a `dl`; one with no value is left out. */
function Fields({ fields, body, onOpen }: { fields: Field[]; body: Json; onOpen: ResourceDetailProps["onOpen"] }) {
  return (
    <dl>
      {fields
        .filter((field) => items(body[field.key]).length > 0)
        .map((field) => (
          <div key={field.key} data-testid={`rp-field-${field.key}`}>
            <dt>{field.title}</dt>
            <dd>
              <Value field={field} value={body[field.key]} onOpen={onOpen} />
            </dd>
          </div>
        ))}
    </dl>
  );
}

/** The fields in the order they come, as runs of one group (the ungrouped run first). */
function runsOf(fields: Field[]): { group?: Group; fields: Field[] }[] {
  const runs: { group?: Group; fields: Field[] }[] = [];
  for (const field of fields) {
    const last = runs.at(-1);
    if (last !== undefined && last.group?.iri === field.group?.iri) last.fields.push(field);
    else runs.push({ ...(field.group === undefined ? {} : { group: field.group }), fields: [field] });
  }
  return runs;
}

// ---- the delete

function ReferrerRow({ referrer, label, onOpen }: { referrer: Referrer; label: string | undefined; onOpen: ResourceDetailProps["onOpen"] }) {
  const registered = useRegistered(referrer.referrer_class);
  const id = referrer.referrer_id;
  const text = label ?? referrer.referrer_label ?? (id === undefined ? referrer.referrer : `${referrer.referrer_class} ${id}`);
  if (id === undefined || !registered) return <li>{text}</li>;
  return (
    <li>
      <button type="button" onClick={() => onOpen(referrer.referrer_class, id)}>
        {text}
      </button>
    </li>
  );
}

function InUseList({ className, id, problem, onOpen }: { className: string; id: string; problem: InUseProblem; onOpen: ResourceDetailProps["onOpen"] }) {
  const referrers = problem.referrers ?? [];
  const labels = useReferrerLabels(className, id, referrers.length);
  return (
    <>
      <ul>
        {referrers.map((referrer) => (
          <ReferrerRow key={`${referrer.referrer}|${referrer.referrer_slot}`} referrer={referrer} label={labels.get(referrer.referrer)} onOpen={onOpen} />
        ))}
      </ul>
      {(problem.more_count ?? 0) > 0 && <p>{`and ${problem.more_count} more`}</p>}
      {(problem.hidden_count ?? 0) > 0 && <p>{`${problem.hidden_count} you cannot see`}</p>}
    </>
  );
}

type DeleteRefusal = { kind: "text"; text: string; conflict: boolean } | { kind: "in-use"; problem: InUseProblem };

function deleteRefusal(error: unknown): DeleteRefusal {
  if (error instanceof ApiError && error.status === 409 && IN_USE.test(error.problem?.type ?? "")) {
    return { kind: "in-use", problem: error.problem as InUseProblem };
  }
  if (error instanceof ApiError && error.status === 403) return { kind: "text", text: "You may not delete this.", conflict: false };
  return { kind: "text", ...refusalOf(error) };
}

interface DeleteProps extends Pick<ResourceDetailProps, "className" | "id" | "onOpen" | "onDeleted"> {
  name: string;
  version: string;
  onCancel: () => void;
}

/** The confirmation of a delete, and what the service said when it refused. */
function DeleteDialog({ className, id, name, version, onOpen, onDeleted, onCancel }: DeleteProps) {
  const remove = useRemove(className);
  const queries = useQueryClient();
  const [refused, setRefused] = useState<DeleteRefusal | undefined>();
  const confirm = async () => {
    setRefused(undefined);
    try {
      await remove.mutateAsync({ id, version });
      onDeleted();
    } catch (error) {
      setRefused(deleteRefusal(error));
    }
  };
  const reload = async () => {
    setRefused(undefined);
    await queries.refetchQueries({ queryKey: ["rp", className, "member", id] });
  };
  let refusal: ReactNode = null;
  if (refused?.kind === "in-use") refusal = <InUseList className={className} id={id} problem={refused.problem} onOpen={onOpen} />;
  else if (refused !== undefined) refusal = <Refusal refused={refused} onReload={() => void reload()} />;
  return (
    <div role="dialog" aria-label={`Delete ${name}?`}>
      <p>{`Delete ${name}?`}</p>
      {refusal}
      <button type="button" disabled={remove.isPending} onClick={() => void confirm()}>
        Confirm
      </button>
      <button type="button" onClick={onCancel}>
        Cancel
      </button>
    </div>
  );
}

// ---- the download

/** Reads the class's content and saves it under the aggregate's file name (else its id); the object URL is revoked either way. */
function DownloadButton({ className, id, fileName }: { className: string; id: string; fileName: string }) {
  const layer = useLayer();
  const content = layer.resources[className]?.content;
  const [pending, setPending] = useState(false);
  const [refused, setRefused] = useState<Refused | undefined>();
  if (content === undefined) return null;
  const download = async () => {
    setPending(true);
    setRefused(undefined);
    let url: string | undefined;
    try {
      const blob = orThrow(await layer.guard(() => layer.client.GET(fillPath(content, layer.params, id), { parseAs: "blob" }))) as Blob;
      url = URL.createObjectURL(blob);
      const link = document.createElement("a");
      link.href = url;
      link.download = fileName;
      link.click();
    } catch (error) {
      setRefused(refusalOf(error));
    } finally {
      if (url !== undefined) URL.revokeObjectURL(url);
      setPending(false);
    }
  };
  return (
    <>
      <button type="button" disabled={pending} onClick={() => void download()}>
        Download
      </button>
      {refused !== undefined && <Refusal refused={refused} />}
    </>
  );
}

// ---- the component

/** A member of a class: its fields by group, with Edit and Delete where the caller may. */
export function ResourceDetail({ className, id, onOpen, onEdit, onDeleted }: ResourceDetailProps) {
  const behaviour = useBehaviour();
  const resource = useResource(className, id);
  const [deleting, setDeleting] = useState(false);
  if (resource.status === "error") return <p role="alert">{resource.problem?.title ?? SILENT}</p>;
  if (resource.status === "loading" || behaviour.status === "loading" || resource.body === undefined) return <p aria-busy="true">Loading</p>;
  const { body, version, allowed } = resource;
  const fields = behaviour.forms.get(className)?.fields ?? [];
  const name = typeof body.label === "string" ? body.label : id;
  return (
    <div>
      {runsOf(fields).map((run) => (
        <section key={run.group?.iri ?? ""}>
          {run.group !== undefined && <h3>{run.group.label}</h3>}
          <Fields fields={run.fields} body={body} onOpen={onOpen} />
        </section>
      ))}
      {allowed.has("modify") && (
        <button type="button" onClick={onEdit}>
          Edit
        </button>
      )}
      {allowed.has("delete") && (
        <button type="button" onClick={() => setDeleting(true)}>
          Delete
        </button>
      )}
      <DownloadButton className={className} id={id} fileName={typeof body.file_name === "string" ? body.file_name : id} />
      {deleting && (
        <DeleteDialog
          className={className}
          id={id}
          name={name}
          version={version ?? ""}
          onOpen={onOpen}
          onDeleted={onDeleted}
          onCancel={() => setDeleting(false)}
        />
      )}
    </div>
  );
}
