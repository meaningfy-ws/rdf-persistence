import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { cleanup, render, screen, waitFor } from "@testing-library/react";
import { readFileSync } from "node:fs";
import { dirname, resolve } from "node:path";
import { fileURLToPath } from "node:url";
import { MemoryRouter, Route, Routes } from "react-router";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import type { paths } from "../api/paths";
import { createRpClient } from "../domain/generated/rp_client";
import { RpLayerProvider } from "../domain/generated/rp_react/index";
import { ScanContent } from "../app/ScanUpload";
import { resources } from "../app/resources";

// ScanContent builds its client when its module loads, so fetch is stubbed before that, to a hand-over the tests set.
const service = vi.hoisted(() => {
  const handOver = { current: (async () => new Response("not found", { status: 404 })) as typeof fetch };
  globalThis.fetch = ((input, init) => handOver.current(input, init)) as typeof fetch;
  return handOver;
});

const GENERATED =resolve(dirname(fileURLToPath(import.meta.url)), "../../../domain/generated");
const SHAPES = readFileSync(resolve(GENERATED, "shapes.ttl"), "utf-8");
const CONTEXT = readFileSync(resolve(GENERATED, "context.jsonld"), "utf-8");

const BASE = location.origin;
const CONTENT_PATH = "/libraries/t1/scans/s1/content";
const MADE = "blob:scan-content-1";

/** The service: the model documents, the scan, and its content once `release` is called. */
function fakeService() {
  let release: () => void = () => undefined;
  const gate = new Promise<void>((resolveGate) => {
    release = resolveGate;
  });
  const contentAsked = vi.fn();
  const fetchFn = vi.fn(async (input: RequestInfo | URL, init?: RequestInit) => {
    const path = new URL(new Request(input, init).url).pathname;
    if (path === "/shapes.ttl") return new Response(SHAPES);
    if (path === "/context.jsonld") return new Response(CONTEXT);
    if (path === "/workflows.json") return Response.json({ followed_by: [] });
    if (path === CONTENT_PATH) {
      contentAsked();
      await gate;
      // a string body: Node 22's Response cannot read jsdom's Blob, which has no stream()
      return new Response("scan bytes", { headers: { "Content-Type": "application/pdf" } });
    }
    if (path === "/libraries/t1/scans/s1") return Response.json({ file_name: "dune.pdf" }, { headers: { ETag: '"v1"', "Allowed-Actions": "read" } });
    return new Response("not found", { status: 404 });
  });
  return { fetchFn, contentAsked, release };
}

function mount() {
  const fake = fakeService();
  service.current = fake.fetchFn as unknown as typeof fetch;
  const queries = new QueryClient({ defaultOptions: { queries: { retry: false } } });
  const client = createRpClient<paths>({ baseUrl: BASE, token: () => "tok", fetch: fake.fetchFn });
  const view = render(
    <QueryClientProvider client={queries}>
      <RpLayerProvider client={client} resources={resources} params={{ t: "t1" }} baseUrl={BASE} token={() => "tok"}>
        <MemoryRouter initialEntries={["/libraries/t1/scans/s1/content"]}>
          <Routes>
            <Route path="/libraries/:t/scans/:id/content" element={<ScanContent />} />
          </Routes>
        </MemoryRouter>
      </RpLayerProvider>
    </QueryClientProvider>,
  );
  return { ...fake, view };
}

let create: ReturnType<typeof vi.fn>;
let revoke: ReturnType<typeof vi.fn>;

beforeEach(() => {
  vi.spyOn(console, "warn").mockImplementation(() => undefined);
  create = vi.fn(() => MADE);
  revoke = vi.fn();
  URL.createObjectURL = create as unknown as typeof URL.createObjectURL;
  URL.revokeObjectURL = revoke as unknown as typeof URL.revokeObjectURL;
});
afterEach(() => {
  cleanup();
  vi.restoreAllMocks();
});

describe("the scan content page", () => {
  it("offers the content under an object URL and revokes that URL when it unmounts", async () => {
    const { release, view } = mount();
    release();
    const link = await screen.findByRole("link", { name: /Download/ });
    expect(link.getAttribute("href"), "the link points at the created URL").toBe(MADE);
    expect(revoke, "nothing is revoked while the page shows").not.toHaveBeenCalled();
    view.unmount();
    expect(revoke, "the created URL is revoked once").toHaveBeenCalledExactlyOnceWith(MADE);
  });

  it("creates no object URL when it unmounts before the content arrives", async () => {
    const { release, contentAsked, view } = mount();
    await waitFor(() => expect(contentAsked).toHaveBeenCalled());
    view.unmount();
    release();
    await new Promise((done) => setTimeout(done, 50)); // let the late response settle
    expect(create, "no URL is created for an unmounted page").not.toHaveBeenCalled();
    expect(revoke, "so none is left to revoke").not.toHaveBeenCalled();
  });
});
