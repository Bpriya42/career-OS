// Shared e2e helpers. Never hard-code a port: pages use the config's baseURL, API calls use apiBase().
export const apiBase = (): string => `http://127.0.0.1:${process.env.E2E_PORT}`;
