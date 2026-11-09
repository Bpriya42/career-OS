import type { Job } from "@shared/types";
import { preferenceTile } from "./logic";
import { TileBox } from "./TileBox";

export function PreferenceTile({ job }: { job: Job }) {
  return <TileBox id="preference" tile={preferenceTile(job)} />;
}
