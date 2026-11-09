import type { JobsTab } from "@shared/routes";
import { Placeholder } from "../pages/Placeholder";

export function JobsPage({ tab }: { tab: JobsTab }) {
  return <Placeholder title={`Jobs · ${tab}`} />;
}
