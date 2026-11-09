import { Placeholder } from "../pages/Placeholder";

export function MemoryPage({ path }: { path: string | null }) {
  return <Placeholder title={path === null ? "Memory" : `Memory · ${path}`} />;
}
