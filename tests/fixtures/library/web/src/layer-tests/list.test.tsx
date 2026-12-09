import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { cleanup, render, screen, waitFor, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { readFileSync } from "node:fs";
import { dirname, resolve } from "node:path";
import { fileURLToPath } from "node:url";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import type { paths } from "../api/paths";
import { createRpClient } from "../domain/generated/rp_client";
import { ResourceList, listStateFromSearch, listStateToSearch } from "../domain/generated/rp_react/list";
import type { ListState, ResourceListProps } from "../domain/generated/rp_react/list";
import { RpLayerProvider, defineResources } from "../domain/generated/rp_react/index";

const GENERATED = resolve(dirname(fileURLToPath(import.meta.url)), "../../../domain/generated");
const SHAPES = readFileSync(resolve(GENERATED, "shapes.ttl"), "utf-8");
const CONTEXT = readFileSync(resolve(GENERATED, "context.jsonld"), "utf-8");

const BASE = "http://svc.test";
const COLLECTION = "/libraries/t1/books";
const RESOURCES = defineResources<paths>({
  Book: { collection: "/libraries/{t}/books", member: "/libraries/{t}/books/{aggregate_id}" },
});

const itemOf = (id: string, body: Record<string, unknown>) => ({ id: `${BASE}${COLLECTION}/${id}`, ...body });
const BOOKS = [
  itemOf("b1", { isbn: "111", label: "Dune", genre: "fiction", published: "1965-08-01", sequel_of: "b0" }),
  itemOf("b2", { isbn: "222", label: "Emma", genre: "poetry", published: "1815-12-23" }),
  itemOf("b3", { isbn: "333", label: "Odes", genre: "poetry", published: "1819-01-01" }),
];

const problem = (status: number, title: string) =>
  Response.json(
    { type: "https://x.test/problems/forbidden", title, status },
    { status, headers: { "Content-Type": "application/problem+json" } },
  );

type Page = (query: URLSearchParams) => Response;

/** A fake `fetch` of the service: the three public files, and the list answered by `page`; each list query is kept. */
function fakeService(page: Page) {
  const queries: URLSearchParams[] = [];
  const files: Record<string, string> = { "/shapes.ttl": SHAPES, "/context.jsonld": CONTEXT };
  const fetchFn = vi.fn(async (input: RequestInfo | URL, init?: RequestInit) => {
    const url = new URL(new Request(input, init).url);
    if (url.pathname === "/workflows.json") return Response.json({ followed_by: [] });
    const file = files[url.pathname];
    if (file !== undefined) return new Response(file);
    if (url.pathname !== COLLECTION) return new Response("not found", { status: 404 });
    queries.push(url.searchParams);
    return page(url.searchParams);
  });
  return { fetchFn, queries };
}

const ofItems = (items: unknown[], next?: string) => () => Response.json(next === undefined ? { items } : { items, next_cursor: next });

function mount(page: Page, props: Partial<ResourceListProps> = {}, state: ListState = { filters: {}, cursors: [] }) {
  const service = fakeService(page);
  vi.stubGlobal("fetch", service.fetchFn);
  const onState = vi.fn();
  const onOpen = vi.fn();
  const queries = new QueryClient({ defaultOptions: { queries: { retry: false }, mutations: { retry: false } } });
  const client = createRpClient<paths>({ baseUrl: BASE, token: () => "tok", fetch: service.fetchFn });
  const view = (current: ListState) => (
    <QueryClientProvider client={queries}>
      <RpLayerProvider client={client} resources={RESOURCES} params={{ t: "t1" }} baseUrl={BASE} token={() => "tok"}>
        <ResourceList className="Book" state={current} onState={onState} onOpen={onOpen} {...props} />
      </RpLayerProvider>
    </QueryClientProvider>
  );
  const { rerender } = render(view(state));
  return { ...service, onState, onOpen, show: (next: ListState) => rerender(view(next)) };
}

beforeEach(() => {
  vi.spyOn(console, "warn").mockImplementation(() => undefined); // the reader warns of the toy's unnamed properties
});
afterEach(() => {
  cleanup();
  vi.unstubAllGlobals();
  vi.restoreAllMocks();
});

describe("the rows", () => {
  // TC-2.4-1
  it("shows the default columns and one row for each book", async () => {
    mount(ofItems(BOOKS));
    expect(await screen.findByTestId("rp-row-b1")).toBeTruthy();
    const headers = screen.getAllByRole("columnheader").map((header) => header.textContent);
    expect(headers, "the first four single-valued simple fields in form order").toEqual(["ISBN", "Publication date", "Genre", "Label"]);
    expect(headers.join(" "), "the read-only stamps are never a default column").not.toMatch(/created|modified/i);
    expect(screen.getAllByTestId(/^rp-row-/).map((row) => row.dataset.testid), "one row each").toEqual(["rp-row-b1", "rp-row-b2", "rp-row-b3"]);
    expect(within(screen.getByTestId("rp-row-b2")).getAllByRole("cell").map((cell) => cell.textContent)).toEqual(["222", "1815-12-23", "poetry", "Emma"]);
  });

  it("asks for the shown columns by name, so the stamps come back and show", async () => {
    const stamped = BOOKS.map((book) => ({ ...book, created: "2026-01-02T03:04:05Z", modified: "2026-02-03T04:05:06Z" }));
    const { queries } = mount(ofItems(stamped), { columns: ["label", "created", "modified"] });
    const row = await screen.findByTestId("rp-row-b1");
    expect(queries.at(-1)?.getAll("fields"), "one comma-separated value").toEqual(["label,created,modified"]);
    expect(within(row).getAllByRole("cell").map((cell) => cell.textContent)).toEqual(["Dune", "2026-01-02T03:04:05Z", "2026-02-03T04:05:06Z"]);
  });

  it("leaves a read-only column other than a stamp out of fields, which the service would refuse", async () => {
    const { queries } = mount(ofItems(BOOKS), { columns: ["label", "created", "creator"] });
    await screen.findByTestId("rp-row-b1");
    expect(screen.getAllByRole("columnheader"), "creator is still a shown column").toHaveLength(3);
    expect(queries.at(-1)?.getAll("fields"), "creator is not asked for").toEqual(["label,created"]);
  });

  it("sends no fields when no shown column is a stamp", async () => {
    const { queries } = mount(ofItems(BOOKS));
    await screen.findByTestId("rp-row-b1");
    expect(queries.at(-1)?.has("fields"), "the listing stays a plain one").toBe(false);
  });

  it("shows a reference column as the id in a button, and text when there is no id", async () => {
    const { onOpen } = mount(ofItems(BOOKS), { columns: ["label", "sequel_of"] });
    await screen.findByTestId("rp-row-b1");
    await userEvent.click(within(screen.getByTestId("rp-row-b1")).getByRole("button", { name: "b0" }));
    expect(onOpen, "opens the target, and only it").toHaveBeenCalledOnce();
    expect(onOpen).toHaveBeenCalledWith("Book", "b0");
    expect(within(screen.getByTestId("rp-row-b2")).queryByRole("button"), "no id, no button").toBeNull();
  });

  it("opens a row on a click, and a reference button's Enter opens only the reference", async () => {
    const { onOpen } = mount(ofItems(BOOKS), { columns: ["label", "sequel_of"] });
    await userEvent.click(within(await screen.findByTestId("rp-row-b2")).getByText("Emma"));
    expect(onOpen, "the row").toHaveBeenCalledOnce();
    expect(onOpen).toHaveBeenLastCalledWith("Book", "b2");
    onOpen.mockClear();
    within(screen.getByTestId("rp-row-b1")).getByRole("button", { name: "b0" }).focus();
    await userEvent.keyboard("{Enter}");
    expect(onOpen, "only the reference, not the row").toHaveBeenCalledOnce();
    expect(onOpen).toHaveBeenCalledWith("Book", "b0");
  });

  // TC-2.4-4
  it("opens a row on Enter", async () => {
    const { onOpen } = mount(ofItems(BOOKS));
    const row = await screen.findByTestId("rp-row-b2");
    row.focus();
    await userEvent.keyboard("{Enter}");
    expect(onOpen).toHaveBeenCalledWith("Book", "b2");
  });

  // TC-2.4-5
  it.each([
    ["an empty page", ofItems([]), "Nothing here yet.", "status"],
    ["a refusal", () => problem(403, "Forbidden"), "Forbidden", "alert"],
  ])("tells the reader %s", async (_name, page, text, role) => {
    mount(page);
    const found = role === "alert" ? await screen.findByRole("alert") : await screen.findByText(text);
    expect(found.textContent, "the text").toBe(text);
    expect(screen.queryAllByTestId(/^rp-row-/), "no rows").toHaveLength(0);
  });

  it.each([
    ["decodes an escaped id", "a%20b", "a b"],
    ["keeps a malformed id raw and still renders the list", "%E0%A4%A", "%E0%A4%A"],
  ])("%s", async (_name, segment, expected) => {
    const { onOpen } = mount(ofItems([itemOf(segment, { label: "Odd" }), BOOKS[0]]));
    expect(await screen.findByTestId("rp-row-b1"), "the other row renders").toBeTruthy();
    await userEvent.click(within(screen.getByTestId(`rp-row-${expected}`)).getByText("Odd"));
    expect(onOpen).toHaveBeenCalledWith("Book", expected);
  });

  it("is busy while loading", async () => {
    mount(ofItems(BOOKS));
    expect(screen.getByRole("table", { busy: true }), "busy at first").toBeTruthy();
    await screen.findByTestId("rp-row-b1");
    expect(screen.getByRole("table", { busy: false }), "not busy after").toBeTruthy();
  });
});

describe("the filters", () => {
  // TC-2.4-2
  it("sends both filters once and gives the state without cursors", async () => {
    const { queries, onState } = mount(ofItems(BOOKS), { filters: ["genre", "label~"] }, { filters: {}, cursors: ["old"] });
    await userEvent.selectOptions(await screen.findByLabelText("Genre"), "fiction");
    await userEvent.type(screen.getByLabelText("Label contains"), "Du{Enter}");
    await waitFor(() => expect(onState).toHaveBeenCalledWith({ filters: { genre: "fiction", "label~": "Du" }, cursors: [] }));
    expect(onState).toHaveBeenCalledOnce();
    expect(queries[0]?.get("cursor"), "the first request carries the old cursor").toBe("old");
  });

  it("asks the service with the filters the state holds", async () => {
    const { queries } = mount(ofItems(BOOKS), { filters: ["genre", "label~"] }, { filters: { genre: "fiction", "label~": "Du" }, cursors: [] });
    await waitFor(() => expect(queries).toHaveLength(1));
    expect(queries[0]?.getAll("genre"), "once").toEqual(["fiction"]);
    expect(queries[0]?.getAll("label~"), "once").toEqual(["Du"]);
    expect(queries[0]?.get("limit"), "the default limit").toBe("20");
  });
});

describe("the pages", () => {
  // TC-2.4-3
  it("asks for the next cursor, and Previous returns to the first page", async () => {
    const page: Page = (query) => (query.get("cursor") === "c2" ? ofItems([BOOKS[2]])(): ofItems([BOOKS[0]], "c2")());
    const { queries, onState, show } = mount(page);
    await screen.findByTestId("rp-row-b1");
    expect(screen.queryByRole("button", { name: "Previous" }), "none before the first").toBeNull();
    await userEvent.click(screen.getByRole("button", { name: "Next" }));
    expect(onState).toHaveBeenLastCalledWith({ filters: {}, cursors: ["c2"] });
    show({ filters: {}, cursors: ["c2"] });
    await screen.findByTestId("rp-row-b3");
    expect(queries.at(-1)?.get("cursor"), "the second request").toBe("c2");
    expect(screen.queryByRole("button", { name: "Next" }), "no next on the last page").toBeNull();
    await userEvent.click(screen.getByRole("button", { name: "Previous" }));
    expect(onState).toHaveBeenLastCalledWith({ filters: {}, cursors: [] });
    show({ filters: {}, cursors: [] });
    await screen.findByTestId("rp-row-b1");
    expect(queries.at(-1)?.get("cursor"), "no cursor again").toBeNull();
  });
});

describe("the state in a query string", () => {
  // TC-2.4-6
  it.each<[string, ListState]>([
    ["nothing", { filters: {}, cursors: [] }],
    ["filters and cursors", { filters: { genre: "fiction", "label~": "a&b = c" }, cursors: ["c1", "c 2"] }],
  ])("gives back the same state for %s", (_name, state) => {
    expect(listStateFromSearch(listStateToSearch(state))).toEqual(state);
    expect(listStateFromSearch(`?${listStateToSearch(state)}`), "a leading ?").toEqual(state);
  });
});
