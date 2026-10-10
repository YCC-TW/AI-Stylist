from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.db.session import get_db
from app.schemas.recommendation import RecommendationRequest, RecommendationResponse
from app.services.recommendations import recommend_outfits

router = APIRouter(prefix="/recommendations", tags=["recommendations"])


@router.post("", response_model=RecommendationResponse)
def create_recommendations(
    context: RecommendationRequest, db: Session = Depends(get_db),
) -> RecommendationResponse:
    return recommend_outfits(db, context)
