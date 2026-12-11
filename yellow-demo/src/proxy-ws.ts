// Patch the global WebSocket BEFORE @yellow-org/sdk dials.
//
// Why: this VM only reaches the internet through an egress proxy
// (HTTPS_PROXY, MITM CA at /etc/ssl/certs/hatch-egress-ca.pem).
// Node's built-in WebSocket does not use that proxy, so the SDK's
// default dialer fails. The `ws` client below dials through the proxy
// with the egress CA trusted. The SDK only uses `new WebSocket(url)`,
// onopen/onerror/onclose/onmessage, send/close and readyState, all of
// which the `ws` class provides. Import this module first, before any
// SDK call (the SDK resolves `WebSocket` at dial time, not import time).
import WebSocket from 'ws';
import { HttpsProxyAgent } from 'https-proxy-agent';
import fs from 'node:fs';

const proxyUrl = process.env.HTTPS_PROXY || process.env.https_proxy || '';
const caPath = process.env.HATCH_EGRESS_CA || '/etc/ssl/certs/hatch-egress-ca.pem';

let agent: HttpsProxyAgent<string> | undefined;
if (proxyUrl) {
  const opts: Record<string, unknown> = {};
  try {
    opts.ca = fs.readFileSync(caPath);
  } catch {
    // Fall back to Node's default trust store.
  }
  agent = new HttpsProxyAgent(proxyUrl, opts);
}

export class ProxiedWebSocket extends (WebSocket as unknown as typeof WebSocket) {
  constructor(url: string | URL, protocols?: string | string[]) {
    super(url as string, protocols, agent ? { agent } : undefined);
  }
}

(globalThis as unknown as { WebSocket: unknown }).WebSocket = ProxiedWebSocket;
