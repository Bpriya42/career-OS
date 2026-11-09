"""Artifacts (plan §9.4): the current (or a given) version of a job's kit, tex, pdf or scorecard, read-only.

Without `?version=` the response is always the current version (the highest one); `Cache-Control: no-store`
keeps the board from showing or downloading an older copy after an edit or a regeneration (FR-13).
"""

from typing import Literal

from fastapi import APIRouter, HTTPException, Request
from fastapi.responses import FileResponse

from career_os.api.errors import ApiError
from career_os.api.truth import ensure_current_lines
from career_os.db.repos.truth import TruthRepo

router = APIRouter(tags=["artifacts"])

MEDIA = {
    "kit": "text/markdown; charset=utf-8",
    "tex": "text/x-tex; charset=utf-8",
    "pdf": "application/pdf",
    "scorecard": "text/markdown; charset=utf-8",
}


@router.get(
    "/jobs/{job_id}/artifacts/{kind}",
    response_class=FileResponse,
    responses={404: {"description": "no such job or artifact"}},
)
def get_artifact(
    job_id: int, kind: Literal["kit", "tex", "pdf", "scorecard"], request: Request, version: int | None = None
) -> FileResponse:
    repo, cfg = request.app.state.repo, request.app.state.cfg
    if repo.get_job(job_id) is None:
        raise HTTPException(404, "job not found")
    if kind == "pdf" and version is None:  # PRE-4: blocked while a line has no source
        ensure_current_lines(request, job_id)
        red = TruthRepo(repo).unresolved_red_count(job_id)
        if red:
            lines = "1 line has" if red == 1 else f"{red} lines have"
            raise ApiError(
                409,
                f"Download is blocked: {lines} no source in your Master Resume or lane files.",
                "truth_blocked",
            )
    rows = [a for a in repo.artifact_paths(job_id) if a["kind"] == kind]
    if version is not None:
        rows = [a for a in rows if a["version"] == version]
    if not rows:
        raise HTTPException(404, f"no {kind} for this job yet")
    path = (cfg.data_dir / rows[-1]["path"]).resolve()
    if cfg.data_dir.resolve() not in path.parents or not path.is_file():
        raise HTTPException(404, f"{kind} file is missing")
    return FileResponse(
        path, media_type=MEDIA[kind], filename=path.name, headers={"Cache-Control": "no-store"}
    )
