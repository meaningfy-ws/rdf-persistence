import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import type { QueryClient } from "@tanstack/react-query";

import { ApiError, memberIdOf, orThrow, versionOf } from "../rp_client";
import type { Problem, ReferrerList, ThreadPage, TransitionPage } from "../rp_service";
import { useBehaviour } from "./behaviour";
import { toStatus } from "./common";
import type { Json, Status } from "./common";
import { useLayer } from "./layer";
import type { Layer, Outcome } from "./layer";
import { fillPath, subPath } from "./routes";
import type { ResourceRoutes } from "./routes";

// The hooks (react-layer D-4): they read and write a class's resources over the app's client.

const NO_ACTIONS = new Set<string>();
const NO_ROLES: string[] = [];

const problemOf = (error: unknown): Problem | undefined => (error instanceof ApiError ? error.problem : undefined);

/** The answer of a call, or its `ApiError`; the cast is the one place the service's body gets its type. */
const answer = <T,>(outcome: Outcome): T => orThrow(outcome) as T;

const listOf = (value: string | null): string[] =>
  (value ?? "")
    .split(",")
    .map((part) => part.trim())
    .filter((part) => part.length > 0);

/** The routes of a registered class; a class the app did not register, or the service gave no shape, is refused. */
function useRoutes(className: string): ResourceRoutes {
  const { resources } = useLayer();
  const { status, forms } = useBehaviour();
  const routes = resources[className];
  if (routes === undefined || (status === "ready" && !forms.has(className))) {
    throw new Error(`${className} is not a registered class with a shape`);
  }
  return routes;
}

// ---- reads

export type Item = { id: string } & Json;

export interface ListOptions {
  filters?: Record<string, string>;
  cursor?: string;
  limit?: number;
  /** The slot names each item shows (a summary listing); none sends no `fields`, and the items are plain documents. */
  fields?: string[];
}

interface Page {
  items?: Item[];
  next_cursor?: string;
}

export interface ListResult {
  items: Item[];
  nextCursor?: string;
  status: Status;
  problem?: Problem;
}

const NO_ITEMS: Item[] = [];

export function useResourceList(className: string, options: ListOptions = {}): ListResult {
  const layer = useLayer();
  const path = fillPath(useRoutes(className).collection, layer.params);
  const { filters = {}, cursor, limit, fields } = options;
  const asked = fields === undefined || fields.length === 0 ? undefined : fields.join(","); // the service takes `fields` once, comma-separated
  const query = useQuery({
    queryKey: ["rp", className, "list", filters, cursor, limit, asked, layer.params],
    queryFn: () =>
      layer.guard(async () =>
        answer<Page>(await layer.client.GET(path, { params: { query: { ...filters, cursor, limit, ...(asked === undefined ? {} : { fields: asked }) } } })),
      ),
  });
  const result: ListResult = { items: query.data?.items ?? NO_ITEMS, status: toStatus(query.status) };
  if (query.data?.next_cursor !== undefined) result.nextCursor = query.data.next_cursor;
  const problem = problemOf(query.error);
  if (problem !== undefined) result.problem = problem;
  return result;
}

interface Member {
  body: Json;
  version: string;
  allowed: Set<string>;
  heldRoles: string[];
}

export interface ResourceResult extends Partial<Member> {
  allowed: Set<string>;
  heldRoles: string[];
  status: Status;
  problem?: Problem;
}

/** One member, read with its version and the caller's allowed actions; without an `id` nothing is read. */
export function useResource(className: string, id: string | undefined): ResourceResult {
  const layer = useLayer();
  const member = useRoutes(className).member;
  const path = id === undefined ? "" : fillPath(member, layer.params, id);
  const query = useQuery({
    enabled: id !== undefined,
    queryKey: ["rp", className, "member", id, layer.params],
    queryFn: (): Promise<Member> =>
      layer.guard(async () => {
        const outcome = await layer.client.GET(path);
        const body = answer<Json>(outcome);
        const { headers } = outcome.response;
        return {
          body,
          version: versionOf(outcome.response),
          allowed: new Set(listOf(headers.get("Allowed-Actions"))),
          heldRoles: listOf(headers.get("Held-Roles")),
        };
      }),
  });
  const result: ResourceResult = {
    ...query.data,
    allowed: query.data?.allowed ?? NO_ACTIONS,
    heldRoles: query.data?.heldRoles ?? NO_ROLES,
    status: toStatus(query.status),
  };
  const problem = problemOf(query.error);
  if (problem !== undefined) result.problem = problem;
  return result;
}

// ---- the panels' reads and the event stream's address

/** Whether the registered class names a sub-resource route (`comments` or `transitions`). */
export function useHasRoute(className: string, name: "comments" | "transitions"): boolean {
  const { resources } = useLayer();
  return resources[className]?.[name] !== undefined;
}

/** The pages the service serves for each sub-resource; a page holds its items under the sub-resource's name. */
interface SubPages {
  transitions: TransitionPage;
  comments: ThreadPage;
}

export type SubItem<N extends keyof SubPages> = SubPages[N][N & keyof SubPages[N]] extends (infer T)[] ? T : never;

export interface SubList<T> {
  items: T[];
  /** The page bodies read, in order. */
  pages: SubPages[keyof SubPages][];
  /** Whether the last page asked for was full, so that another may exist. */
  more: boolean;
  status: Status;
  problem?: Problem;
}

/** The first `pages` pages of a member's sub-resource list, oldest first. */
export function useSubList<N extends keyof SubPages>(
  className: string,
  name: N,
  id: string,
  limit: number,
  pages = 1,
): SubList<SubItem<N>> {
  const layer = useLayer();
  const path = fillPath(subPath(useRoutes(className), name, className), layer.params, id);
  const query = useQuery({
    queryKey: ["rp", className, name, id, limit, pages, layer.params],
    queryFn: () =>
      layer.guard(async () => {
        const all: SubItem<N>[] = [];
        const bodies: SubPages[N][] = [];
        for (let page = 0; page < pages; page += 1) {
          const body = answer<SubPages[N]>(await layer.client.GET(path, { params: { query: { limit, offset: page * limit } } }));
          bodies.push(body);
          const got = ((body as unknown as Record<N, SubItem<N>[] | undefined>)[name] ?? []) as SubItem<N>[];
          all.push(...got);
          if (got.length < limit) break;
        }
        return { items: all, bodies };
      }),
  });
  const items = query.data?.items ?? ([] as SubItem<N>[]);
  const result: SubList<SubItem<N>> = { items, pages: query.data?.bodies ?? [], more: items.length === limit * pages, status: toStatus(query.status) };
  const problem = problemOf(query.error);
  if (problem !== undefined) result.problem = problem;
  return result;
}

const NO_LABELS = new Map<string, string>();

/** The labels of up to `n` referrers of a member, by their IRI; none when the class has no `referrers` route or the read is refused. */
export function useReferrerLabels(className: string, id: string, n: number): Map<string, string> {
  const layer = useLayer();
  const route = useRoutes(className).referrers;
  const query = useQuery({
    enabled: route !== undefined && n > 0,
    retry: false, // a refused read just leaves the referrers unlabelled
    queryKey: ["rp", className, "referrers", id, n, layer.params],
    queryFn: () =>
      layer.guard(async () => {
        const body = answer<ReferrerList>(await layer.client.GET(fillPath(route ?? "", layer.params, id), { params: { query: { with: "label", limit: n } } }));
        return new Map((body.referrers ?? []).flatMap((r) => (r.referrer_label === undefined ? [] : [[r.referrer, r.referrer_label] as const])));
      }),
  });
  return query.data ?? NO_LABELS;
}

/** The tenant's event stream:its URL and the token, or nothing when the app gave no `events` path. */
export function useEventsTarget(): { url: string; token: () => string | undefined } | undefined {
  const { events, params, baseUrl, token } = useLayer();
  if (events === undefined) return undefined;
  return { url: `${baseUrl.replace(/\/+$/, "")}${fillPath(events, params)}`, token };
}

// ---- refreshing

type ReadKind = "list" | "member" | "comments" | "transitions" | "referrers";
const ALL_KINDS: ReadKind[] = ["list", "member", "comments", "transitions", "referrers"];

/** Rereads the class's reads of these kinds; with an `id`, every kind but `list` only for that member. Never the behaviour files. */
function refreshReads(queries: QueryClient, className: string, kinds: ReadKind[], id?: string): Promise<void> {
  return queries.invalidateQueries({
    predicate: ({ queryKey: key }) =>
      key[0] === "rp" &&
      key[1] === className &&
      kinds.includes(key[2] as ReadKind) &&
      (id === undefined || key[2] === "list" || key[3] === id),
  });
}

/** Rereads every read of every class but the behaviour files: the same predicate as the live refresh. */
function refreshEverything(queries: QueryClient): Promise<void> {
  return queries.invalidateQueries({ predicate: ({ queryKey: key }) => key[0] === "rp" && key[1] !== "behaviour" });
}

const LISTS = { kinds: ["list" as ReadKind] };

/** `refresh(className)` rereads every read of the class; `refresh(className, id)` that member's reads, not the lists. */
export function useRefresh(): (className: string, id?: string) => Promise<void> {
  const queries = useQueryClient();
  return (className, id) => refreshReads(queries, className, id === undefined ? ALL_KINDS : ALL_KINDS.filter((kind) => kind !== "list"), id);
}

// ---- writes

/** A mutation that runs `send`, guarded, and on success rereads what `refreshes` names for it (awaited). */
function useWrite<V, R = unknown>(
  className: string,
  send: (layer: Layer, routes: ResourceRoutes, input: V) => Promise<R>,
  refreshes: (input: V, result: R) => { kinds: ReadKind[]; id?: string }[] | "everything",
) {
  const layer = useLayer();
  const routes = useRoutes(className);
  const queries = useQueryClient();
  return useMutation({
    mutationFn: (input: V) => layer.guard(() => send(layer, routes, input)),
    onSuccess: async (result, input) => {
      const what = refreshes(input, result);
      if (what === "everything") await refreshEverything(queries);
      else await Promise.all(what.map(({ kinds, id }) => refreshReads(queries, className, kinds, id)));
    },
  });
}

const ifMatch = (version: string) => ({ "If-Match": version });

/** Creates a member from a body; gives the new member's id. */
export function useCreate(className: string) {
  return useWrite<Json, string>(className, async (layer, routes, body) => {
    const outcome = await layer.client.POST(fillPath(routes.collection, layer.params), { body });
    answer(outcome);
    return memberIdOf(outcome.response);
  }, () => [LISTS]); // no read of the new id exists yet
}

/** Replaces a member by a body, against the version read; gives the new version. */
export function useReplace(className: string) {
  return useWrite<{ id: string; body: Json; version: string }, string>(className, async (layer, routes, input) => {
    const outcome = await layer.client.PUT(fillPath(routes.member, layer.params, input.id), {
      body: input.body,
      headers: ifMatch(input.version),
    });
    answer(outcome);
    return versionOf(outcome.response);
  }, ({ id }) => [{ kinds: ["member"], id }, LISTS]);
}

export function useRemove(className: string) {
  return useWrite<{ id: string; version: string }>(
    className,
    async (layer, routes, input) =>
      answer(await layer.client.DELETE(fillPath(routes.member, layer.params, input.id), { headers: ifMatch(input.version) })),
    () => "everything", // a removed member may be referenced from any class's reads
  );
}

/** Moves a member to another workflow state. */
export function useMove(className: string) {
  return useWrite<{ id: string; version: string; target_state: string; comment?: string }>(
    className,
    async (layer, routes, { id, version, ...body }) =>
      answer(
        await layer.client.POST(fillPath(subPath(routes, "transitions", className), layer.params, id), {
          body,
          headers: ifMatch(version),
        }),
      ),
    ({ id, comment }) => [{ kinds: comment === undefined ? ["member", "transitions"] : ["member", "transitions", "comments"], id }, LISTS],
  );
}

export function useComment(className: string) {
  return useWrite<{ id: string; body_value: string; replies_to?: string; comment_audience?: string[]; comment_references?: string[] }>(
    className,
    async (layer, routes, { id, comment_audience, comment_references, ...rest }) => {
      const body = {
        ...rest,
        ...(comment_audience?.length ? { comment_audience } : {}),
        ...(comment_references?.length ? { comment_references } : {}),
      };
      return answer(await layer.client.POST(fillPath(subPath(routes, "comments", className), layer.params, id), { body }));
    },
    ({ id }) => [{ kinds: ["member", "comments"], id }],
  );
}
