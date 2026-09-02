import pytest
from pydantic import ValidationError

from app.models.enums import ClothingCategory, ClothingColor, Occasion, Season
from app.schemas.clothing_item import ClothingItemCreate


def valid_item_data() -> dict[str, object]:
    return {
        "name": "Navy blazer",
        "category": "outerwear",
        "subcategory": "blazer",
        "primary_color": "navy",
        "secondary_color": "gray",
        "formality_level": 4,
        "image_path": "uploads/navy-blazer.webp",
        "image_original_name": "navy-blazer.webp",
        "image_mime_type": "image/webp",
        "image_size_bytes": 2048,
        "notes": "Suitable for interviews and work.",
        "seasons": ["spring", "fall", "winter"],
        "occasions": ["work", "interview"],
    }


def test_valid_clothing_item_schema_data() -> None:
    item = ClothingItemCreate.model_validate(valid_item_data())

    assert item.category is ClothingCategory.OUTERWEAR
    assert item.primary_color is ClothingColor.NAVY
    assert item.secondary_color is ClothingColor.GRAY
    assert item.seasons == [Season.SPRING, Season.FALL, Season.WINTER]
    assert item.occasions == [Occasion.WORK, Occasion.INTERVIEW]


def test_invalid_category_is_rejected() -> None:
    data = valid_item_data()
    data["category"] = "suit"

    with pytest.raises(ValidationError):
        ClothingItemCreate.model_validate(data)


def test_invalid_color_is_rejected() -> None:
    data = valid_item_data()
    data["primary_color"] = "chartreuse"

    with pytest.raises(ValidationError):
        ClothingItemCreate.model_validate(data)


@pytest.mark.parametrize(
    ("field", "value"),
    [("seasons", ["monsoon"]), ("occasions", ["vacation"])],
)
def test_invalid_association_value_is_rejected(
    field: str,
    value: list[str],
) -> None:
    data = valid_item_data()
    data[field] = value

    with pytest.raises(ValidationError):
        ClothingItemCreate.model_validate(data)


@pytest.mark.parametrize("formality_level", [0, 6])
def test_invalid_formality_level_is_rejected(formality_level: int) -> None:
    data = valid_item_data()
    data["formality_level"] = formality_level

    with pytest.raises(ValidationError):
        ClothingItemCreate.model_validate(data)


def test_non_positive_image_size_is_rejected() -> None:
    data = valid_item_data()
    data["image_size_bytes"] = 0

    with pytest.raises(ValidationError):
        ClothingItemCreate.model_validate(data)


def test_multiple_seasons_are_valid() -> None:
    data = valid_item_data()
    data["seasons"] = ["spring", "summer", "fall", "winter"]

    item = ClothingItemCreate.model_validate(data)

    assert item.seasons == list(Season)


def test_multiple_occasions_are_valid() -> None:
    data = valid_item_data()
    data["occasions"] = ["casual", "school", "date", "dinner"]

    item = ClothingItemCreate.model_validate(data)

    assert item.occasions == [
        Occasion.CASUAL,
        Occasion.SCHOOL,
        Occasion.DATE,
        Occasion.DINNER,
    ]
