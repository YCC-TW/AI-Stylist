from enum import StrEnum
from typing import Final


class ClothingCategory(StrEnum):
    TOP = "top"
    BOTTOM = "bottom"
    DRESS = "dress"
    OUTERWEAR = "outerwear"
    FOOTWEAR = "footwear"
    ACCESSORY = "accessory"


class ClothingColor(StrEnum):
    BLACK = "black"
    WHITE = "white"
    GRAY = "gray"
    BEIGE = "beige"
    BROWN = "brown"
    NAVY = "navy"
    BLUE = "blue"
    GREEN = "green"
    RED = "red"
    ORANGE = "orange"
    YELLOW = "yellow"
    PURPLE = "purple"
    PINK = "pink"
    MULTICOLOR = "multicolor"


class Season(StrEnum):
    SPRING = "spring"
    SUMMER = "summer"
    FALL = "fall"
    WINTER = "winter"


class Occasion(StrEnum):
    CASUAL = "casual"
    SCHOOL = "school"
    WORK = "work"
    INTERVIEW = "interview"
    DATE = "date"
    DINNER = "dinner"
    FORMAL_EVENT = "formal_event"
    EXERCISE = "exercise"


FORMALITY_LABELS: Final[dict[int, str]] = {
    1: "very casual",
    2: "casual",
    3: "smart casual",
    4: "business formal",
    5: "formal",
}

FORMALITY_DESCRIPTIONS: Final[dict[int, str]] = {
    1: "lounge, athletic, or extremely informal",
    2: "normal everyday casual clothing",
    3: "polished casual or business casual",
    4: "professional, interview, or formal office clothing",
    5: "ceremony, formal event, or black-tie-oriented clothing",
}

