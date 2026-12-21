import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { cleanup, render } from "@testing-library/react";
import type { ReactElement } from "react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import type { paths } from "../api/paths";
import { createRpClient } from "../domain/generated/rp_client";
import type { Renderers } from "../domain/generated/rp_react/fields";
import { RpLayerProvider, defineResources, useRpClient } from "../domain/generated/rp_react/index";
import { useLayer } from "../domain/generated/rp_react/layer";
import type { Layer } from "../domain/generated/rp_react/layer";

// DD-7 L3 W5: an application that passes `params` and `renderers` inline, new objects on each render, does not
// give the hooks below a new context each time.

const BASE = "http://svc.test";
const RESOURCES = defineResources<paths>({
  Book: { collection: "/libraries/{t}/books", member: "/libraries/{t}/books/{aggregate_id}" },
});

const fetchFn = vi.fn(async () => new Response("not found", { status: 404 }));
const queries = new QueryClient({ defaultOptions: { queries: { retry: false } } });
const client = createRpClient<paths>({ baseUrl: BASE, token: () => "tok", fetch: fetchFn });
const token = () => "tok";
const own = () => <p>own</p>;
const other = () => <p>other</p>;

function Capture({ seen }: { seen: Layer[] }) {
  seen.push(useLayer());
  return null;
}

function app(seen: Layer[], params: Record<string, string>, renderers?: Renderers): ReactElement {
  return (
    <QueryClientProvider client={queries}>
      <RpLayerProvider client={client} resources={RESOURCES} params={params} baseUrl={BASE} token={token} renderers={renderers}>
        <Capture seen={seen} />
      </RpLayerProvider>
    </QueryClientProvider>
  );
}

beforeEach(() => {
  vi.stubGlobal("fetch", fetchFn);
  vi.spyOn(console, "warn").mockImplementation(() => undefined);
});
afterEach(() => {
  cleanup();
  vi.unstubAllGlobals();
  vi.restoreAllMocks();
});

describe("the client hook", () => {
  it("returns the client the provider was given", () => {
    let seen: unknown;
    function Probe() {
      seen = useRpClient<paths>();
      return null;
    }
    render(
      <QueryClientProvider client={queries}>
        <RpLayerProvider client={client} resources={RESOURCES} params={{ t: "t1" }} baseUrl={BASE} token={token}>
          <Probe />
        </RpLayerProvider>
      </QueryClientProvider>,
    );
    expect(seen, "the very client of the app").toBe(client);
  });
});

describe("the context of the provider", () => {
  // [params, renderers] of the first render, then of the second, and whether the context stays the same
  const cases: [string, [Record<string, string>, Renderers | undefined], [Record<string, string>, Renderers | undefined], boolean][] = [
    ["equal inline params", [{ t: "t1" }, undefined], [{ t: "t1" }, undefined], true],
    ["equal inline renderers, the same members", [{ t: "t1" }, { byKey: { a: own } }], [{ t: "t1" }, { byKey: { a: own } }], true],
    ["another value in params", [{ t: "t1" }, undefined], [{ t: "t2" }, undefined], false],
    ["another renderer", [{ t: "t1" }, { byKey: { a: own } }], [{ t: "t1" }, { byKey: { a: other } }], false],
    ["a renderer added", [{ t: "t1" }, { byKey: { a: own } }], [{ t: "t1" }, { byKey: { a: own }, byEditor: { e: own } }], false],
  ];

  it.each(cases)("%s", (_name, first, second, same) => {
    const seen: Layer[] = [];
    const view = render(app(seen, ...first));
    view.rerender(app(seen, ...second));
    expect(seen.length, "the child rendered again").toBeGreaterThan(1);
    expect(seen.at(-1) === seen[0], "the context kept by value").toBe(same);
  });
});
