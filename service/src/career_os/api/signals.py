"""POST /signals/copy: records the F:copied feedback signal (TP §4.2, ADR-0032)."""

from fastapi import APIRouter, HTTPException, Request, Response

from career_os.db.repos.platform import PlatformRepo
from career_os.domain.contracts.platform import CopySignal
from career_os.obs import feedback

router = APIRouter(tags=["signals"])


@router.post("/signals/copy", status_code=204)
def copy_signal(body: CopySignal, request: Request) -> Response:
    repo = request.app.state.repo
    target = PlatformRepo(repo).copy_target(body.targetType, body.targetId)
    if target is None:
        raise HTTPException(404, "Draft not found")
    draft, llm_call_id = target
    feedback.record(
        repo,
        "copied",
        llm_call_id=llm_call_id,
        subject_type=body.targetType,
        subject_id=body.targetId,
        before=draft,
        after=body.text,
    )
    return Response(status_code=204)
