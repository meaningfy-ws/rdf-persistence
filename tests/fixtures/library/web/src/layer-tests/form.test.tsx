import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { cleanup, render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { readFileSync } from "node:fs";
import { dirname, resolve } from "node:path";
import { fileURLToPath } from "node:url";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import type { paths } from "../api/paths";
import { createRpClient } from "../domain/generated/rp_client";
import { ResourceForm } from "../domain/generated/rp_react/form";
import { RpLayerProvider, defineResources } from "../domain/generated/rp_react/index";

// The toy's served shapes and context, the documents the service serves at /shapes.ttl and /context.jsonld.
const GENERATED = resolve(dirname(fileURLToPath(import.meta.url)), "../../../domain/generated");
const SHAPES = readFileSync(resolve(GENERATED, "shapes.ttl"), "utf-8");
const CONTEXT = readFileSync(resolve(GENERATED, "context.jsonld"), "utf-8");

const BASE = "http://svc.test";
const LIB = "https://example.org/ns/library#";
const RESOURCES = defineResources<paths>({
  Book: { collection: "/libraries/{t}/books", member: "/libraries/{t}/books/{aggregate_id}" },
});

/** What the fake service received: the method, the path, the headers and the parsed JSON body. */
interface Sent {
  method: string;
  path: string;
  ifMatch: string | null;
  body: Record<string, unknown> | undefined;
}
type Handler = (sent: Sent) => Response | Promise<Response>;

const problem = (status: number, type: string, title: string, detail?: string) =>
  Response.json({ type, title, status, detail }, { status, headers: { "Content-Type": "application/problem+json" } });

const BOOK = {
  label: "Dune",
  genre: "fiction",
  chapters: [{ "@id": "https://example.org/chapters/c1" }],
  workflow_status: "in_review",
};
const MEMBER = "/libraries/t1/books/b1";

/** The book as the service serves it, with its version. */
const read = (body: Record<string, unknown> = BOOK, version = '"v3"') => () =>
  Response.json(body, { headers: { ETag: version, "Allowed-Actions": "read, modify" } });

/** The toy's shapes and context with one more property on `Book`, `extra` being its SHACL constraints. */
function extended(term: string, title: string, extra: string) {
  const shapes = `${SHAPES}\nlib:Book sh:property [ sh:path <${LIB}${term}> ; sh:name "${title}" ; sh:order 99 ; ${extra} ] .\n`;
  const context = JSON.parse(CONTEXT) as { "@context": Record<string, unknown> };
  context["@context"][term] = { "@id": `${LIB}${term}` };
  return { shapes, context: JSON.stringify(context) };
}

/** A fake `fetch` of the service: the three public files, plus the handlers by `METHOD path`. */
function fakeService(handlers: Record<string, Handler>, model = { shapes: SHAPES, context: CONTEXT }) {
  const seen: Sent[] = [];
  const files: Record<string, string> = { "/shapes.ttl": model.shapes, "/context.jsonld": model.context };
  const fetchFn = vi.fn(async (input: RequestInfo | URL, init?: RequestInit) => {
    const request = new Request(input, init);
    const path = new URL(request.url).pathname;
    if (path === "/workflows.json") return Response.json({ followed_by: [] });
    if (files[path] !== undefined) return new Response(files[path]);
    const text = await request.text();
    const sent: Sent = {
      method: request.method,
      path,
      ifMatch: request.headers.get("If-Match"),
      body: text === "" ? undefined : (JSON.parse(text) as Record<string, unknown>),
    };
    seen.push(sent);
    const handler = handlers[`${request.method} ${path}`];
    return handler ? handler(sent) : new Response("not found", { status: 404 });
  });
  const writes = () => seen.filter((s) => s.method === "POST" || s.method === "PUT");
  const reads = () => seen.filter((s) => s.method === "GET" && s.path === MEMBER);
  return { fetchFn, writes, reads };
}

function mount(
  handlers: Record<string, Handler>,
  options: {
    id?: string;
    model?: { shapes: string; context: string };
    onCreated?: (id: string) => void;
    onSaved?: (version: string) => void;
    onCancel?: () => void;
  } = {},
) {
  const service = fakeService(handlers, options.model);
  vi.stubGlobal("fetch", service.fetchFn);
  const queries = new QueryClient({ defaultOptions: { queries: { retry: false }, mutations: { retry: false } } });
  const client = createRpClient<paths>({ baseUrl: BASE, token: () => "tok", fetch: service.fetchFn });
  render(
    <QueryClientProvider client={queries}>
      <RpLayerProvider client={client} resources={RESOURCES} params={{ t: "t1" }} baseUrl={BASE} token={() => "tok"}>
        <ResourceForm className="Book" id={options.id} onCreated={options.onCreated} onSaved={options.onSaved} onCancel={options.onCancel} />
      </RpLayerProvider>
    </QueryClientProvider>,
  );
  return { ...service, queries };
}

const created = () => Response.json({}, { status: 201, headers: { Location: "/libraries/t1/books/b9", ETag: '"v1"' } });
const saved = () => Response.json({}, { status: 200, headers: { ETag: '"v4"' } });
const submit = () => userEvent.click(screen.getByRole("button", { name: "Save" }));

let warn: ReturnType<typeof vi.spyOn>;
beforeEach(() => {
  warn = vi.spyOn(console, "warn").mockImplementation(() => undefined); // the reader warns of the toy's unnamed properties
});
afterEach(() => {
  cleanup();
  vi.unstubAllGlobals();
  vi.restoreAllMocks();
});

describe("create", () => {
  // TC-2.3-1
  it("refuses a book without a label, and sends nothing", async () => {
    const service = mount({ "POST /libraries/t1/books": created });
    await screen.findByLabelText("Label");
    await submit();
    expect(await screen.findByText("Label is required"), "the message").toBeTruthy();
    expect(service.writes(), "no request").toHaveLength(0);
    await userEvent.type(screen.getByLabelText("Label"), "D");
    await waitFor(() => expect(screen.queryByText("Label is required"), "checked again on change").toBeNull());
  });

  // TC-2.3-2
  it("posts only the keys with a value, and gives the new id", async () => {
    const onCreated = vi.fn();
    const service = mount({ "POST /libraries/t1/books": created }, { onCreated });
    await userEvent.type(await screen.findByLabelText("Label"), "Dune");
    await userEvent.selectOptions(screen.getByLabelText("Genre"), "fiction");
    await submit();
    await waitFor(() => expect(onCreated).toHaveBeenCalledWith("b9"));
    expect(service.writes().map((w) => w.body), "the body").toEqual([{ label: "Dune", genre: "fiction" }]);
  });

  // TC-2.3-7 (S8)
  it.each([
    ["without the property", false],
    ["with a property the model added", true],
  ])("shows what the served model holds, %s", async (_name, added) => {
    const model = added ? extended("edition", "Edition", "sh:datatype <http://www.w3.org/2001/XMLSchema#string> ; sh:maxCount 1") : undefined;
    const service = mount({ "POST /libraries/t1/books": created }, { model });
    await screen.findByLabelText("Label");
    expect(screen.queryByLabelText("Edition") !== null, "the Edition input").toBe(added);
    if (added) {
      await userEvent.type(screen.getByLabelText("Label"), "Dune");
      await userEvent.type(screen.getByLabelText("Edition"), "Second");
      await submit();
      await waitFor(() => expect(service.writes()).toHaveLength(1));
      expect(service.writes()[0]?.body, "edition is sent").toEqual({ label: "Dune", edition: "Second" });
    }
  });
});

describe("the form's controls", () => {
  it("disables Save while a request runs, and enables it after", async () => {
    let answer: (response: Response) => void = () => undefined;
    const pending = new Promise<Response>((resolve) => (answer = resolve));
    const service = mount({ "POST /libraries/t1/books": () => pending });
    await userEvent.type(await screen.findByLabelText("Label"), "Dune");
    await submit();
    await waitFor(() => expect((screen.getByRole("button", { name: "Save" }) as HTMLButtonElement).disabled, "while it runs").toBe(true));
    expect(service.writes(), "one request").toHaveLength(1);
    answer(created());
    await waitFor(() => expect((screen.getByRole("button", { name: "Save" }) as HTMLButtonElement).disabled, "after").toBe(false));
  });

  it("shows no read-only field on a create, and sends none", async () => {
    const service = mount({ "POST /libraries/t1/books": created });
    await userEvent.type(await screen.findByLabelText("Label"), "Dune");
    expect(screen.queryByTestId("rp-field-workflow_status"), "no read-only field").toBeNull();
    await submit();
    await waitFor(() => expect(service.writes()).toHaveLength(1));
    expect(service.writes()[0]?.body, "only the typed key").toEqual({ label: "Dune" });
  });

  it("calls onCancel from Cancel, and sends nothing", async () => {
    const onCancel = vi.fn();
    const service = mount({ "POST /libraries/t1/books": created }, { onCancel });
    await screen.findByLabelText("Label");
    await userEvent.click(screen.getByRole("button", { name: "Cancel" }));
    expect(onCancel).toHaveBeenCalledOnce();
    expect(service.writes()).toHaveLength(0);
  });

  it("names a field's error on the input: aria-invalid and aria-describedby", async () => {
    mount({ "POST /libraries/t1/books": created });
    const input = await screen.findByLabelText("Label");
    expect(input.getAttribute("aria-invalid"), "valid at first").toBeNull();
    await submit();
    const message = await screen.findByText("Label is required");
    await waitFor(() => expect(input.getAttribute("aria-invalid")).toBe("true"));
    const described = (input.getAttribute("aria-describedby") ?? "").split(" ");
    expect(described, "the error element's id").toContain(message.id);
    expect(message.id, "has an id").not.toBe("");
  });
});

describe("edit", () => {
  const genre = async (value: string) => userEvent.selectOptions(await screen.findByLabelText("Genre"), value);

  // an emptied value or list leaves the body
  it("removes the key of a cleared value and of an emptied list, and keeps the others", async () => {
    const model = extended("tags", "Tags", "sh:datatype <http://www.w3.org/2001/XMLSchema#string>");
    const service = mount(
      { [`GET ${MEMBER}`]: read({ ...BOOK, tags: ["a"] }), [`PUT ${MEMBER}`]: saved },
      { id: "b1", model },
    );
    await userEvent.selectOptions(await screen.findByLabelText("Genre"), "");
    await userEvent.click(await screen.findByRole("button", { name: "Remove Tags 1" }));
    await submit();
    await waitFor(() => expect(service.writes()).toHaveLength(1));
    const body = service.writes()[0]?.body ?? {};
    expect(Object.keys(body), "a cleared value").not.toContain("genre");
    expect(Object.keys(body), "an emptied list").not.toContain("tags");
    expect(body, "the rest as read, but for the read-only state").toEqual({ label: "Dune", chapters: BOOK.chapters });
  });

  // TC-2.3-3
  it("puts the body read with only the edited key replaced, against the version read", async () => {
    const onSaved = vi.fn();
    const service = mount({ [`GET ${MEMBER}`]: read(), [`PUT ${MEMBER}`]: saved }, { id: "b1", onSaved });
    await genre("poetry");
    await submit();
    await waitFor(() => expect(onSaved).toHaveBeenCalledWith('"v4"'));
    const [put] = service.writes();
    expect(put?.ifMatch, "If-Match").toBe('"v3"');
    const { workflow_status: _state, ...writable } = BOOK;
    expect(put?.body, "the body read less its read-only keys, chapters unchanged").toEqual({ ...writable, genre: "poetry" });
  });

  // TC-2.3-8 (the edit body): the service refuses a body that sets a read-only slot, so none goes back
  it("leaves every read-only key the body held out of the edit", async () => {
    const assigned = { ...BOOK, assigned_to: ["https://idp.test/users/rita"] };
    const service = mount({ [`GET ${MEMBER}`]: read(assigned), [`PUT ${MEMBER}`]: saved }, { id: "b1", onSaved: vi.fn() });
    await genre("poetry");
    await submit();
    await waitFor(() => expect(service.writes()).toHaveLength(1));
    const body = service.writes()[0]?.body ?? {};
    expect(Object.keys(body).sort(), "the keys sent").toEqual(["chapters", "genre", "label"]);
  });

  // DD-12 C: a refetch (the live refresh invalidates ["rp"]) does not move an open form to the new version
  it("keeps the body and version it read when the book is read again, until Reload", async () => {
    let answers = 0;
    const service = mount(
      {
        [`GET ${MEMBER}`]: () => read(answers++ === 0 ? BOOK : { ...BOOK, label: "Dune, revised" }, answers === 1 ? '"v3"' : '"v4"')(),
        [`PUT ${MEMBER}`]: saved,
      },
      { id: "b1" },
    );
    await genre("poetry");
    await service.queries.invalidateQueries({ queryKey: ["rp"] });
    await waitFor(() => expect(service.reads(), "read again").toHaveLength(2));
    await waitFor(() => expect(service.queries.isFetching(), "every refetch landed, the behaviour files too").toBe(0));
    expect((screen.getByLabelText("Genre") as HTMLSelectElement).value, "the edit is kept").toBe("poetry");
    expect((screen.getByLabelText("Label") as HTMLInputElement).value, "the body it read").toBe("Dune");
    await submit();
    await waitFor(() => expect(service.writes()).toHaveLength(1));
    expect(service.writes()[0]?.ifMatch, "the version it read").toBe('"v3"');
    expect(service.writes()[0]?.body?.label, "the body it read").toBe("Dune");
  });

  // error-matrix row 20
  it("shows no form when the member cannot be read", async () => {
    mount({ [`GET ${MEMBER}`]: () => problem(404, "https://x.test/problems/not-found", "Not found") }, { id: "b1" });
    expect((await screen.findByRole("alert")).textContent, "the title").toBe("Not found");
    expect(screen.queryByRole("button", { name: "Save" }), "no form").toBeNull();
  });

  // TC-2.3-8
  it("shows a read-only field as text", async () => {
    mount({ [`GET ${MEMBER}`]: read() }, { id: "b1" });
    const state = await screen.findByTestId("rp-field-workflow_status");
    expect(state.tagName, "not an input").not.toBe("INPUT");
    expect(state.textContent, "its value").toContain("in_review");
  });

  // TC-2.3-4
  it.each([
    ["409 conflict", () => problem(409, "https://x.test/problems/conflict", "Conflict")],
    ["412", () => problem(412, "https://x.test/problems/precondition-failed", "Precondition failed")],
  ])("offers Reload when the answer is %s, and Reload re-reads and resets", async (_name, refusal) => {
    const service = mount({ [`GET ${MEMBER}`]: read(), [`PUT ${MEMBER}`]: refusal }, { id: "b1" });
    await genre("poetry");
    await submit();
    expect(
      await screen.findByText("This was changed since you opened it. Reloading discards your edits."),
      "the message",
    ).toBeTruthy();
    await userEvent.click(screen.getByRole("button", { name: "Reload" }));
    await waitFor(() => expect(service.reads(), "read again").toHaveLength(2));
    await waitFor(() => expect((screen.getByLabelText("Genre") as HTMLSelectElement).value, "the edit is gone").toBe("fiction"));
    expect(screen.queryByRole("button", { name: "Reload" }), "the notice is gone").toBeNull();
  });

  // TC-2.3-4 (third), TC-2.3-5, TC-2.3-6 and the other refusals
  it.each([
    ["another 409: its title", problem(409, "https://x.test/problems/key-conflict", "Key conflict"), "Key conflict"],
    ["422: its detail", problem(422, "https://x.test/problems/invalid", "Invalid", "genre is not a choice"), "genre is not a choice"],
    ["400 without detail: its title", problem(400, "https://x.test/problems/bad", "Bad request"), "Bad request"],
    ["403", problem(403, "https://x.test/problems/forbidden", "Forbidden"), "You may not change this."],
    ["another status: its title", problem(500, "https://x.test/problems/oops", "Oops"), "Oops"],
    ["no problem document", new Response("", { status: 502 }), "The service did not answer."],
  ])("shows the refusal for %s in an alert, keeping the values", async (_name, refusal, message) => {
    mount({ [`GET ${MEMBER}`]: read(), [`PUT ${MEMBER}`]: () => refusal.clone() }, { id: "b1" });
    await genre("poetry");
    await submit();
    expect((await screen.findByRole("alert")).textContent, "the alert").toContain(message);
    expect(screen.queryByRole("button", { name: "Reload" }), "no Reload").toBeNull();
    expect((screen.getByLabelText("Genre") as HTMLSelectElement).value, "the edit is kept").toBe("poetry");
  });
});

describe("the shape's constraints, checked before sending", () => {
  const XSD = "http://www.w3.org/2001/XMLSchema#";
  const text = (extra: string) => `sh:datatype <${XSD}string> ; ${extra}`;
  const number = (extra: string) => `sh:datatype <${XSD}integer> ; sh:maxCount 1 ; ${extra}`;
  // [constraints of `edition`, the value the book was read with, the message or null when the value passes]
  const rows: [string, string, unknown, string | null][] = [
    ["a value that is too long", text("sh:maxCount 1 ; sh:maxLength 3"), "abcd", "Edition holds at most 3 characters"],
    ["a value of the longest length", text("sh:maxCount 1 ; sh:maxLength 3"), "abc", null],
    ["a value that is too short", text("sh:maxCount 1 ; sh:minLength 3"), "ab", "Edition needs at least 3 characters"],
    ["a value that does not match the pattern", text('sh:maxCount 1 ; sh:pattern "^a"'), "b", "Edition does not have the expected form"],
    ["a value that matches the pattern", text('sh:maxCount 1 ; sh:pattern "^a"'), "ab", null],
    ["a number below the minimum", number("sh:minInclusive 5"), 3, "Edition must be at least 5"],
    ["a number above the maximum", number("sh:maxInclusive 5"), 7, "Edition must be at most 5"],
    ["a number within bounds", number("sh:minInclusive 1 ; sh:maxInclusive 5"), 3, null],
    ["too few values", text("sh:minCount 2"), ["a"], "Edition needs at least 2 values"],
    ["too many values", text("sh:maxCount 2"), ["a", "b", "c"], "Edition holds at most 2 values"],
    ["values within the counts", text("sh:minCount 1 ; sh:maxCount 2"), ["a", "b"], null],
  ];

  it.each(rows)("%s", async (_name, constraints, value, message) => {
    const model = extended("edition", "Edition", constraints);
    const service = mount(
      { [`GET ${MEMBER}`]: read({ ...BOOK, edition: value }), [`PUT ${MEMBER}`]: saved },
      { id: "b1", model },
    );
    await screen.findByTestId("rp-field-edition");
    await submit();
    if (message === null) {
      await waitFor(() => expect(service.writes(), "the value passes").toHaveLength(1));
    } else {
      expect(await screen.findByText(message), "the message").toBeTruthy();
      expect(service.writes(), "nothing sent").toHaveLength(0);
    }
  });

  // DD-4: a pattern that does not compile
  it("does not check a pattern that does not compile, and warns once naming the field", async () => {
    const model = extended("edition", "Edition", text('sh:maxCount 1 ; sh:pattern "(unclosed"'));
    const service = mount({ [`GET ${MEMBER}`]: read({ ...BOOK, edition: "x" }), [`PUT ${MEMBER}`]: saved }, { id: "b1", model });
    await screen.findByTestId("rp-field-edition");
    await submit();
    await waitFor(() => expect(service.writes(), "the value is sent").toHaveLength(1));
    const warned = warn.mock.calls.filter((call: unknown[]) => String(call[0]).includes("edition"));
    expect(warned, "one warning naming the field").toHaveLength(1);
  });
});

describe("a date and time with a zone", () => {
  // The service keeps the zone it was given; the input shows the instant in the browser's zone.
  const instant = (iso: string) => {
    const date = new Date(iso);
    const pad = (n: number) => String(n).padStart(2, "0");
    return `${date.getFullYear()}-${pad(date.getMonth() + 1)}-${pad(date.getDate())}T${pad(date.getHours())}:${pad(date.getMinutes())}`;
  };

  it.each([["Z", "2026-03-04T10:30:00Z"], ["an offset", "2026-03-04T10:30:00+02:00"]])(
    "shows a value with %s and sends it back unchanged when it is not edited",
    async (_name, stored) => {
      const model = extended("reviewed", "Reviewed", "sh:datatype <http://www.w3.org/2001/XMLSchema#dateTime> ; sh:maxCount 1");
      const service = mount(
        { [`GET ${MEMBER}`]: read({ ...BOOK, reviewed: stored }), [`PUT ${MEMBER}`]: saved },
        { id: "b1", model },
      );
      const input = (await screen.findByLabelText("Reviewed")) as HTMLInputElement;
      expect(input.value, "shown in datetime-local").toBe(instant(stored));
      await userEvent.selectOptions(screen.getByLabelText("Genre"), "poetry");
      await submit();
      await waitFor(() => expect(service.writes()).toHaveLength(1));
      expect(service.writes()[0]?.body?.reviewed, "sent as read").toBe(stored);
    },
  );
});
