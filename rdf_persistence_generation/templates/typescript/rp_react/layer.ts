import type { Client } from "openapi-fetch";
import { createContext, useContext } from "react";

import type { JsonMedia } from "../rp_client";
import type { Renderers } from "./fields";
import type { Resources } from "./routes";

// The layer's context (react-layer D-4): what the provider holds for every hook and component below it, the
// app's typed client seen by path template, and the readers of the context.

export interface Outcome {
  data?: unknown;
  error?: unknown;
  response: Response;
}

export interface Call {
  params?: { query?: Record<string, unknown> };
  body?: unknown;
  headers?: Record<string, string>;
  /** Reads the answer as a blob (a file), not as JSON. */
  parseAs?: "blob";
}

/** What the layer needs of the app's client: the four verbs, by path template. */
export interface RpClient {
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
export function byTemplate<P extends object>(client: Client<P, JsonMedia>): RpClient {
  const verb = (name: Verb) => (path: string, init?: Call) =>
    (client[name] as unknown as (path: string, init?: Call) => Promise<Outcome>)(path, init);
  return { GET: verb("GET"), POST: verb("POST"), PUT: verb("PUT"), DELETE: verb("DELETE") };
}

export interface Layer {
  client: RpClient;
  /** The app's own typed client, as given to the provider. */
  app: Client<object, JsonMedia>;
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

export const LayerContext = createContext<Layer | undefined>(undefined);

export function useLayer(): Layer {
  const layer = useContext(LayerContext);
  if (layer === undefined) throw new Error("RpLayerProvider is missing above this hook");
  return layer;
}

/** The app's typed client; its paths were checked where the app built the client (`createRpClient<paths>`). */
export function useRpClient<P extends object>(): Client<P, JsonMedia> {
  return useLayer().app as unknown as Client<P, JsonMedia>;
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
