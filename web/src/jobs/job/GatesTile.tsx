import type { Job } from "@shared/types";
import { eligibilityTile } from "./logic";
import { TileBox } from "./TileBox";

export function GatesTile({ job }: { job: Job }) {
  return <TileBox id="eligibility" tile={eligibilityTile(job)} />;
}
