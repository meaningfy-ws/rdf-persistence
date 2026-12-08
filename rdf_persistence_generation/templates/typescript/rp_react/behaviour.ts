import { useQuery } from "@tanstack/react-query";

import type { ServedWorkflows } from "../rp_service";
import { useLayer } from "./layer";
import { readShapes } from "./shapes";
import type { ClassForm } from "./shapes";
import { toStatus } from "./common";
import type { Status } from "./common";

// The behaviour files (react-layer D-4): the service's three public files, read once for the whole app.

const NO_FORMS = new Map<string, ClassForm>();
const NO_WORKFLOWS: ServedWorkflows = {};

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
  return {
    source: [turtle, context, workflows].join("\u0000"),
    forms: readShapes(turtle, JSON.parse(context), keys),
    workflows: JSON.parse(workflows) as ServedWorkflows,
  };
}

type Loaded = Awaited<ReturnType<typeof loadBehaviour>>;

// A read again (a write on the class never touches this key; the live refresh leaves it out) that finds the same files keeps the parsed objects:
// an open form's fields hang on them, and new ones would reset what the user typed.
function keepWhenSame(old: unknown, next: unknown): unknown {
  const before = old as Loaded | undefined;
  const after = next as Loaded;
  return before !== undefined && before.source === after.source ? before : after;
}

export interface Behaviour {
  status: Status;
  forms: Map<string, ClassForm>;
  workflows: ServedWorkflows;
  error?: Error;
}

/** The service's shapes and workflows, read once for the whole app. */
export function useBehaviour(): Behaviour {
  const { baseUrl, keys } = useLayer();
  const query = useQuery({
    queryKey: ["rp", "behaviour"],
    queryFn: () => loadBehaviour(baseUrl, keys),
    staleTime: Infinity,
    structuralSharing: keepWhenSame,
  });
  const behaviour: Behaviour = {
    status: toStatus(query.status),
    forms: query.data?.forms ?? NO_FORMS,
    workflows: query.data?.workflows ?? NO_WORKFLOWS,
  };
  if (query.error) behaviour.error = query.error;
  return behaviour;
}
