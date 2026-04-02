from fastapi import APIRouter, Depends, HTTPException, status
from sqlmodel import Session

from app.db.session import get_session
from app.schemas.canonical_match import CanonicalMatch, MatchArtifact
from app.schemas.ingestion import ManualIngestResult
from app.services.analytics.build_match_artifact import build_and_save_match_artifact
from app.services.ingestion.manual_ingest import ingest_finished_match

router = APIRouter(prefix="/api/admin", tags=["admin"])


@router.post(
    "/ingest/manual",
    response_model=ManualIngestResult,
    status_code=status.HTTP_201_CREATED,
)
def ingest_manual_match(
    canonical_match: CanonicalMatch,
    session: Session = Depends(get_session),
) -> ManualIngestResult:
    try:
        return ingest_finished_match(session, canonical_match)
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc


@router.post("/artifact/{match_id}", response_model=MatchArtifact)
def build_match_artifact(
    match_id: str,
    session: Session = Depends(get_session),
) -> MatchArtifact:
    try:
        return build_and_save_match_artifact(session, match_id)
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)) from exc
