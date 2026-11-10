import type { JobDetail } from "@shared/types";
import { accessTile } from "./logic";
import { TileBox } from "./TileBox";

export function AccessTile({ detail }: { detail: JobDetail }) {
  return <TileBox id="access" tile={accessTile(detail)} />;
}
