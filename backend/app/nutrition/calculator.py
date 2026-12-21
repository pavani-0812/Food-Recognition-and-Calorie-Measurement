"""
Portion Size Estimation & Nutritional Calculation Engine.

Portion Estimation Methodology:
For detected bounding boxes, apparent serving size is estimated from relative
image coverage when the user has not explicitly supplied a portion size:
    area_ratio = (bbox_width * bbox_height) / (image_width * image_height)
    scale_factor = clamp(sqrt(area_ratio / food_area_reference), 0.50, 2.20)
    estimated_grams = round(typical_serving_g * scale_factor, 1)

When calculating nutrients, total consumed grams = portion_grams * servings,
scaled against verified USDA FoodData Central or reference values per 100g.
All portions and servings remain editable by the user.
"""

import math
from app.nutrition.food_database import lookup_food


def estimate_portion_grams(
    bbox: list[float] | None,
    img_width: int,
    img_height: int,
    food_entry: dict | None,
) -> tuple[float, str]:
    """Estimate portion weight in grams from bounding box geometry and food density reference."""
    typical_g = food_entry["typical_serving_g"] if food_entry else 120.0
    area_ref = food_entry["area_reference"] if food_entry else 0.14

    if not bbox or img_width <= 0 or img_height <= 0:
        return round(typical_g, 1), f"Standard serving reference ({typical_g:.0f} g)"

    x1, y1, x2, y2 = bbox
    box_area = max(1.0, (x2 - x1) * (y2 - y1))
    img_area = float(img_width * img_height)
    area_ratio = max(0.01, min(0.90, box_area / img_area))

    ratio = area_ratio / max(0.02, area_ref)
    scale_factor = max(0.50, min(2.20, math.sqrt(ratio)))
    estimated_g = round(typical_g * scale_factor, 1)
    method = (
        f"Visual bbox area ({area_ratio * 100:.1f}% of image) scaled against "
        f"{typical_g:.0f}g reference serving (factor {scale_factor:.2f}x)"
    )
    return estimated_g, method


def calculate_item_nutrition(
    food_name: str,
    portion_grams: float,
    servings: float = 1.0,
    bbox: list[float] | None = None,
    img_width: int = 0,
    img_height: int = 0,
    user_portion_override: bool = False,
) -> dict:
    """
    Resolve food item nutrition per 100g and scale to (portion_grams * servings).
    """
    canonical_key, entry = lookup_food(food_name)
    grams = max(1.0, float(portion_grams))
    srv = max(0.1, float(servings or 1.0))
    effective_grams = round(grams * srv, 1)

    if user_portion_override:
        portion_note = f"User-specified {grams:.0f}g x {srv:g} serving(s) = {effective_grams:.1f}g"
    elif bbox:
        _, base_method = estimate_portion_grams(bbox, img_width, img_height, entry)
        portion_note = f"{base_method} x {srv:g} serving(s)" if srv != 1.0 else base_method
    else:
        portion_note = f"User-specified {grams:.0f}g x {srv:g} serving(s) = {effective_grams:.1f}g"

    if entry is None:
        return {
            "food_name": food_name.strip().title() if food_name else "Unknown Food",
            "canonical_key": None,
            "portion_grams": round(grams, 1),
            "servings": round(srv, 2),
            "effective_grams": effective_grams,
            "portion_method": "Manual entry (no USDA match; nutrition unverified)",
            "nutrition_source": "Unmatched Food Item (User Input Required)",
            "is_verified_nutrition": False,
            "nutrition": {
                "calories": 0.0,
                "protein": 0.0,
                "carbs": 0.0,
                "fat": 0.0,
                "fiber": 0.0,
                "sugar": 0.0,
            },
        }

    scale = effective_grams / 100.0
    p100 = entry["per_100g"]
    scaled = {
        "calories": round(p100["calories"] * scale, 1),
        "protein": round(p100["protein"] * scale, 1),
        "carbs": round(p100["carbs"] * scale, 1),
        "fat": round(p100["fat"] * scale, 1),
        "fiber": round(p100["fiber"] * scale, 1),
        "sugar": round(p100["sugar"] * scale, 1),
    }

    return {
        "food_name": entry["display_name"],
        "canonical_key": canonical_key,
        "portion_grams": round(grams, 1),
        "servings": round(srv, 2),
        "effective_grams": effective_grams,
        "portion_method": portion_note,
        "nutrition_source": entry["source"],
        "is_verified_nutrition": bool(entry["is_verified"]),
        "nutrition": scaled,
    }


def calculate_meal_totals(items: list[dict]) -> dict:
    """Sum nutritional metrics across all recognized or manually added meal items."""
    totals = {
        "calories": 0.0,
        "protein": 0.0,
        "carbs": 0.0,
        "fat": 0.0,
        "fiber": 0.0,
        "sugar": 0.0,
    }
    for item in items:
        nut = item.get("nutrition") or {}
        for k in totals:
            totals[k] += float(nut.get(k, 0.0) or 0.0)
    return {k: round(v, 1) for k, v in totals.items()}
