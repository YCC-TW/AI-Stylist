"""Read-only recommendation orchestration and directly testable pure functions."""

from collections.abc import Collection, Iterator, Sequence
from heapq import nsmallest
from itertools import combinations, product

from sqlalchemy.orm import Session

from app.models.enums import ClothingCategory, ClothingColor
from app.schemas.clothing_item import ClothingItemQuery, ClothingItemRead
from app.schemas.recommendation import (
    OutfitRecommendation, OutfitType, RecommendationRequest,
    RecommendationResponse, RecommendationScoreBreakdown,
)
from app.schemas.user_profile import UserProfileRead, UserProfileWrite
from app.services.clothing_items import list_clothing_items
from app.services.user_profile import get_profile

VERSATILE_BASE_COLORS = frozenset({
    ClothingColor.BLACK, ClothingColor.WHITE, ClothingColor.GRAY,
    ClothingColor.BEIGE, ClothingColor.BROWN, ClothingColor.NAVY,
})
OUTFIT_TYPE_ORDER = {"separates": 0, "dress": 1}


def filter_eligible_items(
    wardrobe: Sequence[ClothingItemRead], context: RecommendationRequest,
) -> list[ClothingItemRead]:
    """Pure eligibility check; do not relax constraints or modify supplied records."""
    eligible = {
        item.id: item for item in wardrobe
        if context.season in item.seasons
        and context.occasion in item.occasions
        and context.formality_min <= item.formality_level <= context.formality_max
    }
    return [eligible[item_id] for item_id in sorted(eligible)]


def generate_candidates(
    eligible_items: Sequence[ClothingItemRead],
) -> Iterator[tuple[OutfitType, tuple[ClothingItemRead, ...]]]:
    """Only top/bottom/footwear or dress/footwear, always in category order."""
    unique_items = {item.id: item for item in eligible_items}
    grouped: dict[ClothingCategory, list[ClothingItemRead]] = {
        category: [] for category in ClothingCategory
    }
    for item in sorted(unique_items.values(), key=lambda item: item.id):
        grouped[item.category].append(item)

    for items in product(
        grouped[ClothingCategory.TOP], grouped[ClothingCategory.BOTTOM],
        grouped[ClothingCategory.FOOTWEAR],
    ):
        yield "separates", items
    for items in product(grouped[ClothingCategory.DRESS], grouped[ClothingCategory.FOOTWEAR]):
        yield "dress", items


def score_outfit(
    items: Sequence[ClothingItemRead], context: RecommendationRequest,
    preferred_colors: Collection[ClothingColor] = (),
    disliked_colors: Collection[ClothingColor] = (),
) -> RecommendationScoreBreakdown:
    """Task H's additive formula, with no weighting or outfit-size normalization."""
    target = (context.formality_min + context.formality_max) / 2
    preferred = set(preferred_colors)
    disliked = set(disliked_colors)
    formality_fit = sum(max(0, 2 - abs(item.formality_level - target)) for item in items)
    preferred_score = 0
    disliked_score = 0
    for item in items:
        item_colors = {item.primary_color, item.secondary_color}
        preferred_score += 2 if item_colors & preferred else 0
        disliked_score -= 3 if item_colors & disliked else 0
    harmony = sum(
        1 for left, right in combinations(items, 2)
        if left.primary_color == right.primary_color
        or left.primary_color in VERSATILE_BASE_COLORS
        or right.primary_color in VERSATILE_BASE_COLORS
    )
    return RecommendationScoreBreakdown(
        formality_fit=formality_fit, preferred_colors=preferred_score,
        disliked_colors=disliked_score, color_harmony=harmony,
    )


def rank_outfits(
    wardrobe: Sequence[ClothingItemRead], context: RecommendationRequest,
    profile: UserProfileWrite | None = None,
) -> RecommendationResponse:
    """Pure engine over detached schema values; no database or filesystem access."""
    eligible = filter_eligible_items(wardrobe, context)
    preferred = profile.preferred_colors if profile is not None else ()
    disliked = profile.disliked_colors if profile is not None else ()
    candidate_count = 0

    def scored_candidates() -> Iterator[OutfitRecommendation]:
        nonlocal candidate_count
        for outfit_type, items in generate_candidates(eligible):
            candidate_count += 1
            yield OutfitRecommendation(
                outfit_type=outfit_type, items=list(items),
                score_breakdown=score_outfit(items, context, preferred, disliked),
            )

    # Evaluate every candidate, retaining only the best N instead of materializing
    # the entire Cartesian product. No truncation or hidden candidate cutoff.
    ranked = nsmallest(context.limit, scored_candidates(), key=lambda outfit: (
        -outfit.score, OUTFIT_TYPE_ORDER[outfit.outfit_type],
        tuple(item.id for item in outfit.items),
    ))
    return RecommendationResponse(
        recommendations=ranked, eligible_item_count=len(eligible),
        candidate_count=candidate_count, profile_applied=profile is not None,
    )


def recommend_outfits(db: Session, context: RecommendationRequest) -> RecommendationResponse:
    """Reuse existing SQL hard filters; never save, commit, or touch image files."""
    query = ClothingItemQuery(
        occasion=context.occasion, season=context.season,
        formality_min=context.formality_min, formality_max=context.formality_max,
    )
    wardrobe = [ClothingItemRead.model_validate(item) for item in list_clothing_items(db, query)]
    profile = get_profile(db)
    return rank_outfits(
        wardrobe, context,
        UserProfileRead.model_validate(profile) if profile is not None else None,
    )
