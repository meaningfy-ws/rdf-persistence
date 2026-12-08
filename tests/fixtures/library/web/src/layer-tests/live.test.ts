import { QueryClient, QueryClientProvider, QueryObserver } from "@tanstack/react-query";
import { act, cleanup, renderHook } from "@testing-library/react";
import { createElement } from "react";
import type { ReactNode } from "react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import type { paths } from "../api/paths";
import { createRpClient } from "../domain/generated/rp_client";
import { useLiveRefresh } from "../domain/generated/rp_react/live";
import { RpLayerProvider, defineResources } from "../domain/generated/rp_react/index";

const BASE = "http://svc.test";
const STREAM = `${BASE}/libraries/t1/rp-events`;
const RESOURCES = defineResources<paths>({
  Book: { collection: "/libraries/{t}/books", member: "/libraries/{t}/books/{aggregate_id}" },
});

const encoder = new TextEncoder();

/** An open event stream the test writes to; `end` closes it. */
function openStream() {
  let controller!: ReadableStreamDefaultController<Uint8Array>;
  const body = new ReadableStream<Uint8Array>({ start: (c) => (controller = c) });
  return {
    response: () => new Response(body, { headers: { "Content-Type": "text/event-stream" } }),
    send: (text: string) => controller.enqueue(encoder.encode(text)),
    end: () => controller.close(),
  };
}

type Answer = () => Response | Promise<Response>;

/** A fake `fetch` answering each call of the stream with the next answer; the calls are kept. */
function fakeFetch(answers: Answer[]) {
  const calls: { url: string; headers: Headers; signal: AbortSignal | null | undefined }[] = [];
  const fetchFn = vi.fn(async (input: RequestInfo | URL, init?: RequestInit) => {
    if (/\/(shapes\.ttl|context\.jsonld|workflows\.json)$/.test(String(input))) return new Response("", { status: 404 }); // the provider's model, not the stream
    calls.push({ url: String(input), headers: new Headers(init?.headers), signal: init?.signal });
    const answer = answers[calls.length - 1];
    if (answer === undefined) throw new Error("no more answers");
    return answer();
  });
  vi.stubGlobal("fetch", fetchFn);
  return calls;
}

function mount(events: string | null = "/libraries/{t}/rp-events") {
  const queries = new QueryClient({ defaultOptions: { queries: { retry: false } } });
  const invalidate = vi.spyOn(queries, "invalidateQueries");
  const client = createRpClient<paths>({ baseUrl: BASE, fetch: vi.fn() });
  const wrapper = ({ children }: { children: ReactNode }) =>
    createElement(
      QueryClientProvider,
      { client: queries },
      createElement(RpLayerProvider, { client, resources: RESOURCES, params: { t: "t1" }, baseUrl: BASE, token: () => "tok", ...(events === null ? {} : { events }) }, children),
    );
  return { ...renderHook(() => useLiveRefresh(), { wrapper }), invalidate, queries };
}

/** Moves the fake clock and lets React apply the state the stream set. */
const advance = (ms: number) =>
  act(async () => {
    await vi.advanceTimersByTimeAsync(ms);
  });
const settle = () => advance(0);

beforeEach(() => {
  vi.useFakeTimers();
});
afterEach(() => {
  cleanup();
  vi.useRealTimers();
  vi.unstubAllGlobals();
  vi.restoreAllMocks();
});

describe("the live refresh", () => {
  // TC-2.6-5
  it("reads the tenant's stream with the token and invalidates the layer's queries once for a burst of events", async () => {
    const stream = openStream();
    const calls = fakeFetch([stream.response]);
    const { result, invalidate } = mount();
    expect(result.current, "while it connects").toBe("connecting");
    await settle();
    expect(calls[0]?.url).toBe(STREAM);
    expect(calls[0]?.headers.get("Authorization")).toBe("Bearer tok");
    expect(calls[0]?.headers.get("Accept")).toBe("text/event-stream");
    expect(result.current).toBe("live");
    stream.send("id: 1\ndata: {}\n\nid: 2\ndata: {}\n\n");
    await settle();
    expect(invalidate, "debounced: nothing yet").not.toHaveBeenCalled();
    await advance(250);
    expect(invalidate).toHaveBeenCalledExactlyOnceWith(expect.objectContaining({ queryKey: ["rp"] }));
  });

  it("rereads the layer's data on an event but not the behaviour files", async () => {
    const stream = openStream();
    fakeFetch([stream.response]);
    const { queries } = mount();
    let lists = 0;
    const stop = new QueryObserver(queries, { queryKey: ["rp", "Book", "list", {}], queryFn: async () => ++lists }).subscribe(
      () => undefined,
    );
    const behaviourReads = () =>
      vi.mocked(fetch).mock.calls.filter(([input]) => /\/(shapes\.ttl|context\.jsonld|workflows\.json)$/.test(String(input))).length;
    await settle();
    const before = behaviourReads();
    expect(before, "the provider read the behaviour files on mount").toBeGreaterThan(0);
    stream.send("id: 1\ndata: {}\n\n");
    await settle();
    await advance(250);
    expect(lists, "the list is read again").toBe(2);
    expect(behaviourReads(), "the behaviour files are not").toBe(before);
    stop();
  });

  // TC-2.6-6
  it("retries once after 2 seconds with the last event id, then goes offline", async () => {
    const first = openStream();
    const calls = fakeFetch([first.response, () => Promise.reject(new TypeError("network down"))]);
    const { result } = mount();
    await settle();
    first.send("id: 9\ndata: {}\n\n");
    await settle();
    first.end();
    await settle();
    expect(calls, "no retry before 2 seconds").toHaveLength(1);
    expect(result.current).toBe("connecting");
    await advance(2000);
    expect(calls).toHaveLength(2);
    expect(calls[1]?.headers.get("Last-Event-ID")).toBe("9");
    expect(result.current).toBe("offline");
    await advance(10000);
    expect(calls, "one retry only").toHaveLength(2);
  });

  it("goes offline after a second failure of a stream that never opened, with no Last-Event-ID", async () => {
    const calls = fakeFetch([() => new Response("down", { status: 503 }), () => new Response("down", { status: 503 })]);
    const { result } = mount();
    await settle();
    await advance(2000);
    expect(calls).toHaveLength(2);
    expect(calls[1]?.headers.has("Last-Event-ID")).toBe(false);
    expect(result.current).toBe("offline");
  });

  // TC-2.6-7
  it("aborts the request when the component unmounts", async () => {
    const stream = openStream();
    const calls = fakeFetch([stream.response]);
    const { unmount } = mount();
    await settle();
    expect(calls[0]?.signal?.aborted).toBe(false);
    unmount();
    expect(calls[0]?.signal?.aborted).toBe(true);
  });

  // TC-2.6-8, the stream half
  it("goes offline at once on a 401, with no retry", async () => {
    const calls = fakeFetch([() => new Response("no", { status: 401 })]);
    const { result } = mount();
    await settle();
    expect(result.current).toBe("offline");
    await advance(10000);
    expect(calls).toHaveLength(1);
  });

  it("does nothing when the provider was given no events path", async () => {
    const calls = fakeFetch([]);
    const { result } = mount(null);
    await advance(5000);
    expect(result.current).toBe("offline");
    expect(calls).toHaveLength(0);
  });
});
