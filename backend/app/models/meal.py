import json
from datetime import datetime, timezone
from typing import Any, cast
from app.extensions import db


class MealAnalysis(db.Model):
    """Represents a complete single- or multi-image multi-food meal analysis record."""

    __tablename__ = "meal_analyses"

    def __init__(self, **kwargs: Any) -> None:
        super().__init__(**kwargs)

    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=False, index=True)
    meal_name = db.Column(db.String(180), nullable=False, default="Analyzed Meal")
    meal_type = db.Column(db.String(32), nullable=False, default="Lunch")
    dietary_preference = db.Column(db.String(40), nullable=True, default="Other")
    servings = db.Column(db.Float, default=1.0, nullable=False)
    description = db.Column(db.Text, nullable=True)

    image_path = db.Column(db.String(500), nullable=True, default="")
    annotated_image_path = db.Column(db.String(500), nullable=True)
    image_width = db.Column(db.Integer, nullable=True)
    image_height = db.Column(db.Integer, nullable=True)
    images_json = db.Column(db.Text, nullable=True)

    total_calories = db.Column(db.Float, default=0.0, nullable=False)
    total_protein = db.Column(db.Float, default=0.0, nullable=False)
    total_carbs = db.Column(db.Float, default=0.0, nullable=False)
    total_fat = db.Column(db.Float, default=0.0, nullable=False)
    total_fiber = db.Column(db.Float, default=0.0, nullable=False)
    total_sugar = db.Column(db.Float, default=0.0, nullable=False)

    notes = db.Column(db.Text, nullable=True)
    analyzed_at = db.Column(db.DateTime, default=lambda: datetime.now(timezone.utc), nullable=False, index=True)

    user = db.relationship("User", back_populates="meals")
    items = db.relationship("MealItem", back_populates="meal", cascade="all, delete-orphan", order_by="MealItem.id")

    def get_images(self) -> list[dict]:
        if self.images_json:
            try:
                parsed = json.loads(self.images_json)
                if isinstance(parsed, list):
                    return parsed
            except (TypeError, ValueError):
                pass
        if self.image_path:
            items_list = cast(list["MealItem"], self.items)
            return [{
                "image_index": 0,
                "filename": self.image_path.split("/")[-1],
                "image_path": self.image_path,
                "annotated_image_path": self.annotated_image_path,
                "image_width": self.image_width,
                "image_height": self.image_height,
                "item_count": len(items_list),
            }]
        return []

    def to_dict(self, include_items: bool = True) -> dict:
        items_list = cast(list["MealItem"], self.items)
        data: dict[str, Any] = {
            "id": self.id,
            "user_id": self.user_id,
            "meal_name": self.meal_name,
            "meal_type": self.meal_type,
            "dietary_preference": self.dietary_preference or "Other",
            "servings": round(self.servings or 1.0, 2),
            "description": self.description,
            "image_path": self.image_path,
            "annotated_image_path": self.annotated_image_path,
            "image_width": self.image_width,
            "image_height": self.image_height,
            "images": self.get_images(),
            "totals": {
                "calories": round(self.total_calories, 1),
                "protein": round(self.total_protein, 1),
                "carbs": round(self.total_carbs, 1),
                "fat": round(self.total_fat, 1),
                "fiber": round(self.total_fiber, 1),
                "sugar": round(self.total_sugar, 1),
            },
            "item_count": len(items_list),
            "notes": self.notes,
            "analyzed_at": self.analyzed_at.isoformat() if self.analyzed_at else None,
        }
        if include_items:
            data["items"] = [item.to_dict() for item in items_list]
        return data


class MealItem(db.Model):
    """Represents an individual detected or manually added food item in a meal."""

    __tablename__ = "meal_items"

    def __init__(self, **kwargs: Any) -> None:
        super().__init__(**kwargs)

    id = db.Column(db.Integer, primary_key=True)
    meal_id = db.Column(db.Integer, db.ForeignKey("meal_analyses.id"), nullable=False, index=True)

    food_name = db.Column(db.String(150), nullable=False)
    canonical_key = db.Column(db.String(150), nullable=True)
    detector_label = db.Column(db.String(150), nullable=True)
    classifier_label = db.Column(db.String(150), nullable=True)

    source_image_index = db.Column(db.Integer, default=0, nullable=False)
    source_image_name = db.Column(db.String(255), nullable=True)
    source_image_path = db.Column(db.String(500), nullable=True)
    source_annotated_path = db.Column(db.String(500), nullable=True)

    crop_image_path = db.Column(db.String(500), nullable=True)
    bbox_x1 = db.Column(db.Float, nullable=True)
    bbox_y1 = db.Column(db.Float, nullable=True)
    bbox_x2 = db.Column(db.Float, nullable=True)
    bbox_y2 = db.Column(db.Float, nullable=True)

    confidence = db.Column(db.Float, default=0.0, nullable=False)
    low_confidence = db.Column(db.Boolean, default=False, nullable=False)
    is_manual = db.Column(db.Boolean, default=False, nullable=False)
    is_corrected = db.Column(db.Boolean, default=False, nullable=False)

    portion_grams = db.Column(db.Float, default=100.0, nullable=False)
    servings = db.Column(db.Float, default=1.0, nullable=False)
    portion_method = db.Column(db.String(255), nullable=True)
    nutrition_source = db.Column(db.String(150), nullable=True)
    is_verified_nutrition = db.Column(db.Boolean, default=False, nullable=False)

    calories = db.Column(db.Float, default=0.0, nullable=False)
    protein = db.Column(db.Float, default=0.0, nullable=False)
    carbs = db.Column(db.Float, default=0.0, nullable=False)
    fat = db.Column(db.Float, default=0.0, nullable=False)
    fiber = db.Column(db.Float, default=0.0, nullable=False)
    sugar = db.Column(db.Float, default=0.0, nullable=False)

    meal = db.relationship("MealAnalysis", back_populates="items")

    def to_dict(self) -> dict:
        bbox = None
        if None not in (self.bbox_x1, self.bbox_y1, self.bbox_x2, self.bbox_y2):
            bbox = [
                round(self.bbox_x1, 1),
                round(self.bbox_y1, 1),
                round(self.bbox_x2, 1),
                round(self.bbox_y2, 1),
            ]
        servings_val = float(self.servings or 1.0)
        grams_val = float(self.portion_grams or 0.0)
        return {
            "id": self.id,
            "meal_id": self.meal_id,
            "food_name": self.food_name,
            "canonical_key": self.canonical_key,
            "detector_label": self.detector_label,
            "classifier_label": self.classifier_label,
            "source_image_index": self.source_image_index or 0,
            "source_image_name": self.source_image_name,
            "source_image_path": self.source_image_path,
            "source_annotated_path": self.source_annotated_path,
            "crop_image_path": self.crop_image_path,
            "bbox": bbox,
            "confidence": round(self.confidence, 4),
            "low_confidence": self.low_confidence,
            "is_manual": self.is_manual,
            "is_corrected": self.is_corrected,
            "portion_grams": round(grams_val, 1),
            "servings": round(servings_val, 2),
            "effective_grams": round(grams_val * servings_val, 1),
            "portion_method": self.portion_method,
            "nutrition_source": self.nutrition_source,
            "is_verified_nutrition": self.is_verified_nutrition,
            "nutrition": {
                "calories": round(self.calories, 1),
                "protein": round(self.protein, 1),
                "carbs": round(self.carbs, 1),
                "fat": round(self.fat, 1),
                "fiber": round(self.fiber, 1),
                "sugar": round(self.sugar, 1),
            },
        }
