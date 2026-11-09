# 0025 — Bridge runtime and managed data root

**Status:** Accepted
**Date:** 2026-11-05

> Text from `docs/plans/product_technical_plan.md` §2.6.

**Decision.** Package `service/src/career_os/bridge/`:

| Module | Responsibility |
|---|---|
| `runner.py` | The only place that starts `node`. `run(script, args, *, timeout_s, stdin=None) -> BridgeResult`. |
| `env.py` | Builds the child environment from an allowlist. |
| `scripts.py` | Allowlist of scripts and argument builders (§4.20.2). |
| `writers.py` | Writes `portals.yml`, `config/profile.yml`, `data/applications.md`, `imports/*` from SQLite. |
| `readers.py` | Parses `scan-history.tsv`, `pipeline.md` `## Pending`, `portal-health.tsv`, `scan-runs.tsv`, receipts and script JSON. |
| `ingest.py` | Turns parsed rows into `scan_results`, `companies.health`, `company_suggestions`, contacts (Connections). |
| `paths.py` | `RootPaths` for `data/career-ops-root/`. |

```python
@dataclass(frozen=True)
class BridgeResult:
    script: str
    args: list[str]
    exit_code: int            # -1 = timed out (process tree killed)
    stdout: str               # full stdout (scripts print JSON here)
    stderr_tail: str          # last 8 KB, already redacted
    duration_ms: int

    @property
    def ok(self) -> bool: return self.exit_code == 0
```

Child environment (`env.py`), built from scratch, never `os.environ.copy()`:

```python
PASS_THROUGH = ("PATH", "SYSTEMROOT", "WINDIR", "COMSPEC", "PATHEXT", "TEMP", "TMP",
                "USERPROFILE", "HOME", "APPDATA", "LOCALAPPDATA", "PLAYWRIGHT_BROWSERS_PATH")


def child_env(root: Path) -> dict[str, str]:
    env = {k: os.environ[k] for k in PASS_THROUGH if k in os.environ}
    env.update({"CAREER_OPS_ROOT": str(root), "NO_COLOR": "1", "FORCE_COLOR": "0"})
    return env  # no API keys, no SERVICE_TOKEN, ever
```

Process control (`runner.py`): `subprocess.Popen([node, script_path, *args], cwd=root, env=child_env(root), stdin=PIPE if stdin else DEVNULL, stdout=PIPE, stderr=PIPE, creationflags=CREATE_NO_WINDOW on Windows)`; `communicate(timeout=timeout_s)`; on timeout `taskkill /T /F /PID <pid>` (Windows) or `os.killpg` (POSIX), then `exit_code=-1`. `node` resolves through `shutil.which("node")`; missing → `BridgeUnavailable("Node.js 22 is not installed …")` → API 503.

Managed data root `data/career-ops-root/`:

```
data/career-ops-root/
  portals.yml              written before every run (JSON-as-YAML, §4.20.3)
  config/profile.yml       written before every run
  data/applications.md     written before runs that read the tracker (linkedin-join, linkedin-import)
  data/scan-history.tsv    career-ops ledger: never edited by career-OS
  data/pipeline.md         career-ops inbox: read, never edited
  data/portal-health.tsv   career-ops ledger: read only
  data/scan-runs.tsv       career-ops ledger: read only
  data/blacklist.md        empty file created once (scan.mjs reads it)
  imports/Connections-<sha12>.csv   uploaded exports
  tmp/                     per-run input files (discover-ats --in, alerts)
```

Verified career-ops facts the bridge relies on (commit `35b7c53`):
- Data root: `CAREER_OPS_ROOT` (or `CAREER_OPS_DATA_DIR`) wins over every other source (`path-resolver.mjs getCareerOpsRoot`). Per-file overrides: `CAREER_OPS_PORTALS`, `CAREER_OPS_SCAN_HISTORY`, `CAREER_OPS_PIPELINE` (not used).
- `scan.mjs` calls `dotenv.config({ path: <DATA_ROOT>/.env })`. **The bridge never writes `.env` there**, and `test_bridge_env.py` asserts the file does not exist after every bridge test.
- `scan.mjs --json` redirects `console.log` to stderr and prints exactly one JSON line on stdout (§4.20.4). Exit codes: `0` ok, `2` at least one board failed (receipt valid), `1` fatal.
- `scan.mjs` writes `.manifesto-noted` in the cwd only when stdout is a TTY; never in the bridge.
- `discover-ats.mjs` writes nothing without `--write`; **the bridge never passes `--write`**.
