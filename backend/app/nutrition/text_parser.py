import re
from app.nutrition.calculator import calculate_item_nutrition
from app.nutrition.food_database import lookup_food

GRAMS_RE = re.compile(r"(\d+(?:\.\d+)?)\s*(?:grams|gram|gms|gm|g)\b", re.IGNORECASE)
LEADING_QTY_RE = re.compile(r"^\s*(\d+(?:\.\d+)?)\s+(?:x\s+)?(.+)$", re.IGNORECASE)
FILLER_PREFIX_RE = re.compile(
    r"^(?:(?:a|an|one)\s+)?(?:bowls?|plates?|cups?|servings?|pieces?|slices?|spoons?|tbsp|tsp)\s+of\s+",
    re.IGNORECASE,
)
UNIT_WORDS_RE = re.compile(
    r"^(?:bowls?|plates?|cups?|servings?|pieces?|slices?)\s+(?:of\s+)?",
    re.IGNORECASE,
)


def parse_food_text(
    food_text: str,
    default_portion_grams: float | None = None,
    servings: float = 1.0,
) -> list[dict]:
    """
    Parse a free-text meal description (comma/newline/'and'-separated) into
    structured food items with USDA/reference nutritional calculations.

    Examples:
      - "2 boiled eggs, 150g steamed rice, 1 bowl dal, 2 chapati"
      - "chicken curry 200g and vegetable salad"
    """
    if not food_text or not food_text.strip():
        return []

    normalized = food_text.replace("\r\n", "\n").replace(";", ",").replace("\n", ",")
    normalized = re.sub(r"\s+(?:and|with|\+|&)\s+", ",", normalized, flags=re.IGNORECASE)
    raw_segments = [seg.strip() for seg in normalized.split(",") if seg.strip()]

    parsed_items: list[dict] = []
    base_servings = max(0.1, float(servings or 1.0))

    for segment in raw_segments:
        item_text = segment
        explicit_grams: float | None = None
        item_servings = base_servings

        # Check for explicit gram measurement (e.g., "150g steamed rice" or "rice 150 g")
        gram_match = GRAMS_RE.search(item_text)
        if gram_match:
            explicit_grams = max(1.0, min(5000.0, float(gram_match.group(1))))
            item_text = (item_text[:gram_match.start()] + " " + item_text[gram_match.end():]).strip()

        # Check for leading numeric count (e.g., "2 boiled eggs", "2 chapati")
        qty_match = LEADING_QTY_RE.match(item_text)
        if qty_match:
            qty_val = max(0.1, min(50.0, float(qty_match.group(1))))
            item_text = qty_match.group(2).strip()
            if explicit_grams is None:
                item_servings = round(qty_val * base_servings, 2)

        # Strip common container/unit prefixes ("bowl of", "slices of", etc.)
        item_text = FILLER_PREFIX_RE.sub("", item_text).strip()
        item_text = UNIT_WORDS_RE.sub("", item_text).strip()
        item_text = re.sub(r"^of\s+", "", item_text, flags=re.IGNORECASE).strip()

        if not item_text:
            continue

        _, db_entry = lookup_food(item_text)
        if explicit_grams is not None:
            portion_g = explicit_grams
            user_override = True
        elif default_portion_grams is not None and default_portion_grams > 0:
            portion_g = float(default_portion_grams)
            user_override = True
        elif db_entry is not None:
            portion_g = float(db_entry["typical_serving_g"])
            user_override = False
        else:
            portion_g = 100.0
            user_override = False

        nut_result = calculate_item_nutrition(
            food_name=item_text,
            portion_grams=portion_g,
            servings=item_servings,
            user_portion_override=user_override,
        )

        parsed_items.append({
            "food_name": nut_result["food_name"],
            "canonical_key": nut_result["canonical_key"],
            "detector_label": "Text Input",
            "classifier_label": f"Parsed from '{segment}'",
            "top_predictions": [],
            "source_image_index": 0,
            "source_image_name": "Text Input",
            "source_image_path": None,
            "source_annotated_path": None,
            "crop_image_path": None,
            "bbox": None,
            "confidence": 1.0 if nut_result["canonical_key"] else 0.4,
            "low_confidence": nut_result["canonical_key"] is None,
            "is_manual": True,
            "is_corrected": False,
            "portion_grams": nut_result["portion_grams"],
            "servings": nut_result["servings"],
            "effective_grams": nut_result["effective_grams"],
            "portion_method": f"Text input ('{segment}') → {nut_result['portion_grams']}g × {nut_result['servings']:g} serving(s)",
            "nutrition_source": nut_result["nutrition_source"],
            "is_verified_nutrition": nut_result["is_verified_nutrition"],
            "nutrition": nut_result["nutrition"],
        })

    return parsed_items
