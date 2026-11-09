import { useEffect, useState } from "react";
import { errMessage, fetchArtifactText } from "./blob";

/** The application kit (markdown) shown as preformatted text with headings kept as they are. */
export function KitView({ jobId, version }: { jobId: number; version: number | null }) {
  const [text, setText] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    if (version == null) return;
    let live = true;
    setError(null);
    fetchArtifactText(`/jobs/${jobId}/artifacts/kit`)
      .then((t) => live && setText(t))
      .catch((e) => live && setError(errMessage(e)));
    return () => {
      live = false;
    };
  }, [jobId, version]);

  if (version == null) return <p className="muted small">No application kit yet: it is written during generation.</p>;
  if (error) return <div className="error-box" role="alert">{error}</div>;
  return (
    <pre className="job-kit" data-testid="job-kit">
      {text === null ? "Loading…" : text.split("\n").map((line, i) => (
        /^#{1,6}\s/.test(line) ? <strong key={i}>{line + "\n"}</strong> : line + "\n"
      ))}
    </pre>
  );
}
