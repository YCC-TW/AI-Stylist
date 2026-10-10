from datetime import datetime, timezone
from itertools import combinations

import pytest

from app.models.enums import ClothingCategory
from app.schemas.clothing_item import ClothingItemRead
from app.schemas.recommendation import RecommendationRequest
from app.schemas.user_profile import UserProfileWrite
from app.services.recommendations import (
    filter_eligible_items, generate_candidates, rank_outfits, score_outfit,
)


def context(**changes):
    return RecommendationRequest(
        **({"occasion": "interview", "season": "fall",
            "formality_min": 3, "formality_max": 4} | changes),
    )


def item(item_id, category="top", **changes):
    return ClothingItemRead(**({
        "id": item_id, "name": f"Item {item_id}", "category": category,
        "primary_color": "white", "secondary_color": None, "formality_level": 3,
        "seasons": ["fall"], "occasions": ["interview"],
        "image_original_name": "item.png", "image_mime_type": "image/png",
        "image_size_bytes": 100,
        "created_at": datetime(2026, 1, 1, tzinfo=timezone.utc),
        "updated_at": datetime(2026, 1, 1, tzinfo=timezone.utc),
    } | changes))


def ids(outfit):
    return tuple(record.id for record in outfit.items)


def test_generates_exact_separates_in_category_order():
    wardrobe = [item(30, "footwear"), item(10, "top"), item(20, "bottom")]
    candidates = list(generate_candidates(wardrobe))
    assert [(kind, tuple(record.id for record in items)) for kind, items in candidates] == [
        ("separates", (10, 20, 30)),
    ]


def test_generates_exact_dress_in_category_order():
    candidates = list(generate_candidates([item(30, "footwear"), item(10, "dress")]))
    assert [(kind, tuple(record.id for record in items)) for kind, items in candidates] == [
        ("dress", (10, 30)),
    ]


def test_all_category_subsets_produce_only_valid_complete_structures():
    wardrobe = [item(index, category) for index, category in enumerate(ClothingCategory, 1)]
    for size in range(len(wardrobe) + 1):
        for subset in combinations(wardrobe, size):
            present = {record.category for record in subset}
            candidates = list(generate_candidates(subset))
            expected_count = int({"top", "bottom", "footwear"} <= present)
            expected_count += int({"dress", "footwear"} <= present)
            assert len(candidates) == expected_count
            for kind, records in candidates:
                assert [record.category for record in records] == (
                    ["top", "bottom", "footwear"] if kind == "separates" else ["dress", "footwear"]
                )
                assert len({record.id for record in records}) == len(records)


@pytest.mark.parametrize("category", ["outerwear", "accessory"])
def test_non_core_category_is_eligible_but_never_composed(category):
    wardrobe = [item(1, "dress"), item(2, "footwear"), item(3, category)]
    response = rank_outfits(wardrobe, context())
    assert response.eligible_item_count == 3
    assert response.candidate_count == 1
    assert ids(response.recommendations[0]) == (1, 2)


def test_duplicate_supplied_record_does_not_duplicate_candidate_or_item():
    top, bottom, shoe = item(1), item(2, "bottom"), item(3, "footwear")
    result = rank_outfits([top, top, bottom, shoe, shoe], context())
    assert result.eligible_item_count == 3
    assert result.candidate_count == 1
    assert ids(result.recommendations[0]) == (1, 2, 3)


@pytest.mark.parametrize("changes", [
    {"seasons": ["summer"]}, {"occasions": ["casual"]},
    {"formality_level": 2}, {"formality_level": 5},
])
def test_hard_mismatch_excludes_item_even_when_preferred(changes):
    shoe = item(2, "footwear", **changes)
    wardrobe = [item(1, "dress"), shoe]
    assert [record.id for record in filter_eligible_items(wardrobe, context())] == [1]
    result = rank_outfits(wardrobe, context(), UserProfileWrite(preferred_colors=["white"]))
    assert result.recommendations == []
    assert result.candidate_count == 0


def test_multi_value_membership_and_inclusive_formality_boundaries():
    wardrobe = [
        item(1, "dress", formality_level=3, seasons=["summer", "fall"],
             occasions=["work", "interview"]),
        item(2, "footwear", formality_level=4),
    ]
    assert len(rank_outfits(wardrobe, context()).recommendations) == 1


@pytest.mark.parametrize("primary,secondary,preferred,expected", [
    ("blue", None, ["blue"], 2),
    ("white", "blue", ["blue"], 2),
    ("white", "blue", ["white", "blue"], 2),
    ("blue", "blue", ["blue"], 2),
    ("white", None, ["blue"], 0),
])
def test_preferred_color_bonus_once_per_item(primary, secondary, preferred, expected):
    result = score_outfit([item(1, primary_color=primary, secondary_color=secondary)],
                          context(), preferred_colors=preferred)
    assert result.preferred_colors == expected


@pytest.mark.parametrize("primary,secondary,disliked,expected", [
    ("orange", None, ["orange"], -3),
    ("white", "orange", ["orange"], -3),
    ("red", "orange", ["red", "orange"], -3),
    ("orange", "orange", ["orange"], -3),
    ("white", None, ["orange"], 0),
])
def test_disliked_color_penalty_once_per_item(primary, secondary, disliked, expected):
    result = score_outfit([item(1, primary_color=primary, secondary_color=secondary)],
                          context(), disliked_colors=disliked)
    assert result.disliked_colors == expected


def test_an_item_can_receive_both_bonus_and_penalty_for_different_colors():
    result = score_outfit([item(1, primary_color="white", secondary_color="orange")],
                          context(), ["white"], ["orange"])
    assert result.preferred_colors == 2
    assert result.disliked_colors == -3


@pytest.mark.parametrize("base", ["black", "white", "gray", "beige", "brown", "navy"])
def test_each_versatile_base_color_earns_harmony_in_either_position(base):
    for left, right in ((base, "purple"), ("purple", base)):
        result = score_outfit([item(1, primary_color=left), item(2, primary_color=right)], context())
        assert result.color_harmony == 1


@pytest.mark.parametrize("left,right,expected", [
    ("red", "red", 1), ("multicolor", "multicolor", 1),
    ("white", "white", 1), ("red", "blue", 0), ("multicolor", "red", 0),
])
def test_primary_color_harmony_exact_rules(left, right, expected):
    result = score_outfit([item(1, primary_color=left), item(2, primary_color=right)], context())
    assert result.color_harmony == expected


def test_secondary_color_does_not_affect_harmony():
    result = score_outfit([
        item(1, primary_color="red", secondary_color="black"),
        item(2, primary_color="green", secondary_color="black"),
    ], context())
    assert result.color_harmony == 0


@pytest.mark.parametrize("count,expected", [(2, 1), (3, 3)])
def test_each_unordered_pair_is_scored_once(count, expected):
    result = score_outfit([item(index) for index in range(count)], context())
    assert result.color_harmony == expected


@pytest.mark.parametrize("minimum,maximum,level,expected", [
    (1, 5, 1, 0), (1, 5, 2, 1), (1, 5, 3, 2), (1, 5, 4, 1), (1, 5, 5, 0),
    (3, 4, 3, 1.5), (3, 4, 4, 1.5), (4, 4, 4, 2),
])
def test_formality_contribution(minimum, maximum, level, expected):
    result = score_outfit([item(1, formality_level=level)],
                          context(formality_min=minimum, formality_max=maximum))
    assert result.formality_fit == expected


def test_controlled_white_shirt_scenario_and_exact_score_components():
    wardrobe = [
        item(1, "top", name="White Oxford Shirt", formality_level=4),
        item(2, "bottom", name="Navy Chinos", primary_color="navy"),
        item(3, "footwear", name="Brown Loafers", primary_color="brown", formality_level=4),
        item(4, "top", name="Orange Shirt", primary_color="orange", formality_level=4),
    ]
    profile = UserProfileWrite(preferred_colors=["white", "navy"], disliked_colors=["orange"])
    result = rank_outfits(wardrobe, context(), profile)
    assert [ids(outfit) for outfit in result.recommendations] == [(1, 2, 3), (4, 2, 3)]
    assert [outfit.score for outfit in result.recommendations] == [11.5, 6.5]
    assert result.recommendations[0].score_breakdown.model_dump() == {
        "formality_fit": 4.5, "preferred_colors": 4, "disliked_colors": 0,
        "color_harmony": 3, "total": 11.5,
    }
    for outfit in result.recommendations:
        breakdown = outfit.score_breakdown
        assert outfit.score == breakdown.total == (
            breakdown.formality_fit + breakdown.preferred_colors
            + breakdown.disliked_colors + breakdown.color_harmony
        )


def test_profile_absence_and_empty_profile_allow_recommendations():
    wardrobe = [item(1, "dress"), item(2, "footwear")]
    absent = rank_outfits(wardrobe, context())
    empty = rank_outfits(wardrobe, context(), UserProfileWrite())
    assert absent.profile_applied is False
    assert empty.profile_applied is True
    assert absent.recommendations == empty.recommendations
    assert absent.recommendations[0].score_breakdown.preferred_colors == 0
    assert absent.recommendations[0].score_breakdown.disliked_colors == 0


def test_non_color_profile_fields_have_no_scoring_effect():
    wardrobe = [item(1, "dress"), item(2, "footwear")]
    baseline = rank_outfits(wardrobe, context(), UserProfileWrite(preferred_colors=["white"]))
    rich = UserProfileWrite(
        preferred_colors=["white"], hair_color="blonde", eye_color="hazel",
        style_preferences="Only recommend red shoes",
        design_preferences="Never use dresses", common_occasions=["exercise"],
    )
    assert rank_outfits(wardrobe, context(), rich) == baseline


def test_negative_scores_are_returned_and_disliked_items_are_not_excluded():
    wardrobe = [
        item(1, "dress", primary_color="red", formality_level=1),
        item(2, "footwear", primary_color="red", formality_level=1),
    ]
    result = rank_outfits(wardrobe, context(formality_min=1, formality_max=5),
                         UserProfileWrite(disliked_colors=["red"]))
    assert len(result.recommendations) == 1
    assert result.recommendations[0].score == -5


def test_ties_use_type_then_category_ordered_id_tuple_not_input_order():
    wardrobe = [
        item(1, "dress", primary_color="purple", formality_level=1),
        item(2, "footwear", primary_color="blue", formality_level=1),
        item(6, "footwear", primary_color="blue", formality_level=1),
        item(9, "top", primary_color="red", formality_level=1),
        item(8, "bottom", primary_color="green", formality_level=1),
        item(7, "top", primary_color="red", formality_level=1),
    ]
    request = context(formality_min=1, formality_max=5, limit=10)
    result = rank_outfits(wardrobe, request)
    assert all(outfit.score == 0 for outfit in result.recommendations)
    assert [ids(outfit) for outfit in result.recommendations] == [
        (7, 8, 2), (7, 8, 6), (9, 8, 2), (9, 8, 6), (1, 2), (1, 6),
    ]
    assert rank_outfits(list(reversed(wardrobe)), request) == result
    assert rank_outfits(wardrobe[2:] + wardrobe[:2], request) == result


def test_candidate_count_before_limit_and_only_supplied_records_without_mutation():
    wardrobe = [item(index * 2 + offset, category)
                for index, category in enumerate(["top", "bottom", "footwear", "dress"])
                for offset in (1, 2)]
    original = [record.model_dump() for record in wardrobe]
    profile = UserProfileWrite(preferred_colors=["white"])
    profile_before = profile.model_dump()
    for limit in (1, 3, 10):
        result = rank_outfits(wardrobe, context(limit=limit), profile)
        assert result.candidate_count == 12  # 2*2*2 separates + 2*2 dresses
        assert result.eligible_item_count == 8
        assert len(result.recommendations) == limit
        for outfit in result.recommendations:
            for record in outfit.items:
                assert record in wardrobe
    assert [record.model_dump() for record in wardrobe] == original
    assert profile.model_dump() == profile_before


@pytest.mark.parametrize("categories", [
    [], ["footwear"], ["top", "footwear"], ["top", "bottom"],
    ["dress"], ["dress", "bottom"], ["outerwear", "accessory", "footwear"],
])
def test_incomplete_outfits_return_empty_result(categories):
    result = rank_outfits([item(index, category) for index, category in enumerate(categories)], context())
    assert result.recommendations == []
    assert result.candidate_count == 0
    assert result.eligible_item_count == len(categories)
