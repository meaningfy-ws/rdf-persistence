"use client";
import { useQueryClient } from "@tanstack/react-query";
import { useMemo, useState } from "react";

import { ApiError } from "../rp_client";
import type { ServedWorkflows, ThreadPage, TransitionPage } from "../rp_service";
import { useBehaviour } from "./behaviour";
import { SILENT, referenceId, refusalOf, stateName } from "./common";
import type { Refused } from "./common";
import { useComment, useHasRoute, useMove, useResource, useSubList } from "./hooks";
import { Refusal } from "./refusal";

// The panels (react-layer D-9): the moves a caller may make on a member and their history, and the discussion
// on it. No class name, state or role is written here: the workflow comes from the service's `workflows.json`.

const HISTORY_LIMIT = 20;
const THREAD_LIMIT = 50;

/** The last segment of an IRI, after `/` or `#`: the name of a workflow state. */
const lastSegment = (iri: unknown): string =>
  typeof iri === "string" ? (iri.split(/[/#]/).filter((part) => part.length > 0).pop() ?? "") : "";

type Edge = NonNullable<NonNullable<ServedWorkflows["workflows"]>[number]["workflow_transitions"]>[number];

interface Followed {
  edges: Edge[];
  movesServed: boolean;
}

/** The workflow the class follows, as the service published it; none when the class follows none. */
function followedOf(workflows: ServedWorkflows, className: string): Followed | undefined {
  const entry = workflows.followed_by?.find((candidate) => candidate.class_name === className);
  if (entry === undefined) return undefined;
  const definition = workflows.workflows?.find((candidate) => candidate.workflow_name === entry.workflow_name);
  return { edges: definition?.workflow_transitions ?? [], movesServed: entry.moves_served !== false };
}

interface PanelProps {
  className: string;
  id: string;
}

// ---- the moves

const whenOf = (time: string | undefined): string => {
  if (time === undefined) return "";
  const date = new Date(time);
  return Number.isNaN(date.getTime()) ? time : date.toLocaleString();
};

/** The moves so far; `texts` holds the comments of the thread by IRI (a stored move names its comment, it has no text). */
function HistoryList({ className, id, texts }: PanelProps & { texts: Map<string, string> }) {
  const history = useSubList(className, "transitions", id, HISTORY_LIMIT);
  if (history.status === "error") return <p role="alert">{history.problem?.title ?? SILENT}</p>;
  return (
    <ol aria-label="History">
      {history.items.map((move, index) => {
        const text = move.transition_comment === undefined ? undefined : texts.get(move.transition_comment);
        return (
          <li key={index}>
            <span>{`${lastSegment(move.from_state_iri)} → ${move.to_state ?? lastSegment(move.to_state_iri)}, ${whenOf(move.ended_at_time)}`}</span>
            {text !== undefined && text !== "" && <p>{text}</p>}
          </li>
        );
      })}
    </ol>
  );
}

const NO_TEXTS = new Map<string, string>();

/** The history, with each move's comment read from the aggregate's thread, as that read shares the Discussion's. */
function HistoryWithThread({ className, id }: PanelProps) {
  const thread = useSubList(className, "comments", id, THREAD_LIMIT);
  const texts = useMemo(() => new Map(thread.items.map((comment) => [comment.id, comment.body_value])), [thread.items]);
  return <HistoryList className={className} id={id} texts={texts} />;
}

function History({ className, id }: PanelProps) {
  return useHasRoute(className, "comments") ? (
    <HistoryWithThread className={className} id={id} />
  ) : (
    <HistoryList className={className} id={id} texts={NO_TEXTS} />
  );
}

function Moves({ className, id, followed }: PanelProps & { followed: Followed }) {
  const resource = useResource(className, id);
  const move = useMove(className);
  const queries = useQueryClient();
  const [comments, setComments] = useState<Record<string, string>>({});
  const [refused, setRefused] = useState<Refused | undefined>();
  const state = stateName(resource.body?.workflow_status);
  const open = followed.movesServed
    ? followed.edges.filter(
        (edge) => edge.from_state === state && edge.transition_roles.some((role) => resource.heldRoles.includes(role)),
      )
    : [];

  const send = async (edge: Edge) => {
    if (resource.version === undefined) return;
    const comment = (comments[edge.to_state] ?? "").trim();
    setRefused(undefined);
    try {
      await move.mutateAsync({
        id,
        version: resource.version,
        target_state: edge.to_state,
        ...(edge.comment_required === true || comment !== "" ? { comment } : {}),
      });
      setComments({});
    } catch (error) {
      setRefused(refusalOf(error));
    }
  };
  const reload = async () => {
    setRefused(undefined);
    await queries.refetchQueries({ queryKey: ["rp", className, "member", id] });
  };

  if (resource.status === "loading") return null;
  return (
    <div>
      {followed.movesServed && open.length === 0 && <p>No move is open to you.</p>}
      {open.map((edge) => {
        const text = comments[edge.to_state] ?? "";
        const required = edge.comment_required === true;
        return (
          <div key={edge.to_state}>
            <textarea
              aria-label={`Comment for ${edge.to_state}`}
              required={required}
              value={text}
              onChange={(event) => setComments({ ...comments, [edge.to_state]: event.target.value })}
            />

            <button type="button" disabled={move.isPending || (required && text.trim() === "")} onClick={() => void send(edge)}>
              {`Move to ${edge.to_state}`}
            </button>
          </div>
        );
      })}
      {refused !== undefined && <Refusal refused={refused} onReload={() => void reload()} />}
    </div>
  );
}

/** The moves out of a member's workflow state that the caller may make, and the moves so far. */
export function Transitions({ className, id }: PanelProps) {
  const routed = useHasRoute(className, "transitions");
  const followed = followedOf(useBehaviour().workflows, className);
  if (!routed || followed === undefined) return null;
  return (
    <section aria-label="Workflow">
      <Moves className={className} id={id} followed={followed} />
      <History className={className} id={id} />
    </section>
  );
}

// ---- the discussion

type CommentItem = ThreadPage["comments"][number];

function Thread({ className, id }: PanelProps) {
  const [pages, setPages] = useState(1);
  const thread = useSubList(className, "comments", id, THREAD_LIMIT, pages);
  const post = useComment(className);
  const names = useMemo(
    () => new Map(thread.pages.flatMap((page) => ("authors" in page ? (page.authors ?? []) : [])).map((a) => [a.principal, a.display_name ?? a.principal])),
    [thread.pages],
  );
  const [text, setText] = useState("");
  const [roles, setRoles] = useState<string[]>([]);
  const [references, setReferences] = useState("");
  const firstPage = thread.pages[0];
  const callerRoles = firstPage !== undefined && "caller_roles" in firstPage ? (firstPage.caller_roles ?? []) : [];
  const audienceRoles = (firstPage !== undefined && "audience_roles" in firstPage ? (firstPage.audience_roles ?? []) : []).filter((r) => callerRoles.includes(r));
  const [replyTo, setReplyTo] = useState<CommentItem | undefined>();
  const [refused, setRefused] = useState<Refused | undefined>();

  const send = async () => {
    setRefused(undefined);
    try {
      await post.mutateAsync({
        id,
        body_value: text,
        ...(replyTo === undefined ? {} : { replies_to: replyTo.id }),
        comment_audience: roles,
        comment_references: references.split("\n").map((line) => line.trim()).filter((line) => line !== ""),
      });
      setText("");
      setRoles([]);
      setReferences("");
      setReplyTo(undefined);
    } catch (error) {
      setRefused(error instanceof ApiError && error.status === 403 ? { text: "You may not comment here.", conflict: false } : refusalOf(error));
    }
  };

  return (
    <section aria-label="Discussion">
      {thread.status === "error" && <p role="alert">{thread.problem?.title ?? SILENT}</p>}
      <ul>
        {thread.items.map((comment) => (
          <li key={comment.id}>
            {comment.creator !== undefined && <span>{names.get(comment.creator) ?? comment.creator}</span>}{" "}
            {comment.created !== undefined && <span>{whenOf(comment.created)}</span>}{" "}
            {comment.comment_audience !== undefined && comment.comment_audience.length > 0 && <span>{comment.comment_audience.join(", ")}</span>}{" "}
            {(comment.comment_references ?? []).map((ref) => (
              <span key={ref}>{referenceId(ref) ?? ref}</span>
            ))}{" "}
            <span>{comment.body_value}</span>{" "}
            <button type="button" onClick={() => setReplyTo(comment)}>
              Reply
            </button>
          </li>
        ))}
      </ul>
      {thread.more && thread.status === "ready" && (
        <button type="button" onClick={() => setPages(pages + 1)}>
          Show more
        </button>
      )}
      {replyTo !== undefined && (
        <p>
          {`Replying to: ${replyTo.body_value}`}{" "}
          <button type="button" onClick={() => setReplyTo(undefined)}>
            Cancel reply
          </button>
        </p>
      )}
      <textarea aria-label="Comment" value={text} onChange={(event) => setText(event.target.value)} />
      {audienceRoles.map((role) => (
        <label key={role}>
          <input
            type="checkbox"
            checked={roles.includes(role)}
            onChange={(event) => setRoles(event.target.checked ? [...roles, role] : roles.filter((r) => r !== role))}
          />
          {role}
        </label>
      ))}
      <textarea aria-label="References (one IRI per line)" value={references} onChange={(event) => setReferences(event.target.value)} />
      {refused !== undefined && <Refusal refused={refused} />}
      <button type="button" disabled={post.isPending || text.trim() === ""} onClick={() => void send()}>
        Post
      </button>
    </section>
  );
}

/** The comments on a member, with Reply and Post, when the class's routes name `comments`. */
export function Discussion({ className, id }: PanelProps) {
  if (!useHasRoute(className, "comments")) return null;
  return <Thread className={className} id={id} />;
}
