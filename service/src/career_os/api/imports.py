"""Contact imports (TP §4.8). Contract stubs: 501 until WP C6.

The two multipart endpoints read `request.form()` in C6 (python-multipart is not a dependency yet), so the
stubs declare no body here.
"""

from fastapi import APIRouter, Request

from career_os.api.contacts import not_implemented
from career_os.domain.contracts.people import (
    CsvCommit,
    CsvCommitOut,
    CsvPreview,
    LinksImportBody,
    LinksImportOut,
)
from career_os.domain.contracts.tasks import TaskOut

router = APIRouter(tags=["imports"])


@router.post("/contacts/import/connections", status_code=202, response_model=TaskOut)
def import_connections(request: Request) -> TaskOut:
    raise not_implemented()


@router.post("/contacts/import/csv/preview", response_model=CsvPreview)
def csv_preview(request: Request) -> CsvPreview:
    raise not_implemented()


@router.post("/contacts/import/csv/commit", response_model=CsvCommitOut)
def csv_commit(body: CsvCommit, request: Request) -> CsvCommitOut:
    raise not_implemented()


@router.post("/contacts/import/links", response_model=LinksImportOut)
def import_links(body: LinksImportBody, request: Request) -> LinksImportOut:
    raise not_implemented()
