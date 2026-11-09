import type { JobStep } from "@shared/routes";
import { Placeholder } from "../../pages/Placeholder";

export function JobPage({ id, step }: { id: number; step: JobStep }) {
  return <Placeholder title={`Job ${id} · ${step}`} />;
}
