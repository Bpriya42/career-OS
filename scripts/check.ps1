param([switch]$Quick, [switch]$E2E, [switch]$Smoke)
$ErrorActionPreference = "Stop"
$root = Split-Path $PSScriptRoot -Parent
function Step($name, [scriptblock]$cmd) {
  Write-Host "== $name" -ForegroundColor Cyan
  & $cmd
  if ($LASTEXITCODE -ne 0) { Write-Host "FAILED: $name" -ForegroundColor Red; exit 1 }
}
Push-Location "$root/service"
Step "uv sync" { uv sync --locked }
Step "ruff check" { uv run ruff check . }
Step "ruff format" { uv run ruff format --check . }
if ($Quick) { Step "pytest (quick)" { uv run pytest -q -x --ff } } else { Step "pytest" { uv run pytest -q } }
Pop-Location
foreach ($pkg in @("extension", "web")) {
  if (Test-Path "$root/$pkg/package.json") {
    Push-Location "$root/$pkg"
    Step "$pkg npm ci" { npm ci --no-audit --no-fund }
    Step "$pkg typecheck" { npm run typecheck }
    Step "$pkg test" { npm test }
    Step "$pkg build" { npm run build }
    Pop-Location
  }
}
if ($E2E) { Push-Location "$root/web"; Step "e2e" { npm run e2e }; Pop-Location }
if ($Smoke) { Step "smoke self-test" { uv run --project "$root/service" pytest "$root/scripts/smoke" -q -p no:cacheprovider } }
if ($Smoke) { Step "smoke" { uv run --project "$root/service" python "$root/scripts/smoke/run.py" } }
Write-Host "GREEN" -ForegroundColor Green
