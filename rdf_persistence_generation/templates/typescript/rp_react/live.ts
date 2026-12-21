"use client";
import { useQueryClient } from "@tanstack/react-query";
import { createParser } from "eventsource-parser";
import { useEffect, useRef, useState } from "react";

import { useEventsTarget } from "./hooks";

// The live refresh (react-layer D-9): the tenant's event stream, read with `fetch` because `EventSource` cannot
// send the token header. Each event invalidates the layer's queries; a failure retries with backoff.

export type LiveStatus = "live" | "connecting" | "offline";

const DEBOUNCE_MS = 250;
const RETRY_MS = 2000;
const MAX_RETRY_MS = 60000;

/**
 * Keeps the layer's data fresh from the provider's `events` path. `connecting` until the stream answers, `live`
 * while it is read, `offline` when it was refused with a 401 or the provider gave no path. A failure retries with a
 * doubling wait (2 s to 60 s); a stream that opens after a failure refreshes the layer once.
 */
export function useLiveRefresh(): LiveStatus {
  const target = useEventsTarget();
  const url = target?.url;
  const queries = useQueryClient();
  const token = useRef(target?.token);
  const [status, setStatus] = useState<LiveStatus>(url === undefined ? "offline" : "connecting");

  useEffect(() => {
    token.current = target?.token;
  });

  useEffect(() => {
    if (url === undefined) {
      setStatus("offline");
      return undefined;
    }
    const controller = new AbortController();
    let retry: ReturnType<typeof setTimeout> | undefined;
    let debounce: ReturnType<typeof setTimeout> | undefined;
    let lastId: string | undefined;
    let delay = RETRY_MS;
    let failedBefore = false;

    const refresh = () => {
      clearTimeout(debounce);
      // The behaviour files are static: an event does not reread them (a failed read would close an open form).
      debounce = setTimeout(
        () => void queries.invalidateQueries({ queryKey: ["rp"], predicate: (query) => query.queryKey[1] !== "behaviour" }),
        DEBOUNCE_MS,
      );
    };

    const failed = () => {
      failedBefore = true;
      setStatus("connecting");
      retry = setTimeout(() => void connect(), delay);
      delay = Math.min(delay * 2, MAX_RETRY_MS);
    };

    async function connect(): Promise<void> {
      setStatus("connecting");
      let got = false;
      try {
        const headers: Record<string, string> = { Accept: "text/event-stream" };
        const bearer = token.current?.();
        if (bearer !== undefined) headers.Authorization = `Bearer ${bearer}`;
        if (lastId !== undefined) headers["Last-Event-ID"] = lastId;
        const response = await fetch(url as string, { headers, signal: controller.signal });
        if (response.status === 401) {
          setStatus("offline");
          return;
        }
        if (!response.ok || response.body === null) throw new Error(`the event stream answered ${response.status}`);
        setStatus("live");
        if (failedBefore) {
          // The events missed while down are not replayed: reread once, sharing the debounce with replayed events.
          failedBefore = false;
          refresh();
        }
        const parser = createParser({
          onEvent: (event) => {
            if (event.id !== undefined) lastId = event.id;
            refresh();
          },
        });
        const reader = response.body.pipeThrough(new TextDecoderStream()).getReader();
        for (;;) {
          const { done, value } = await reader.read();
          if (done) break;
          if (!got) {
            got = true;
            delay = RETRY_MS;
          }
          parser.feed(value);
        }
      } catch {
        if (controller.signal.aborted) return;
      }
      if (controller.signal.aborted) return;
      if (got) void connect();
      else failed();
    }

    void connect();
    return () => {
      controller.abort();
      clearTimeout(retry);
      clearTimeout(debounce);
    };
  }, [url, queries]);

  return status;
}
