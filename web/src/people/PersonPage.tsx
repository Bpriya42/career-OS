import { Placeholder } from "../pages/Placeholder";

export function PersonPage({ id }: { id: number }) {
  return <Placeholder title={`Person ${id}`} />;
}
