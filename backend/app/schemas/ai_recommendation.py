from typing import Literal, Self

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

from app.models.enums import Occasion, Season
from app.schemas.ai_explanation import OutfitExplanation
from app.schemas.recommendation import RecommendationRequest, RecommendationResponse


class AIRecommendationRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    prompt: str = Field(min_length=1, max_length=1000)
    season: Season
    limit: int = Field(default=3, ge=1, le=10, strict=True)

    @field_validator("prompt", mode="before")
    @classmethod
    def trim_prompt(cls, value: object) -> object:
        return value.strip() if isinstance(value, str) else value


class AIRequestInterpretation(BaseModel):
    model_config = ConfigDict(extra="forbid", revalidate_instances="always")

    occasion: Occasion
    formality_min: int = Field(ge=1, le=5, strict=True)
    formality_max: int = Field(ge=1, le=5, strict=True)
    summary: str = Field(min_length=1, max_length=300)

    @field_validator("summary")
    @classmethod
    def meaningful_summary(cls, value: str) -> str:
        if not value.strip():
            raise ValueError("summary must not be blank")
        return value.strip()

    @model_validator(mode="after")
    def ordered_formality_range(self) -> Self:
        if self.formality_min > self.formality_max:
            raise ValueError("formality_min must be less than or equal to formality_max")
        return self


class AIRecommendationResponse(BaseModel):
    interpretation: AIRequestInterpretation
    context: RecommendationRequest
    result: RecommendationResponse
    explanation_status: Literal["available", "unavailable", "not_applicable"] = "unavailable"
    explanations: list[OutfitExplanation] = Field(default_factory=list)
