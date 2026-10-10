from typing import Literal, Self

from pydantic import BaseModel, ConfigDict, Field, computed_field, model_validator

from app.models.enums import Occasion, Season
from app.schemas.clothing_item import ClothingItemRead

OutfitType = Literal["separates", "dress"]


class RecommendationRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    occasion: Occasion
    season: Season
    formality_min: int = Field(ge=1, le=5, strict=True)
    formality_max: int = Field(ge=1, le=5, strict=True)
    limit: int = Field(default=3, ge=1, le=10, strict=True)

    @model_validator(mode="after")
    def ordered_formality_range(self) -> Self:
        if self.formality_min > self.formality_max:
            raise ValueError("formality_min must be less than or equal to formality_max")
        return self


class RecommendationScoreBreakdown(BaseModel):
    formality_fit: float = Field(ge=0)
    preferred_colors: int = Field(ge=0)
    disliked_colors: int = Field(le=0)
    color_harmony: int = Field(ge=0)

    @computed_field
    @property
    def total(self) -> float:
        return (self.formality_fit + self.preferred_colors
                + self.disliked_colors + self.color_harmony)


class OutfitRecommendation(BaseModel):
    outfit_type: OutfitType
    items: list[ClothingItemRead]
    score_breakdown: RecommendationScoreBreakdown

    @computed_field
    @property
    def score(self) -> float:
        return self.score_breakdown.total


class RecommendationResponse(BaseModel):
    recommendations: list[OutfitRecommendation]
    eligible_item_count: int = Field(
        ge=0, description="Distinct items passing hard filters, including non-core categories.",
    )
    candidate_count: int = Field(ge=0, description="Complete core outfits before applying limit.")
    profile_applied: bool = Field(description="True when a saved singleton profile exists.")
