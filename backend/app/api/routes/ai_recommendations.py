from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.core.config import Settings, get_settings
from app.db.session import get_db
from app.schemas.ai_recommendation import AIRecommendationRequest, AIRecommendationResponse
from app.schemas.recommendation import RecommendationRequest
from app.services import ai_interpreter, recommendations

router = APIRouter(prefix="/ai/recommendations", tags=["ai recommendations"])


@router.post("", response_model=AIRecommendationResponse)
def create_ai_recommendations(
    request: AIRecommendationRequest,
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> AIRecommendationResponse:
    try:
        interpretation = ai_interpreter.interpret_request(request.prompt, settings)
    except ai_interpreter.AIInterpretationUnavailable:
        raise HTTPException(status_code=503, detail=ai_interpreter.UNAVAILABLE_MESSAGE) from None
    context = RecommendationRequest(
        occasion=interpretation.occasion,
        formality_min=interpretation.formality_min,
        formality_max=interpretation.formality_max,
        season=request.season,
        limit=request.limit,
    )
    return AIRecommendationResponse(
        interpretation=interpretation,
        context=context,
        result=recommendations.recommend_outfits(db, context),
    )
