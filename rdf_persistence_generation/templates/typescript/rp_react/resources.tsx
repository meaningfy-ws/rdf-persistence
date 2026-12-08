"use client";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import type { Client } from "openapi-fetch";
import { createContext, useCallback, useContext, useMemo, useRef } from "react";
import type { ReactNode } from "react";

import { ApiError, memberIdOf, orThrow, versionOf } from "../rp_client";
import type { JsonMedia } from "../rp_client";
import type { Problem } from "../rp_service";
import type { Renderers } from "./fields";
import { readShapes } from "./shapes";
import type { ClassForm } from "./shapes";

// Data and the provider (react-layer D-4): the three public files read once, the app's typed client, the
// registry of served classes, and the hooks that read and write a class's resources over them. The layer
// sets no `retry`: the app's QueryClient decides.

type Json = Record<string, unknown>;

/** The path templates of one served class: the collection, the member, and the two optional sub-resources. */
export interface ResourceRoutes<P extends string = string> {
  collection: P;
  member: P;
  comments?: P;
  transitions?: P;
}

export type Resources = Record<string, ResourceRoutes>;

/** The registry of served classes by name; each path must be a path of `P`, the app's generated `paths`. */
export function defineResources<P extends object>(routes: Record<string, ResourceRoutes<keyof P & string>>): Resources {
  return routes;
}

interface Outcome {
  data?: unknown;
  error?: unknown;
  response: Response;
}

interface Call {
  params?: { query?: Record<string, unknown> };
  body?: unknown;
  headers?: Record<string, string>;
}

/** What the layer needs of the app's client: the four verbs, by path template. */
interface RpClient {
  GET(path: string, init?: Call): Promise<Outcome>;
  POST(path: string, init?: Call): Promise<Outcome>;
  PUT(path: string, init?: Call): Promise<Outcome>;
  DELETE(path: string, init?: Call): Promise<Outcome>;
}

type Verb = keyof RpClient;

/**
 * The app's client (`createRpClient<paths>`) seen by path template. Its paths were checked where the
 * registry was defined (`defineResources<paths>`), so the layer calls it with plain strings.
 */
function byTemplate<P extends object>(client: Client<P, JsonMedia>): RpClient {
  const verb = (name: Verb) => (path: string, init?: Call) =>
    (client[name] as unknown as (path: string, init?: Call) => Promise<Outcome>)(path, init);
  return { GET: verb("GET"), POST: verb("POST"), PUT: verb("PUT"), DELETE: verb("DELETE") };
}

export type Status = "loading" | "ready" | "error";

export interface RpLayerProps<P extends object = object> {
  client: Client<P, JsonMedia>;
  resources: Resources;
  params: Record<string, string>;
  baseUrl: string;
  token: () => string | undefined;
  /** The path template of the tenant's event stream, such as `"/libraries/{t}/rp-events"`; none, no live refresh. */
  events?: string;
  /** The application's own renderers: by field key, by editor name, and by viewer name. */
  renderers?: Renderers;
  /** The key of a property whose IRI two context terms share: `{ "<class>.<path IRI>": "<term>" }`. */
  keys?: Record<string, string>;
  onUnauthorised?: () => void;
  children?: ReactNode;
}

interface Layer {
  client: RpClient;
  resources: Resources;
  params: Record<string, string>;
  baseUrl: string;
  token: () => string | undefined;
  events?: string;
  renderers?: Renderers;
  keys: Record<string, string>;
  /** Runs a call; a 401 from it calls `onUnauthorised`, once until a call succeeds. */
  guard: <T>(run: () => Promise<T>) => Promise<T>;
}

const NO_KEYS: Record<string, string> = {};
const NO_FORMS = new Map<string, ClassForm>();
const NO_WORKFLOWS: Json = {};
const NO_ACTIONS = new Set<string>();
const NO_ROLES: string[] = [];
const NO_ITEMS: Item[] = [];

const LayerContext = createContext<Layer | undefined>(undefined);

function useLayer(): Layer {
  const layer = useContext(LayerContext);
  if (layer === undefined) throw new Error("RpLayerProvider is missing above this hook");
  return layer;
}

const NO_RENDERERS: Renderers = {};

/** The application's own renderers, none when it gave none. */
export function useRenderers(): Renderers {
  return useLayer().renderers ?? NO_RENDERERS;
}

/** Whether the application registered the class, so that its items can be listed. */
export function useRegistered(className: string | undefined): boolean {
  const { resources } = useLayer();
  return className !== undefined && resources[className] !== undefined;
}

/** A path template with `{aggregate_id}` given the id and any other `{name}` its value in `params`. */
export function fillPath(template: string, params: Record<string, string>, id?: string): string {
  return template.replace(/\{([^}]+)\}/g, (_match, name: string) => {
    const value = name === "aggregate_id" && id !== undefined ? id : params[name];
    if (value === undefined) throw new Error(`no value for {${name}} in ${template}`);
    return encodeURIComponent(value);
  });
}

/** An item's id: the last segment of its `id`, URI-decoded. */
export function itemId(item: { id: string }): string {
  const path = item.id.split(/[?#]/, 1)[0] ?? "";
  return decodeURIComponent(path.split("/").filter((segment) => segment.length > 0).pop() ?? "");
}

const toStatus = (status: "pending" | "success" | "error"): Status =>
  status === "pending" ? "loading" : status === "success" ? "ready" : "error";

const problemOf = (error: unknown): Problem | undefined => (error instanceof ApiError ? error.problem : undefined);

/** The answer of a call, or its `ApiError`; the cast is the one place the service's body gets its type. */
const answer = <T,>(outcome: Outcome): T => orThrow(outcome) as T;

const listOf = (value: string | null): string[] =>
  (value ?? "")
    .split(",")
    .map((part) => part.trim())
    .filter((part) => part.length > 0);

// ---- the behaviour files

async function fetchText(url: string): Promise<string> {
  const response = await fetch(url);
  if (!response.ok) throw new Error(`${url} answered ${response.status}`);
  return response.text();
}

async function loadBehaviour(baseUrl: string, keys: Record<string, string>) {
  const root = baseUrl.replace(/\/+$/, "");
  const [turtle, context, workflows] = await Promise.all([
    fetchText(`${root}/shapes.ttl`),
    fetchText(`${root}/context.jsonld`),
    fetchText(`${root}/workflows.json`),
  ]);
  return { forms: readShapes(turtle, JSON.parse(context), keys), workflows: JSON.parse(workflows) as Json };
}

export interface Behaviour {
  status: Status;
  forms: Map<string, ClassForm>;
  workflows: Json;
  error?: Error;
}

/** The service's shapes and workflows, read once for the whole app. */
export function useBehaviour(): Behaviour {
  const { baseUrl, keys } = useLayer();
  const query = useQuery({
    queryKey: ["rp", "behaviour"],
    queryFn: () => loadBehaviour(baseUrl, keys),
    staleTime: Infinity,
  });
  const behaviour: Behaviour = {
    status: toStatus(query.status),
    forms: query.data?.forms ?? NO_FORMS,
    workflows: query.data?.workflows ?? NO_WORKFLOWS,
  };
  if (query.error) behaviour.error = query.error;
  return behaviour;
}

function ModelNotice() {
  return useBehaviour().status === "error" ? <p role="alert">The service&apos;s model could not be read.</p> : null;
}

// ---- the provider

export function RpLayerProvider<P extends object>(props: RpLayerProps<P>) {
  const { resources, params, baseUrl, token, events, renderers, onUnauthorised, children } = props;
  const keys = props.keys ?? NO_KEYS;
  const client = useMemo(() => byTemplate(props.client), [props.client]);
  const notified = useRef(false);
  const guard = useCallback(
    async <T,>(run: () => Promise<T>): Promise<T> => {
      try {
        const value = await run();
        notified.current = false;
        return value;
      } catch (error) {
        if (error instanceof ApiError && error.status === 401 && !notified.current) {
          notified.current = true;
          onUnauthorised?.();
        }
        throw error;
      }
    },
    [onUnauthorised],
  );
  const layer = useMemo<Layer>(
    () => ({ client, resources, params, baseUrl, token, events, renderers, keys, guard }),
    [client, resources, params, baseUrl, token, events, renderers, keys, guard],
  );
  return (
    <LayerContext.Provider value={layer}>
      <ModelNotice />
      {children}
    </LayerContext.Provider>
  );
}

// ---- reads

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

export type Item = { id: string } & Json;

export interface ListOptions {
  filters?: Record<string, string>;
  cursor?: string;
  limit?: number;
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

export function useResourceList(className: string, options: ListOptions = {}): ListResult {
  const layer = useLayer();
  const path = fillPath(useRoutes(className).collection, layer.params);
  const { filters = {}, cursor, limit } = options;
  const query = useQuery({
    queryKey: ["rp", className, "list", filters, cursor, limit],
    queryFn: () =>
      layer.guard(async () => answer<Page>(await layer.client.GET(path, { params: { query: { ...filters, cursor, limit } } }))),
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
    queryKey: ["rp", className, "member", id],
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

export interface SubList<T> {
  items: T[];
  /** Whether the last page asked for was full, so that another may exist. */
  more: boolean;
  status: Status;
  problem?: Problem;
}

/** The first `pages` pages of a member's sub-resource list (`field` holds the page's items), oldest first. */
export function useSubList<T>(
  className: string,
  name: "comments" | "transitions",
  field: string,
  id: string,
  limit: number,
  pages = 1,
): SubList<T> {
  const layer = useLayer();
  const path = fillPath(subPath(useRoutes(className), name, className), layer.params, id);
  const query = useQuery({
    queryKey: ["rp", className, name, id, limit, pages],
    queryFn: () =>
      layer.guard(async () => {
        const all: T[] = [];
        for (let page = 0; page < pages; page += 1) {
          const body = answer<Json>(await layer.client.GET(path, { params: { query: { limit, offset: page * limit } } }));
          const got = (body[field] as T[] | undefined) ?? [];
          all.push(...got);
          if (got.length < limit) break;
        }
        return all;
      }),
  });
  const items = query.data ?? ([] as T[]);
  const result: SubList<T> = { items, more: items.length === limit * pages, status: toStatus(query.status) };
  const problem = problemOf(query.error);
  if (problem !== undefined) result.problem = problem;
  return result;
}

/** The tenant's event stream: its URL and the token, or nothing when the app gave no `events` path. */
export function useEventsTarget(): { url: string; token: () => string | undefined } | undefined {
  const { events, params, baseUrl, token } = useLayer();
  if (events === undefined) return undefined;
  return { url: `${baseUrl.replace(/\/+$/, "")}${fillPath(events, params)}`, token };
}

// ---- writes

function subPath(routes: ResourceRoutes, name: "comments" | "transitions", className: string): string {
  const template = routes[name];
  if (template === undefined) throw new Error(`${className} has no ${name} route`);
  return template;
}

/** A mutation that runs `send`, guarded, and on success invalidates the class's queries. */
function useWrite<V, R = unknown>(className: string, send: (layer: Layer, routes: ResourceRoutes, input: V) => Promise<R>) {
  const layer = useLayer();
  const routes = useRoutes(className);
  const queries = useQueryClient();
  return useMutation({
    mutationFn: (input: V) => layer.guard(() => send(layer, routes, input)),
    onSuccess: () => queries.invalidateQueries({ queryKey: ["rp", className] }),
  });
}

const ifMatch = (version: string) => ({ "If-Match": version });

/** Creates a member from a body; gives the new member's id. */
export function useCreate(className: string) {
  return useWrite<Json, string>(className, async (layer, routes, body) => {
    const outcome = await layer.client.POST(fillPath(routes.collection, layer.params), { body });
    answer(outcome);
    return memberIdOf(outcome.response);
  });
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
  });
}

export function useRemove(className: string) {
  return useWrite<{ id: string; version: string }>(className, async (layer, routes, input) =>
    answer(await layer.client.DELETE(fillPath(routes.member, layer.params, input.id), { headers: ifMatch(input.version) })),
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
  );
}

export function useComment(className: string) {
  return useWrite<{ id: string; body_value: string; replies_to?: string }>(
    className,
    async (layer, routes, { id, ...body }) =>
      answer(await layer.client.POST(fillPath(subPath(routes, "comments", className), layer.params, id), { body })),
  );
}
