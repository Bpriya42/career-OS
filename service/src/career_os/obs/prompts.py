"""Prompt registry (TP ADR-0030): PromptSpec, hashing, and the `career-os-prompts lock` command."""

import hashlib
import importlib
import json
import pkgutil
import sys
from dataclasses import dataclass
from importlib.resources import files
from pathlib import Path

LOCK = "registry.lock.json"


@dataclass(frozen=True)
class PromptSpec:
    id: str
    version: str
    module: str
    includes: tuple[str, ...] = ()
    source: str | None = None

    @property
    def hash(self) -> str:
        h = hashlib.sha256()
        for mod in (self.module, *sorted(self.includes)):
            text = (
                Path(importlib.import_module(mod).__file__).read_text(encoding="utf-8").replace("\r\n", "\n")
            )
            h.update(mod.encode() + b"\0" + text.encode() + b"\0")
        return h.hexdigest()[:16]


def all_specs() -> dict[str, PromptSpec]:
    import career_os.prompts as pkg

    out: dict[str, PromptSpec] = {}
    for info in pkgutil.iter_modules(pkg.__path__):
        mod = importlib.import_module(f"career_os.prompts.{info.name}")
        for value in vars(mod).values():
            if isinstance(value, PromptSpec) and value.module == mod.__name__:
                if value.id in out and out[value.id] != value:
                    raise ValueError(f"two prompt specs share the id {value.id}")
                out[value.id] = value
    return out


def read_lock() -> dict[str, dict[str, str]]:
    return json.loads(files("career_os.prompts").joinpath(LOCK).read_text(encoding="utf-8"))


def lock_main() -> None:
    """`career-os-prompts lock`: update lock entries whose version changed; refuse silent text changes."""
    if sys.argv[1:] != ["lock"]:
        print("usage: career-os-prompts lock", file=sys.stderr)
        raise SystemExit(2)
    path = Path(str(files("career_os.prompts").joinpath(LOCK)))
    lock = json.loads(path.read_text(encoding="utf-8")) if path.exists() else {}
    bad = []
    for pid, spec in sorted(all_specs().items()):
        cur = lock.get(pid)
        if cur and cur["version"] == spec.version and cur["hash"] != spec.hash:
            bad.append(
                f"{pid}: text changed but PROMPT version is still {spec.version}; bump it in {spec.module}"
            )
        elif not cur or cur["version"] != spec.version:
            lock[pid] = {"version": spec.version, "hash": spec.hash}
    if bad:
        print("\n".join(bad), file=sys.stderr)
        raise SystemExit(1)
    path.write_text(json.dumps(dict(sorted(lock.items())), indent=2) + "\n", encoding="utf-8", newline="\n")
