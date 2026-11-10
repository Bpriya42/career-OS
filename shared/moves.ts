// Board move rules (moved from extension/src/board/moves.ts). Allowed moves come from /meta; the service re-checks every one.
import type { Column, Meta } from "./types";

export const canDrop = (meta: Pick<Meta, "transitions">, from: Column, to: Column) =>
  from !== to && meta.transitions[from].includes(to);
