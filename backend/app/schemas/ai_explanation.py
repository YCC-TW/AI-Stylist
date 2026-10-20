"""Small provider schema; semantic bounds are enforced after parsing."""
from pydantic import BaseModel, ConfigDict, Field, field_validator

MAX_EXPLANATION_LENGTH = 1200


class OutfitExplanation(BaseModel):
    model_config = ConfigDict(extra="forbid", revalidate_instances="always")

    rank: int = Field(strict=True)
    explanation: str

    @field_validator("explanation")
    @classmethod
    def bounded_text(cls, value: str) -> str:
        if not value.strip() or len(value) > MAX_EXPLANATION_LENGTH:
            raise ValueError("Explanation must be nonblank and at most 1200 characters")
        return value.strip()


class OutfitExplanationBatch(BaseModel):
    model_config = ConfigDict(extra="forbid", revalidate_instances="always")

    explanations: list[OutfitExplanation]


def validate_explanations(value: object, outfit_count: int) -> list[OutfitExplanation]:
    batch = OutfitExplanationBatch.model_validate(value)
    ranks = [entry.rank for entry in batch.explanations]
    if len(ranks) != outfit_count or set(ranks) != set(range(1, outfit_count + 1)):
        raise ValueError("Each selected outfit requires exactly one explanation")
    return sorted(batch.explanations, key=lambda entry: entry.rank)
