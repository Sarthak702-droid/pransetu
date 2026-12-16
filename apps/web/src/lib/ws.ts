"use client";

import { useEffect } from "react";
import { getWsUrl, readSession } from "./api";

export type WsEvent = {
  type: string;
  payload: Record<string, unknown>;
};

export function usePranaSocket(onEvent: (ev: WsEvent) => void) {
  useEffect(() => {
    let ws: WebSocket | null = null;
    let closed = false;
    let timer: ReturnType<typeof setTimeout> | null = null;

    const connect = () => {
      if (closed) return;
      try {
        ws = new WebSocket(getWsUrl());
        ws.onopen = () => ws?.send(JSON.stringify({token: readSession()?.access_token || ""}));
        ws.onmessage = (msg) => {
          try {
            const parsed = JSON.parse(msg.data) as WsEvent;
            onEvent(parsed);
          } catch {
            // ignore malformed frame
          }
        };
        ws.onclose = () => {
          if (!closed) {
            timer = setTimeout(connect, 2500);
          }
        };
      } catch {
        timer = setTimeout(connect, 3000);
      }
    };

    connect();
    return () => {
      closed = true;
      if (timer) clearTimeout(timer);
      ws?.close();
    };
  }, [onEvent]);
}
