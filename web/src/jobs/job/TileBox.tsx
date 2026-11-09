import type { Tile } from "./logic";

/** One decision tile: label, headline, one line of detail. Warning and ink tints come from the tile's tone. */
export function TileBox({ tile, id }: { tile: Tile; id: string }) {
  return (
    <div className={`tile${tile.tone ? ` tile-${tile.tone}` : ""}`} data-testid={`job-tile-${id}`}>
      <div className="lab">{tile.label}</div>
      <b className="tile-head">{tile.headline}</b>
      <div className="xs tile-detail">{tile.detail}</div>
    </div>
  );
}
