// Options page: port + token, and a connection test against /health (plan §12.1, §0.4 step 8).
import { useEffect, useState } from "react";
import { createRoot } from "react-dom/client";
import { callService } from "../messages";
import type { Health, Meta } from "../types";
import "../ui.css";
import { Models } from "./Models";

function Options() {
  const [port, setPort] = useState("4317");
  const [token, setToken] = useState("");
  const [saved, setSaved] = useState(false);
  const [result, setResult] = useState<{ ok: boolean; lines: string[] } | null>(null);
  const [connected, setConnected] = useState(false);

  useEffect(() => {
    chrome.storage.local.get(["port", "token"]).then((s) => {
      if (s.port) setPort(String(s.port));
      if (s.token) setToken(String(s.token));
      if (s.token) callService({ path: "/meta" }).then((r) => setConnected(r.ok));
    });
  }, []);

  const save = async () => {
    await chrome.storage.local.set({ port: Number(port) || 4317, token: token.trim() });
    setSaved(true);
    setTimeout(() => setSaved(false), 1500);
  };

  const test = async () => {
    await save();
    setResult(null);
    const health = await callService<Health>({ path: "/health" });
    if (!health.ok) return setResult({ ok: false, lines: [health.error] });
    const h = health.data;
    const lines = [
      `Profile: ${h.profile}`,
      `LaTeX: ${h.latex}`,
      `Anthropic key: ${h.apiKey ? "set" : "not set"}`,
      `OpenAI key: ${h.openaiKey ? "set" : "not set"}`,
    ];
    const auth = await callService<Meta>({ path: "/meta" });
    lines.unshift(auth.ok ? "Connected. Token accepted." : `Service is running, but: ${auth.error}`);
    setResult({ ok: auth.ok, lines });
    setConnected(auth.ok);
  };

  return (
    <main className="page narrow">
      <h1>career-OS settings</h1>
      <label>
        Port (service on 127.0.0.1)
        <input value={port} inputMode="numeric" onChange={(e) => setPort(e.target.value)} />
      </label>
      <label>
        Token (from <code>data/token.txt</code>)
        <input type="password" value={token} onChange={(e) => setToken(e.target.value)} autoComplete="off" />
      </label>
      <div className="row">
        <button onClick={save}>{saved ? "Saved" : "Save"}</button>
        <button className="primary" onClick={test}>
          Test connection
        </button>
      </div>
      {result && (
        <div className={result.ok ? "notice ok" : "notice error"} role="status">
          {result.lines.map((l) => (
            <div key={l}>{l}</div>
          ))}
        </div>
      )}
      {connected && <Models />}
    </main>
  );
}

createRoot(document.getElementById("root")!).render(<Options />);
