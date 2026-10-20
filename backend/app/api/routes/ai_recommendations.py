from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.core.config import Settings, get_settings
from app.db.session import get_db
from app.schemas.ai_recommendation import AIRecommendationRequest, AIRecommendationResponse
from app.schemas.recommendation import RecommendationRequest
from app.services import ai_explainer, ai_interpreter, recommendations, user_profile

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
    result = recommendations.recommend_outfits(db, context)
    response = AIRecommendationResponse(
        interpretation=interpretation,
        context=context,
        result=result,
    )
    if not result.recommendations:
        response.explanation_status = "not_applicable"
        return response
    profile = user_profile.get_profile(db)
    try:
        response.explanations = ai_explainer.explain_outfits(
            request.prompt, context, result, settings,
            preferred_colors=tuple(profile.preferred_colors) if profile else (),
            disliked_colors=tuple(profile.disliked_colors) if profile else (),
        )
        response.explanation_status = "available"
    except ai_explainer.AIExplanationUnavailable:
        # Keep the original Task H result and default unavailable/empty fields.
        pass
    return response
