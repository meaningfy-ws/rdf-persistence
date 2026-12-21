"use client";
import type { Client } from "openapi-fetch";
import { useCallback, useMemo, useRef } from "react";
import type { ReactNode } from "react";

import { ApiError } from "../rp_client";
import type { JsonMedia } from "../rp_client";
import { useBehaviour } from "./behaviour";
import type { Renderers } from "./fields";
import { LayerContext, byTemplate } from "./layer";
import type { Layer } from "./layer";
import type { Resources } from "./routes";

// The provider (react-layer D-4): the app's typed client, the registry of served classes, and what the hooks
// below it need. The layer sets no `retry`: the app's QueryClient decides.

export interface RpLayerProps<P extends object = object> {
  client: Client<P, JsonMedia>;
  resources: Resources;
  params: Record<string, string>;
  baseUrl: string;
  token: () => string | undefined;
  /** The path template of the tenant's event stream, such as `"/libraries/{t}/rp-events"`; none, no live refresh. */
  events?: string;
  /** The application's own renderers: by field key, by editor name, and by viewer name. */
  renderers?: Renderers;
  /** The key of a property whose IRI two context terms share: `{ "<class>.<path IRI>": "<term>" }`. */
  keys?: Record<string, string>;
  onUnauthorised?: () => void;
  children?: ReactNode;
}

const NO_KEYS: Record<string, string> = {};

/** The value last given that `same` as the one now given: an inline object keeps its identity while its content stands. */
function useStable<T>(value: T, same: (a: T, b: T) => boolean): T {
  const kept = useRef(value);
  if (kept.current !== value && !same(kept.current, value)) kept.current = value;
  return kept.current;
}

const sameEntries = (a: object | undefined, b: object | undefined): boolean => {
  if (a === b) return true;
  if (a === undefined || b === undefined) return false;
  const left = Object.entries(a);
  return left.length === Object.keys(b).length && left.every(([name, member]) => Object.hasOwn(b, name) && (b as Record<string, unknown>)[name] === member);
};

const sameRenderers = (a: Renderers | undefined, b: Renderers | undefined): boolean =>
  a === b ||
  (a !== undefined &&
    b !== undefined &&
    sameEntries(a.byKey, b.byKey) &&
    sameEntries(a.byEditor, b.byEditor) &&
    sameEntries(a.byViewer, b.byViewer));

function ModelNotice() {
  return useBehaviour().status === "error" ? <p role="alert">The service&apos;s model could not be read.</p> : null;
}

export function RpLayerProvider<P extends object>(props: RpLayerProps<P>) {
  const { resources, baseUrl, token, events, onUnauthorised, children } = props;
  // Inline objects of the application, new on each render, keep one identity while their content stands.
  const params = useStable(props.params, sameEntries);
  const renderers = useStable(props.renderers, sameRenderers);
  const keys = useStable(props.keys ?? NO_KEYS, sameEntries);
  const client = useMemo(() => byTemplate(props.client), [props.client]);
  const notified = useRef(false);
  const guard = useCallback(
    async <T,>(run: () => Promise<T>): Promise<T> => {
      try {
        const value = await run();
        notified.current = false;
        return value;
      } catch (error) {
        if (error instanceof ApiError && error.status === 401 && !notified.current) {
          notified.current = true;
          onUnauthorised?.();
        }
        throw error;
      }
    },
    [onUnauthorised],
  );
  const layer = useMemo<Layer>(
    () => ({ client, app: props.client as unknown as Client<object, JsonMedia>, resources, params, baseUrl, token, events, renderers, keys, guard }),
    [client, props.client, resources, params, baseUrl, token, events, renderers, keys, guard],
  );
  return (
    <LayerContext.Provider value={layer}>
      <ModelNotice />
      {children}
    </LayerContext.Provider>
  );
}
