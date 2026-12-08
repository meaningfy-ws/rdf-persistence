import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { cleanup, render, screen, waitFor, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { readFileSync } from "node:fs";
import { dirname, resolve } from "node:path";
import { fileURLToPath } from "node:url";
import { useForm } from "react-hook-form";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import type { paths } from "../api/paths";
import { createRpClient } from "../domain/generated/rp_client";
import { FieldInput } from "../domain/generated/rp_react/fields";
import type { Renderers } from "../domain/generated/rp_react/fields";
import { RpLayerProvider, defineResources } from "../domain/generated/rp_react/index";
import type { Field } from "../domain/generated/rp_react/shapes";

const GENERATED = resolve(dirname(fileURLToPath(import.meta.url)), "../../../domain/generated");
const SHAPES = readFileSync(resolve(GENERATED, "shapes.ttl"), "utf-8");
const CONTEXT = readFileSync(resolve(GENERATED, "context.jsonld"), "utf-8");

const BASE = "http://svc.test";
const RESOURCES = defineResources<paths>({
  Book: { collection: "/libraries/{t}/books", member: "/libraries/{t}/books/{aggregate_id}" },
});

type Handler = (request: Request) => Response;

/** A fake `fetch` of the service: the toy's behaviour files (the fields here are built by hand) and the handlers given. */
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
  return { fetchFn, seen };
}

const field = (over: Partial<Field> = {}): Field => ({
  key: "f",
  path: "urn:f",
  title: "Field",
  order: 0,
  kind: "text",
  required: false,
  multiple: false,
  minCount: 0,
  readOnly: false,
  ...over,
});

/** The fields in a react-hook-form form, with the form's values printed in `<output>`. */
function Probe({ fields, defaults = {} }: { fields: Field[]; defaults?: Record<string, unknown> }) {
  const { control, watch } = useForm({ defaultValues: defaults });
  return (
    <>
      {fields.map((f) => (
        <FieldInput key={f.key} field={f} name={f.key} control={control} />
      ))}
      <output data-testid="values">{JSON.stringify(watch())}</output>
    </>
  );
}

function mount(fields: Field[], options: { defaults?: Record<string, unknown>; renderers?: Renderers; handlers?: Record<string, Handler> } = {}) {
  const service = fakeService(options.handlers);
  vi.stubGlobal("fetch", service.fetchFn);
  const queries = new QueryClient({ defaultOptions: { queries: { retry: false } } });
  const client = createRpClient<paths>({ baseUrl: BASE, token: () => "tok", fetch: service.fetchFn });
  render(
    <QueryClientProvider client={queries}>
      <RpLayerProvider
        client={client}
        resources={RESOURCES}
        params={{ t: "t1" }}
        baseUrl={BASE}
        token={() => "tok"}
        renderers={options.renderers}
      >
        <Probe fields={fields} defaults={options.defaults} />
      </RpLayerProvider>
    </QueryClientProvider>,
  );
  return service;
}

const values = () => JSON.parse(screen.getByTestId("values").textContent ?? "{}") as Record<string, unknown>;

let warn: ReturnType<typeof vi.spyOn>;
beforeEach(() => {
  warn = vi.spyOn(console, "warn").mockImplementation(() => undefined); // the reader of the (empty) shapes may warn
});
afterEach(() => {
  cleanup();
  vi.unstubAllGlobals();
  vi.restoreAllMocks();
});

describe("the default input of each kind", () => {
  const cases: [string, Partial<Field>, string, Record<string, string>, number?][] = [
    ["text", { maxLength: 5, pattern: "^a" }, "INPUT", { type: "text", maxlength: "5", pattern: "^a" }],
    ["url", { kind: "url" }, "INPUT", { type: "url" }],
    ["multiline", { kind: "multiline", maxLength: 40 }, "TEXTAREA", { maxlength: "40" }],
    ["boolean", { kind: "boolean" }, "INPUT", { type: "checkbox" }],
    ["integer", { kind: "integer", min: 1, max: 9 }, "INPUT", { type: "number", step: "1", min: "1", max: "9" }],
    ["decimal", { kind: "decimal" }, "INPUT", { type: "number", step: "any" }],
    ["date", { kind: "date" }, "INPUT", { type: "date" }],
    ["datetime", { kind: "datetime" }, "INPUT", { type: "datetime-local" }],
    ["choice", { kind: "choice", choices: ["a", "b"] }, "SELECT", {}, 3],
    ["required choice", { kind: "choice", choices: ["a", "b"], required: true }, "SELECT", {}, 2],
    ["unregistered reference", { kind: "reference", target: "Nope" }, "INPUT", { type: "url" }],
  ];

  // TC-2.2-1, one value
  it.each(cases)("%s: one value", (_name, over, tag, attributes, options) => {
    mount([field({ help: "About it", ...over })]);
    const input = screen.getByTestId("rp-field-f");
    expect(input.tagName, "the element").toBe(tag);
    expect(screen.getByLabelText("Field"), "labelled by the title").toBe(input);
    for (const [name, value] of Object.entries(attributes)) {
      expect(input.getAttribute(name), name).toBe(value);
    }
    if (options !== undefined) expect(within(input).getAllByRole("option"), "the options").toHaveLength(options);
    const help = screen.getByText("About it");
    expect(input.getAttribute("aria-describedby"), "help linked").toContain(help.id);
  });
});

describe("several values", () => {
  // TC-2.2-1, several
  it("a list of text: one input per value, with Add and Remove", async () => {
    const user = userEvent.setup();
    mount([field({ multiple: true, help: "About it" })], { defaults: { f: ["a", "b"] } });
    const group = screen.getByRole("group", { name: "Field" });
    expect(group, "the group is the test id").toBe(screen.getByTestId("rp-field-f"));
    expect(group.getAttribute("aria-describedby"), "help linked").toContain(screen.getByText("About it").id);
    expect(within(group).getAllByRole("textbox"), "one per value").toHaveLength(2);
    await user.click(screen.getByRole("button", { name: /add/i }));
    await user.type(within(group).getAllByRole("textbox")[2] as HTMLElement, "c");
    expect(values().f, "added").toEqual(["a", "b", "c"]);
    await user.click(screen.getAllByRole("button", { name: /remove/i })[0] as HTMLElement);
    expect(values().f, "removed").toEqual(["b", "c"]);
  });

  // TC-2.2-1, several, each kind: Add appends the kind's empty value, Remove drops the row asked for
  it.each([
    ["url", { kind: "url" }, ["http://a.test", "http://b.test"], ""],
    ["multiline", { kind: "multiline" }, ["a", "b"], ""],
    ["integer", { kind: "integer" }, [1, 2], ""],
    ["decimal", { kind: "decimal" }, [1.5, 2.5], ""],
    ["date", { kind: "date" }, ["2026-01-01", "2026-01-02"], ""],
    ["datetime", { kind: "datetime" }, ["2026-01-01T10:00", "2026-01-02T10:00"], ""],
    ["boolean", { kind: "boolean" }, [true, true], false],
  ] as [string, Partial<Field>, unknown[], unknown][])("%s list: Add appends an empty value, Remove drops a row", async (_name, over, start, empty) => {
    const user = userEvent.setup();
    mount([field({ multiple: true, ...over })], { defaults: { f: start } });
    await user.click(screen.getByRole("button", { name: "Add Field" }));
    expect(values().f, "added").toEqual([...start, empty]);
    await user.click(screen.getByRole("button", { name: "Remove Field 1" }));
    expect(values().f, "the first removed").toEqual([start[1], empty]);
  });

  it("language text: Remove drops a row", async () => {
    const user = userEvent.setup();
    const rows = [
      { "@value": "Dune", "@language": "en" },
      { "@value": "Dune", "@language": "fr" },
    ];
    mount([field({ kind: "langText", multiple: true })], { defaults: { f: rows } });
    await user.click(screen.getByRole("button", { name: "Remove Field 1" }));
    expect(values().f, "the first row removed").toEqual([rows[1]]);
  });

  it("a choice list: one checkbox per choice", async () => {
    const user = userEvent.setup();
    mount([field({ kind: "choice", multiple: true, choices: ["a", "b", "c"] })], { defaults: { f: ["a"] } });
    const boxes = within(screen.getByTestId("rp-field-f")).getAllByRole("checkbox");
    expect(boxes, "one per choice").toHaveLength(3);
    await user.click(boxes[2] as HTMLElement);
    await user.click(boxes[0] as HTMLElement);
    expect(values().f, "toggled").toEqual(["c"]);
  });

  it("language text: rows of text and language", async () => {
    const user = userEvent.setup();
    mount([field({ kind: "langText", multiple: true, title: "Titles" })], {
      defaults: { f: [{ "@value": "Dune", "@language": "en" }] },
    });
    const group = screen.getByTestId("rp-field-f");
    expect(within(group).getAllByRole("textbox"), "a text and a language").toHaveLength(2);
    expect(within(group).getAllByRole("textbox")[1]?.getAttribute("pattern"), "the language form").toBe(
      "^[a-zA-Z]{2,3}(-[a-zA-Z0-9]+)*$",
    );
    await user.click(screen.getByRole("button", { name: /add/i }));
    const boxes = within(group).getAllByRole("textbox");
    await user.type(boxes[2] as HTMLElement, "Dune");
    await user.type(boxes[3] as HTMLElement, "fr");
    expect(values().f, "the second row").toEqual([
      { "@value": "Dune", "@language": "en" },
      { "@value": "Dune", "@language": "fr" },
    ]);
  });
});

describe("the application's own field", () => {
  // TC-2.2-2
  it("renders by key before editor, and the default for the others", () => {
    const renderers: Renderers = {
      byKey: { label: () => <p data-testid="by-key">own</p> },
      byEditor: { textArea: () => <p data-testid="by-editor">editor</p> },
    };
    mount([field({ key: "label", editor: "textArea" }), field({ key: "other", title: "Other", editor: "textArea" })], {
      renderers,
    });
    expect(screen.getAllByTestId("by-key"), "the key's renderer").toHaveLength(1);
    expect(screen.getAllByTestId("by-editor"), "the editor's, for the other field only").toHaveLength(1);
    expect(screen.queryByTestId("rp-field-label"), "no default for the key").toBeNull();
  });

  // TC-2.2-3
  it.each([
    ["an editor makes it editable", { readOnly: true, editor: "textArea" }, false, "TEXTAREA"],
    ["no editor leaves it disabled", { readOnly: true }, true, "INPUT"],
  ] as [string, Partial<Field>, boolean, string][])("a read-only field: %s", (_name, over, disabled, tag) => {
    mount([field(over)]);
    const input = screen.getByTestId("rp-field-f") as HTMLInputElement;
    expect(input.tagName, "the element").toBe(tag);
    expect(input.disabled, "disabled").toBe(disabled);
  });

  it("hands a renderer the field, its name and whether it is disabled", () => {
    const seen: unknown[] = [];
    const renderers: Renderers = {
      byEditor: {
        textArea: (p) => {
          seen.push([p.field.key, p.name, p.disabled]);
          return null;
        },
      },
    };
    mount([field({ readOnly: true, editor: "textArea" })], { renderers });
    expect(seen[0], "key, name, disabled").toEqual(["f", "f", false]);
  });

  // TC-2.2-5
  it("an unknown editor gives the datatype's default and one warning", () => {
    mount([field({ editor: "bogus" })]);
    expect(screen.getByTestId("rp-field-f").getAttribute("type"), "the default").toBe("text");
    const ours = warn.mock.calls.filter((call: unknown[]) => String(call[0]).includes("bogus"));
    expect(ours, "one warning naming the editor").toHaveLength(1);
  });
});

describe("a reference with a registered target", () => {
  // TC-2.2-4
  it("searches by label, lists the items and picks the id", async () => {
    const user = userEvent.setup();
    const service = mount([field({ kind: "reference", target: "Book", title: "Sequel" })], {
      handlers: {
        "/libraries/t1/books": () =>
          Response.json({ items: [{ id: "http://svc.test/books/b2", label: "Dune" }, { id: "http://svc.test/books/b3", label: "Dubliners" }] }),
      },
    });
    await user.type(screen.getByLabelText("Sequel"), "Du");
    const pick = await screen.findByRole("button", { name: "Dune" });
    const last = service.seen.filter((r) => new URL(r.url).pathname === "/libraries/t1/books").at(-1) as Request;
    const query = new URL(last.url).searchParams;
    expect(query.get("label~"), "the text").toBe("Du");
    expect(query.get("limit"), "the first ten").toBe("10");
    expect(screen.getByRole("button", { name: "Dubliners" }), "every item, by label").toBeDefined();
    await user.click(pick);
    await waitFor(() => expect(values().f, "the id").toBe("http://svc.test/books/b2"));
  });

  // #1016: one request after a pause in typing; the suggestions stay while the next request is pending
  it("typing five letters quickly sends one request and the list stays filled meanwhile", async () => {
    vi.useFakeTimers({ shouldAdvanceTime: true });
    try {
      const user = userEvent.setup({ advanceTimers: vi.advanceTimersByTime, delay: 20 });
      let release: () => void = () => undefined;
      const gate = new Promise<void>((done) => {
        release = done;
      });
      const pause = 300 + 50; // the picker's pause (300 ms), a little over
      const service = mount([field({ kind: "reference", target: "Book", title: "Sequel" })], {
        handlers: {
          "/libraries/t1/books": (async (request: Request) => {
            const term = new URL(request.url).searchParams.get("label~");
            if (term === "Dunes!") await gate;
            return Response.json({ items: [{ id: "http://svc.test/books/b2", label: term }] });
          }) as unknown as Handler,
        },
      });
      const listed = () => service.seen.filter((r) => new URL(r.url).pathname === "/libraries/t1/books");
      const termOf = (request: Request) => new URL(request.url).searchParams.get("label~");
      await user.type(screen.getByLabelText("Sequel"), "Dunes");
      expect(listed(), "no request while typing").toHaveLength(0);
      await vi.advanceTimersByTimeAsync(pause);
      await screen.findByRole("button", { name: "Dunes" });
      expect(listed().map(termOf), "one request, for the full term").toEqual(["Dunes"]);
      await user.type(screen.getByLabelText("Sequel"), "!");
      await vi.advanceTimersByTimeAsync(pause);
      try {
        await waitFor(() => expect(listed().map(termOf), "the next request is pending").toEqual(["Dunes", "Dunes!"]));
        expect(screen.getByRole("button", { name: "Dunes" }), "the old suggestions stay while pending").toBeDefined();
      } finally {
        release();
      }
      await screen.findByRole("button", { name: "Dunes!" });
    } finally {
      vi.useRealTimers();
    }
  });

  // DD-6: the chip of a value that was not picked here shows its id; a pick shows its label
  it("several: a chip shows the id until a pick, each pick adds a chip with its label, Remove drops it", async () => {
    const user = userEvent.setup();
    mount([field({ kind: "reference", target: "Book", title: "Sequels", multiple: true })], {
      defaults: { f: ["http://svc.test/books/b1"] },
      handlers: {
        "/libraries/t1/books": () => Response.json({ items: [{ id: "http://svc.test/books/b2", label: "Dune" }] }),
      },
    });
    expect(screen.getByText("http://svc.test/books/b1"), "the id, no label read yet").toBeDefined();
    await user.type(screen.getByLabelText("Search Sequels"), "Du");
    await user.click(await screen.findByRole("button", { name: "Dune" }));
    await waitFor(() => expect(values().f, "both ids").toEqual(["http://svc.test/books/b1", "http://svc.test/books/b2"]));
    expect(screen.getByRole("button", { name: "Remove Dune" }), "the picked chip shows its label").toBeDefined();
    await user.click(screen.getByRole("button", { name: "Remove http://svc.test/books/b1" }));
    expect(values().f, "the first chip removed").toEqual(["http://svc.test/books/b2"]);
  });
});

describe("a field that is not edited here", () => {
  // TC-2.2-1: part and other give no input; a text field, the negative, does
  it.each([
    ["part", "part", 0],
    ["other", "other", 0],
    ["text", "text", 1],
  ] as [string, Partial<Field>["kind"], number][])("%s: %i input", (_name, kind, count) => {
    mount([field({ kind })]);
    expect(screen.queryAllByTestId("rp-field-f"), "the field's inputs").toHaveLength(count);
  });
});
