from fastapi import APIRouter, Depends, HTTPException, status
from sqlmodel import Session

from app.db.session import get_session
from app.schemas.canonical_match import MatchArtifact
from app.services.analytics.build_match_artifact import build_and_save_match_artifact, load_saved_match_artifact

router = APIRouter(prefix="/api/debug", tags=["debug"])


@router.get("/artifact/{match_id}", response_model=MatchArtifact)
def get_match_artifact(
    match_id: str,
    session: Session = Depends(get_session),
) -> MatchArtifact:
    try:
        return load_saved_match_artifact(match_id)
    except FileNotFoundError:
        try:
            return build_and_save_match_artifact(session, match_id)
        except ValueError as exc:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)) from exc
