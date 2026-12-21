import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { act, cleanup, render, renderHook, screen, waitFor } from "@testing-library/react";
import { readFileSync } from "node:fs";
import { dirname, resolve } from "node:path";
import { fileURLToPath } from "node:url";
import type { ReactNode } from "react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import type { paths } from "../api/paths";
import { createRpClient } from "../domain/generated/rp_client";
import {
  RpLayerProvider,
  defineResources,
  useBehaviour,
  useComment,
  useCreate,
  useMove,
  useRefresh,
  useRemove,
  useReplace,
  useResource,
  useResourceList,
} from "../domain/generated/rp_react/index";
import { useSubList } from "../domain/generated/rp_react/hooks";
import type { Resources } from "../domain/generated/rp_react/index";
import { itemId } from "../domain/generated/rp_react/routes";

// The toy's served shapes and context, the documents the service serves at /shapes.ttl and /context.jsonld.
const GENERATED = resolve(dirname(fileURLToPath(import.meta.url)), "../../../domain/generated");
const SHAPES = readFileSync(resolve(GENERATED, "shapes.ttl"), "utf-8");
const CONTEXT = readFileSync(resolve(GENERATED, "context.jsonld"), "utf-8");

const BASE = "http://svc.test";
const BOOKS = "/libraries/{t}/books";
const BOOK = "/libraries/{t}/books/{aggregate_id}";
const RESOURCES: Resources = defineResources<paths>({
  Book: {
    collection: BOOKS,
    member: BOOK,
    comments: "/libraries/{t}/books/{aggregate_id}/comments",
    transitions: "/libraries/{t}/books/{aggregate_id}/transitions",
  },
});

type Handler = (request: Request) => Response;

/** A fake `fetch` of the service: the three public files, plus the handlers given, by pathname. */
function fakeService(handlers: Record<string, Handler> = {}) {
  const seen: Request[] = [];
  const routes: Record<string, Handler> = {
    "/shapes.ttl": () => new Response(SHAPES, { headers: { "Content-Type": "text/turtle" } }),
    "/context.jsonld": () => new Response(CONTEXT, { headers: { "Content-Type": "application/ld+json" } }),
    "/workflows.json": () => Response.json({ followed_by: [] }),
    ...handlers,
  };
  const fetchFn = vi.fn(async (input: RequestInfo | URL, init?: RequestInit) => {
    const request = new Request(input, init);
    seen.push(request);
    const handler = routes[new URL(request.url).pathname];
    return handler ? handler(request) : new Response("not found", { status: 404 });
  });
  const calls = (pathname: string) => seen.filter((r) => new URL(r.url).pathname === pathname);
  return { fetchFn, seen, calls };
}

function harness(fetchFn: typeof fetch, options: { resources?: Resources; onUnauthorised?: () => void } = {}) {
  const queries = new QueryClient({ defaultOptions: { queries: { retry: false }, mutations: { retry: false } } });
  const client = createRpClient<paths>({ baseUrl: BASE, token: () => "tok", fetch: fetchFn });
  const wrapper = ({ children }: { children: ReactNode }) => (
    <QueryClientProvider client={queries}>
      <RpLayerProvider
        client={client}
        resources={options.resources ?? RESOURCES}
        params={{ t: "t1" }}
        baseUrl={BASE}
        token={() => "tok"}
        onUnauthorised={options.onUnauthorised}
      >
        {children}
      </RpLayerProvider>
    </QueryClientProvider>
  );
  return { wrapper, queries };
}

const problem = (status: number, title: string) =>
  Response.json({ type: "about:blank", title, status }, { status, headers: { "Content-Type": "application/problem+json" } });

beforeEach(() => {
  vi.spyOn(console, "error").mockImplementation(() => undefined);
  vi.spyOn(console, "warn").mockImplementation(() => undefined); // the reader warns of the toy's unnamed properties
});
afterEach(() => {
  cleanup();
  vi.unstubAllGlobals();
  vi.restoreAllMocks();
});

describe("the behaviour files", () => {
  // TC-2.1-1
  it("loads the three files once for every consumer", async () => {
    const service = fakeService();
    vi.stubGlobal("fetch", service.fetchFn);
    const { wrapper } = harness(service.fetchFn);
    const { result } = renderHook(() => [useBehaviour(), useBehaviour()] as const, { wrapper });
    expect(result.current[0].status, "starts loading").toBe("loading");
    await waitFor(() => expect(result.current[0].status).toBe("ready"));
    expect(result.current[1].forms.get("Book"), "the Book form").toBeDefined();
    for (const file of ["/shapes.ttl", "/context.jsonld", "/workflows.json"]) {
      expect(service.calls(file), `${file} fetched once`).toHaveLength(1);
    }
  });

  // TC-2.1-6
  it("says so when the shapes cannot be read", async () => {
    const service = fakeService({ "/shapes.ttl": () => new Response("boom", { status: 500 }) });
    vi.stubGlobal("fetch", service.fetchFn);
    const { wrapper } = harness(service.fetchFn);
    const { result } = renderHook(() => useBehaviour(), { wrapper });
    await waitFor(() => expect(result.current.status, "the status").toBe("error"));
    expect((await screen.findByRole("alert")).textContent, "the message").toBe(
      "The service's model could not be read.",
    );
  });
});

describe("a resource", () => {
  // TC-2.1-2
  it("gives the body, the version, the allowed actions and the held roles", async () => {
    const service = fakeService({
      "/libraries/t1/books/b1": () =>
        Response.json(
          { label: "Dune" },
          { headers: { ETag: '"v3"', "Allowed-Actions": "read, modify", "Held-Roles": "" } },
        ),
    });
    vi.stubGlobal("fetch", service.fetchFn);
    const { wrapper } = harness(service.fetchFn);
    const { result } = renderHook(() => useResource("Book", "b1"), { wrapper });
    await waitFor(() => expect(result.current.status).toBe("ready"));
    expect(result.current.body, "body").toEqual({ label: "Dune" });
    expect(result.current.version, "version").toBe('"v3"');
    expect([...result.current.allowed].sort(), "allowed").toEqual(["modify", "read"]);
    expect(result.current.heldRoles, "held roles").toEqual([]);
  });

  // TC-2.1-8
  it("shows a 401's problem and calls onUnauthorised once", async () => {
    const service = fakeService({ "/libraries/t1/books/b1": () => problem(401, "Token expired") });
    vi.stubGlobal("fetch", service.fetchFn);
    const onUnauthorised = vi.fn();
    const { wrapper } = harness(service.fetchFn, { onUnauthorised });
    function Probe() {
      const { problem: found } = useResource("Book", "b1");
      return found ? <p role="alert">{found.title}</p> : null;
    }
    render(<Probe />, { wrapper });
    expect((await screen.findByRole("alert")).textContent, "the title").toBe("Token expired");
    expect(onUnauthorised, "called once").toHaveBeenCalledTimes(1);
  });

  it("calls onUnauthorised once for several 401s of one provider, reads and a write alike", async () => {
    const service = fakeService({
      "/libraries/t1/books/b1": () => problem(401, "Token expired"),
      "/libraries/t1/books/b2": () => problem(401, "Token expired"),
    });
    vi.stubGlobal("fetch", service.fetchFn);
    const onUnauthorised = vi.fn();
    const { wrapper } = harness(service.fetchFn, { onUnauthorised });
    const { result } = renderHook(() => [useResource("Book", "b1"), useResource("Book", "b2"), useReplace("Book")] as const, { wrapper });
    await waitFor(() => {
      expect(result.current[0].status).toBe("error");
      expect(result.current[1].status).toBe("error");
    });
    await act(async () => {
      await result.current[2].mutateAsync({ id: "b1", body: {}, version: '"v3"' }).catch(() => undefined);
    });
    expect(service.calls("/libraries/t1/books/b1").length + service.calls("/libraries/t1/books/b2").length, "three 401s answered").toBe(3);
    expect(onUnauthorised, "called once for all").toHaveBeenCalledTimes(1);
  });
});

describe("a listing", () => {
  // TC-2.1-3
  it("sends the filters and the limit, once each, with the bearer token", async () => {
    const service = fakeService({ "/libraries/t1/books": () => Response.json({ items: [], next_cursor: "c2" }) });
    vi.stubGlobal("fetch", service.fetchFn);
    const { wrapper } = harness(service.fetchFn);
    const { result } = renderHook(() => useResourceList("Book", { filters: { genre: "fiction" }, limit: 20 }), {
      wrapper,
    });
    await waitFor(() => expect(result.current.status).toBe("ready"));
    const [request] = service.calls("/libraries/t1/books");
    expect(request.url, "the request").toBe(`${BASE}/libraries/t1/books?genre=fiction&limit=20`);
    expect(request.headers.get("Authorization"), "the token").toBe("Bearer tok");
    expect(result.current.nextCursor, "the next cursor").toBe("c2");
  });

  // TC-2.1-4
  it("refuses a template that needs a parameter it was not given", () => {
    const service = fakeService();
    vi.stubGlobal("fetch", service.fetchFn);
    const resources: Resources = { Book: { collection: "/x/{shelf}/books", member: BOOK } };
    const { wrapper } = harness(service.fetchFn, { resources });
    expect(() => renderHook(() => useResourceList("Book", {}), { wrapper })).toThrow(
      "no value for {shelf} in /x/{shelf}/books",
    );
  });

  // TC-2.1-5
  it("refuses a class that is not registered", () => {
    const service = fakeService();
    vi.stubGlobal("fetch", service.fetchFn);
    const { wrapper } = harness(service.fetchFn);
    expect(() => renderHook(() => useResourceList("Nope", {}), { wrapper })).toThrow(
      "Nope is not a registered class with a shape",
    );
  });

  it("takes an item's id from the last segment of its id, decoded", () => {
    expect(itemId({ id: "https://example.org/books/b%201" })).toBe("b 1");
  });
});

describe("one query client across two tenants", () => {
  it("shows no row, member or comment of the first tenant under the second's address", async () => {
    let release: () => void = () => undefined;
    const held = new Promise<void>((done) => (release = done));
    const base = fakeService({
      "/libraries/a/books": () => Response.json({ items: [{ id: "a1" }] }),
      "/libraries/a/books/x": () => Response.json({ label: "from a" }, { headers: { ETag: '"va"' } }),
      "/libraries/a/books/x/comments": () => Response.json({ comments: [{ id: "ca" }] }),
      "/libraries/b/books": () => Response.json({ items: [{ id: "b1" }] }),
      "/libraries/b/books/x": () => Response.json({ label: "from b" }, { headers: { ETag: '"vb"' } }),
      "/libraries/b/books/x/comments": () => Response.json({ comments: [{ id: "cb" }] }),
    });
    const fetchFn = vi.fn(async (input: RequestInfo | URL, init?: RequestInit) => {
      if (/\/libraries\/b\//.test(String(input))) await held; // the second tenant answers late
      return base.fetchFn(input, init);
    });
    vi.stubGlobal("fetch", fetchFn);
    const queries = new QueryClient({ defaultOptions: { queries: { retry: false } } });
    const client = createRpClient<paths>({ baseUrl: BASE, token: () => "tok", fetch: fetchFn as typeof fetch });
    const resources: Resources = defineResources<paths>({
      Book: { collection: BOOKS, member: BOOK, comments: "/libraries/{t}/books/{aggregate_id}/comments" },
    });
    let tenant = "a";
    const wrapper = ({ children }: { children: ReactNode }) => (
      <QueryClientProvider client={queries}>
        <RpLayerProvider client={client} resources={resources} params={{ t: tenant }} baseUrl={BASE} token={() => "tok"}>
          {children}
        </RpLayerProvider>
      </QueryClientProvider>
    );
    const { result, rerender } = renderHook(
      () => [useResourceList("Book", {}), useResource("Book", "x"), useSubList("Book", "comments", "x", 10)] as const,
      { wrapper },
    );
    await waitFor(() => expect(result.current.every((r) => r.status === "ready")).toBe(true));
    expect(result.current[0].items, "tenant a's rows").toEqual([{ id: "a1" }]);
    tenant = "b";
    rerender();
    expect(result.current[0].items, "no row of a under b").toEqual([]);
    expect(result.current[1].body, "no member of a under b").toBeUndefined();
    expect(result.current[2].items, "no comment of a under b").toEqual([]);
    release();
    await waitFor(() => expect(result.current[0].items).toEqual([{ id: "b1" }]));
    expect(result.current[1].body, "b's member").toEqual({ label: "from b" });
  });
});

describe("the mutations", () => {
  const BODY = { label: "Dune" };

  it.each([
    ["create", () => useCreate("Book"), BODY, "POST", "/libraries/t1/books", null],
    ["replace", () => useReplace("Book"), { id: "b1", body: BODY, version: '"v3"' }, "PUT", "/libraries/t1/books/b1", '"v3"'],
    ["remove", () => useRemove("Book"), { id: "b1", version: '"v3"' }, "DELETE", "/libraries/t1/books/b1", '"v3"'],
    [
      "move",
      () => useMove("Book"),
      { id: "b1", version: '"v3"', target_state: "done" },
      "POST",
      "/libraries/t1/books/b1/transitions",
      '"v3"',
    ],
    [
      "comment",
      () => useComment("Book"),
      { id: "b1", body_value: "hi" },
      "POST",
      "/libraries/t1/books/b1/comments",
      null,
    ],
  ] as const)("%s sends its request", async (_name, hook, input, method, path, ifMatch) => {
    const answer = () => Response.json({}, { status: 200, headers: { Location: "/libraries/t1/books/b9", ETag: '"v4"' } });
    const service = fakeService({
      "/libraries/t1/books": answer,
      "/libraries/t1/books/b1": answer,
      "/libraries/t1/books/b1/transitions": answer,
      "/libraries/t1/books/b1/comments": answer,
    });
    vi.stubGlobal("fetch", service.fetchFn);
    const { wrapper } = harness(service.fetchFn);
    const { result } = renderHook(hook as () => { mutateAsync: (v: unknown) => Promise<unknown> }, { wrapper });
    await act(async () => {
      await result.current.mutateAsync(input);
    });
    const [request] = service.calls(path);
    expect(request.method, "the method").toBe(method);
    expect(request.headers.get("If-Match"), "the version").toBe(ifMatch);
  });

  it("invalidates the class's queries", async () => {
    const service = fakeService({
      "/libraries/t1/books": () => Response.json({ items: [] }),
      "/libraries/t1/books/b1": () => Response.json({}, { headers: { ETag: '"v4"' } }),
    });
    vi.stubGlobal("fetch", service.fetchFn);
    const { wrapper } = harness(service.fetchFn);
    const { result } = renderHook(() => [useResourceList("Book", {}), useReplace("Book")] as const, { wrapper });
    await waitFor(() => expect(result.current[0].status).toBe("ready"));
    await act(async () => {
      await result.current[1].mutateAsync({ id: "b1", body: BODY, version: '"v3"' });
    });
    await waitFor(() => expect(service.calls("/libraries/t1/books"), "the list is read again").toHaveLength(2));
  });
});

describe("what each write refreshes", () => {
  const LIST = "/libraries/t1/books";
  const MEMBER = "/libraries/t1/books/b1";
  const THREAD = "/libraries/t1/books/b1/comments";
  const HISTORY = "/libraries/t1/books/b1/transitions";
  const READS = { list: LIST, member: MEMBER, thread: THREAD, history: HISTORY };
  const VERSION = '"v3"';

  /** A list, a member, a thread and a history mounted, one write hook, and a count of the GETs each read has answered. */
  type Write = () => { mutateAsync: (v: unknown) => Promise<unknown> };
  async function mounted(hook: Write) {
    const body = (page: unknown) => () => Response.json(page, { headers: { ETag: '"v1"', Location: "/libraries/t1/books/b9" } });
    const service = fakeService({
      [LIST]: body({ items: [] }),
      [MEMBER]: body({}),
      [THREAD]: body({ comments: [] }),
      [HISTORY]: body({ transitions: [] }),
    });
    vi.stubGlobal("fetch", service.fetchFn);
    const { wrapper } = harness(service.fetchFn);
    const { result } = renderHook(
      () =>
        [
          useResourceList("Book", {}),
          useResource("Book", "b1"),
          useSubList("Book", "comments", "b1", 10),
          useSubList("Book", "transitions", "b1", 10),
          hook(),
          useRefresh(),
        ] as const,
      { wrapper },
    );
    await waitFor(() => expect(result.current.slice(0, 4).every((r) => (r as { status: string }).status === "ready")).toBe(true));
    const reads = (path: string) => service.calls(path).filter((r) => r.method === "GET").length;
    return { result, service, reads };
  }

  it.each([
    ["comment", () => useComment("Book"), { id: "b1", body_value: "hi" }, { member: 1, thread: 1 }],
    ["move", () => useMove("Book"), { id: "b1", version: VERSION, target_state: "done" }, { member: 1, history: 1, list: 1 }],
    [
      "move with a comment",
      () => useMove("Book"),
      { id: "b1", version: VERSION, target_state: "done", comment: "why" },
      { member: 1, history: 1, list: 1, thread: 1 },
    ],
    ["create", () => useCreate("Book"), { label: "Dune" }, { list: 1 }],
    ["replace", () => useReplace("Book"), { id: "b1", body: {}, version: VERSION }, { member: 1, list: 1 }],
    ["remove", () => useRemove("Book"), { id: "b1", version: VERSION }, { member: 1, history: 1, list: 1, thread: 1 }],
  ] as const)("%s rereads exactly the reads it can change", async (_name, hook, input, rereads: Partial<Record<keyof typeof READS, number>>) => {
    const { result, reads } = await mounted(hook as () => { mutateAsync: (v: unknown) => Promise<unknown> });
    await act(async () => {
      await result.current[4].mutateAsync(input);
    });
    for (const [kind, path] of Object.entries(READS)) {
      const expected = 1 + (rereads[kind as keyof typeof READS] ?? 0);
      await waitFor(() => expect(reads(path), `${kind} reads after ${_name}`).toBe(expected));
    }
  });

  it.each([
    ["create", () => useCreate("Book"), { label: "Dune" }],
    ["replace", () => useReplace("Book"), { id: "b1", body: {}, version: VERSION }],
    ["remove", () => useRemove("Book"), { id: "b1", version: VERSION }],
    ["move", () => useMove("Book"), { id: "b1", version: VERSION, target_state: "done" }],
    ["comment", () => useComment("Book"), { id: "b1", body_value: "hi" }],
  ] as const)("%s, then refresh(behaviour), does not read the behaviour files again", async (name, hook, input) => {
    const { result, service } = await mounted(hook as () => { mutateAsync: (v: unknown) => Promise<unknown> });
    await act(async () => {
      await result.current[4].mutateAsync(input);
      await result.current[5]("behaviour");
    });
    for (const file of ["/shapes.ttl", "/context.jsonld", "/workflows.json"]) {
      expect(service.calls(file), `${file} after ${name}`).toHaveLength(1);
    }
  });
});

describe("a remove refreshes the reads of every class", () => {
  it("rereads a Book member and the Authors list after an author is removed", async () => {
    const AUTHORS = "/libraries/t1/authors";
    const service = fakeService({
      [AUTHORS]: () => Response.json({ items: [] }),
      [`${AUTHORS}/a1`]: () => new Response(null, { status: 204 }),
      "/libraries/t1/books/b1": () => Response.json({}, { headers: { ETag: '"v1"' } }),
    });
    vi.stubGlobal("fetch", service.fetchFn);
    const resources = defineResources<paths>({
      ...RESOURCES,
      Author: { collection: "/libraries/{t}/authors", member: "/libraries/{t}/authors/{aggregate_id}" },
    });
    const { wrapper } = harness(service.fetchFn, { resources });
    const { result } = renderHook(
      () => [useResourceList("Author", {}), useResource("Book", "b1"), useRemove("Author")] as const,
      { wrapper },
    );
    await waitFor(() => expect(result.current[0].status === "ready" && result.current[1].status === "ready").toBe(true));
    await act(async () => {
      await result.current[2].mutateAsync({ id: "a1", version: '"v3"' });
    });
    const gets = (path: string) => service.calls(path).filter((r) => r.method === "GET").length;
    await waitFor(() => expect(gets("/libraries/t1/books/b1"), "the Book member is read again").toBe(2));
    await waitFor(() => expect(gets(AUTHORS), "the Authors list is read again").toBe(2));
  });
});

describe("useRefresh", () => {
  it.each([
    ["a member", "b1", 1, 2],
    ["a class", undefined, 2, 2],
  ] as const)("refreshing %s rereads the right reads", async (_name, id, lists, members) => {
    const service = fakeService({
      "/libraries/t1/books": () => Response.json({ items: [] }),
      "/libraries/t1/books/b1": () => Response.json({}, { headers: { ETag: '"v1"' } }),
    });
    vi.stubGlobal("fetch", service.fetchFn);
    const { wrapper } = harness(service.fetchFn);
    const { result } = renderHook(() => [useResourceList("Book", {}), useResource("Book", "b1"), useRefresh()] as const, { wrapper });
    await waitFor(() => expect(result.current[1].status).toBe("ready"));
    await waitFor(() => expect(result.current[0].status).toBe("ready"));
    await act(async () => {
      await result.current[2]("Book", id);
    });
    await waitFor(() => expect(service.calls("/libraries/t1/books/b1"), "the member is read again").toHaveLength(members));
    expect(service.calls("/libraries/t1/books"), "the list reads").toHaveLength(lists);
  });
});
