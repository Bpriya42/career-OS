import type { Job } from "@shared/types";
import { actionTile } from "./logic";
import { TileBox } from "./TileBox";

export function ActionTile({ job }: { job: Job }) {
  return <TileBox id="action" tile={actionTile(job)} />;
}
