import type { Job } from "@shared/types";
import { capabilityTile } from "./logic";
import { TileBox } from "./TileBox";

export function CapabilityTile({ job }: { job: Job }) {
  return <TileBox id="capability" tile={capabilityTile(job)} />;
}
