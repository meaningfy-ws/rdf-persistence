import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { act, cleanup, fireEvent, render, screen, waitFor } from "@testing-library/react";
import { MemoryRouter, Route, Routes } from "react-router";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import type { paths } from "../api/paths";
import { createRpClient } from "../domain/generated/rp_client";
import { RpLayerProvider } from "../domain/generated/rp_react/index";
import { resources } from "../app/resources";

// The toy's Assignees page (the how-to's sample): it saves with the version read with the assignees, and keeps
// what the user typed while the book is read again.

const HERE = location.origin;

/** A fake service: the book's version moves on `bump`; the assignees are one principal; the PUT is kept. */
function fakeService() {
  const state = { version: '"v1"', puts: [] as Request[], assignmentReads: 0, bookReads: 0 };
  const fetchFn = vi.fn(async (input: RequestInfo | URL, init?: RequestInit) => {
    const request = new Request(input, init);
    const path = new URL(request.url).pathname;
    if (path === "/libraries/t1/books/b1/assignments") {
      state.assignmentReads += 1;
      const assigned = state.assignmentReads === 1 ? ["p1"] : ["p1", "p3"]; // a second read finds one more
      return Response.json({ assignments: [{ assigned_to: assigned }], total: 1, limit: 100, offset: 0 });
    }
    if (path === "/libraries/t1/books/b1/assignees" && request.method === "PUT") {
      state.puts.push(request);
      return Response.json({}, { headers: { ETag: '"v9"' } });
    }
    if (path === "/libraries/t1/books/b1") state.bookReads += 1;
    if (path === "/libraries/t1/books/b1") return Response.json({ label: "Dune" }, { headers: { ETag: state.version } });
    return new Response("not found", { status: 404 });
  });
  return { state, fetchFn };
}

beforeEach(() => {
  vi.spyOn(console, "error").mockImplementation(() => undefined);
  vi.spyOn(console, "warn").mockImplementation(() => undefined);
});
afterEach(() => {
  cleanup();
  vi.unstubAllGlobals();
  vi.restoreAllMocks();
  vi.resetModules();
});

describe("the Assignees page", () => {
  it("saves against the version read with the assignees and keeps the typed text when the book is read again", async () => {
    const service = fakeService();
    vi.stubGlobal("fetch", service.fetchFn); // the page's own client takes the global fetch when its module loads
    const { Assignees } = await import("../app/Assignees");
    const queries = new QueryClient({ defaultOptions: { queries: { retry: false } } });
    const client = createRpClient<paths>({ baseUrl: HERE, fetch: service.fetchFn as typeof fetch });
    render(
      <QueryClientProvider client={queries}>
        <RpLayerProvider client={client} resources={resources} params={{ t: "t1" }} baseUrl={HERE} token={() => "tok"}>
          <MemoryRouter initialEntries={["/libraries/t1/books/b1/assignees"]}>
            <Routes>
              <Route path="libraries/:t/books/:id/assignees" element={<Assignees />} />
            </Routes>
          </MemoryRouter>
        </RpLayerProvider>
      </QueryClientProvider>,
    );
    const box = (await screen.findByLabelText("Assignees (one principal per line)")) as HTMLTextAreaElement;
    await waitFor(() => expect(box.value, "the assignees read").toBe("p1"));
    await waitFor(() => expect((screen.getByRole("button", { name: "Save" }) as HTMLButtonElement).disabled).toBe(false));

    expect(service.state.assignmentReads, "one read before the refetch").toBe(1);
    fireEvent.change(box, { target: { value: "p1\np2" } });
    service.state.version = '"v2"'; // another writer moved the book; the book and the assignees are read again
    await act(async () => {
      await queries.invalidateQueries({ queryKey: ["rp", "Book", "member"] });
      await queries.invalidateQueries({ queryKey: ["assignments"] });
    });
    await waitFor(() => expect(queries.isFetching(), "the reads are over").toBe(0));
    expect(service.state.assignmentReads, "the assignees were read again").toBeGreaterThan(1);
    expect(service.state.bookReads, "the book was read again").toBeGreaterThan(1);
    expect((screen.getByLabelText("Assignees (one principal per line)") as HTMLTextAreaElement).value, "the typed text survives the refetch").toBe("p1\np2");

    fireEvent.click(screen.getByRole("button", { name: "Save" }));
    await waitFor(() => expect(service.state.puts, "one save").toHaveLength(1));
    expect(service.state.puts[0]?.headers.get("If-Match"), "the version read with the assignees").toBe('"v1"');
  });
});
