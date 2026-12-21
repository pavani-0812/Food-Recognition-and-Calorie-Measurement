import json
from datetime import datetime, timezone
from flask import Blueprint, current_app, g, jsonify, request
from app.ai.pipeline import run_food_analysis_pipeline
from app.ai.preprocessing import allowed_file
from app.extensions import db
from app.models.meal import MealAnalysis, MealItem
from app.nutrition.calculator import calculate_item_nutrition, calculate_meal_totals
from app.nutrition.text_parser import parse_food_text
from app.utils.auth_helpers import token_required

food_bp = Blueprint("food", __name__, url_prefix="/api/food")

ALLOWED_MEAL_TYPES = {"Breakfast", "Lunch", "Dinner", "Snacks", "Snack"}
ALLOWED_DIETARY = {"Vegetarian", "Non-Vegetarian", "Vegan", "Other"}


def _normalize_meal_type(val: str | None) -> str:
    raw = (val or "Lunch").strip()
    if raw.lower() in ("snack", "snacks"):
        return "Snacks"
    for valid in ("Breakfast", "Lunch", "Dinner", "Snacks"):
        if raw.lower() == valid.lower():
            return valid
    return "Lunch"


def _normalize_dietary(val: str | None) -> str:
    raw = (val or "Other").strip()
    for valid in ALLOWED_DIETARY:
        if raw.lower() == valid.lower():
            return valid
    return "Other"


def _recompute_items(raw_items: list[dict]) -> tuple[list[dict], dict]:
    """Recalculate individual item nutrition using portion_grams * servings and meal totals."""
    computed_items = []
    for raw in raw_items:
        food_name = (raw.get("food_name") or "").strip()
        if not food_name:
            continue
        try:
            grams = float(raw.get("portion_grams", 100.0))
        except (TypeError, ValueError):
            grams = 100.0
        grams = max(1.0, min(5000.0, grams))

        try:
            servings = float(raw.get("servings", 1.0))
        except (TypeError, ValueError):
            servings = 1.0
        servings = max(0.1, min(50.0, servings))

        nut = calculate_item_nutrition(
            food_name=food_name,
            portion_grams=grams,
            servings=servings,
            user_portion_override=True,
        )
        # Preserve custom nutrition values if user supplied an unmatched food item with custom macros
        if nut["canonical_key"] is None and isinstance(raw.get("nutrition"), dict):
            custom_nut = raw["nutrition"]
            nut["nutrition"] = {
                k: round(max(0.0, float(custom_nut.get(k, 0.0) or 0.0)), 1)
                for k in ("calories", "protein", "carbs", "fat", "fiber", "sugar")
            }

        is_manual = bool(raw.get("is_manual", False))
        is_corrected = bool(raw.get("is_corrected", False))
        confidence = float(raw.get("confidence", 1.0 if is_manual else 0.0))

        computed_items.append({
            "id": raw.get("id"),
            "food_name": nut["food_name"],
            "canonical_key": nut["canonical_key"],
            "detector_label": raw.get("detector_label"),
            "classifier_label": raw.get("classifier_label"),
            "top_predictions": raw.get("top_predictions", []),
            "source_image_index": int(raw.get("source_image_index", 0) or 0),
            "source_image_name": raw.get("source_image_name"),
            "source_image_path": raw.get("source_image_path"),
            "source_annotated_path": raw.get("source_annotated_path"),
            "crop_image_path": raw.get("crop_image_path"),
            "bbox": raw.get("bbox"),
            "confidence": round(confidence, 4),
            "low_confidence": False if (is_manual or is_corrected) else bool(raw.get("low_confidence", confidence < 0.50)),
            "is_manual": is_manual,
            "is_corrected": is_corrected,
            "portion_grams": nut["portion_grams"],
            "servings": nut["servings"],
            "effective_grams": nut["effective_grams"],
            "portion_method": nut["portion_method"] if (is_manual or is_corrected) else (raw.get("portion_method") or nut["portion_method"]),
            "nutrition_source": nut["nutrition_source"],
            "is_verified_nutrition": nut["is_verified_nutrition"],
            "nutrition": nut["nutrition"],
        })

    totals = calculate_meal_totals(computed_items)
    return computed_items, totals


def _persist_meal_record(
    user_id: int,
    meal_name: str,
    meal_type: str,
    dietary_preference: str,
    servings: float,
    description: str | None,
    images_meta: list[dict],
    items: list[dict],
    totals: dict,
    notes: str | None = None,
) -> MealAnalysis:
    """Insert a complete MealAnalysis and all MealItem children into SQLite."""
    primary = images_meta[0] if images_meta else {}
    meal = MealAnalysis(
        user_id=user_id,
        meal_name=meal_name[:180],
        meal_type=meal_type[:32],
        dietary_preference=dietary_preference[:40],
        servings=round(servings, 2),
        description=description,
        image_path=primary.get("image_path", ""),
        annotated_image_path=primary.get("annotated_image_path"),
        image_width=primary.get("image_width"),
        image_height=primary.get("image_height"),
        images_json=json.dumps(images_meta) if images_meta else None,
        total_calories=totals["calories"],
        total_protein=totals["protein"],
        total_carbs=totals["carbs"],
        total_fat=totals["fat"],
        total_fiber=totals["fiber"],
        total_sugar=totals["sugar"],
        notes=notes,
    )
    db.session.add(meal)
    db.session.flush()

    for item in items:
        bbox = item.get("bbox")
        nut = item["nutrition"]
        db.session.add(MealItem(
            meal_id=meal.id,
            food_name=item["food_name"],
            canonical_key=item["canonical_key"],
            detector_label=item.get("detector_label"),
            classifier_label=item.get("classifier_label"),
            source_image_index=int(item.get("source_image_index", 0) or 0),
            source_image_name=item.get("source_image_name"),
            source_image_path=item.get("source_image_path"),
            source_annotated_path=item.get("source_annotated_path"),
            crop_image_path=item.get("crop_image_path"),
            bbox_x1=bbox[0] if bbox and len(bbox) == 4 else None,
            bbox_y1=bbox[1] if bbox and len(bbox) == 4 else None,
            bbox_x2=bbox[2] if bbox and len(bbox) == 4 else None,
            bbox_y2=bbox[3] if bbox and len(bbox) == 4 else None,
            confidence=item["confidence"],
            low_confidence=item["low_confidence"],
            is_manual=item["is_manual"],
            is_corrected=item["is_corrected"],
            portion_grams=item["portion_grams"],
            servings=item.get("servings", 1.0),
            portion_method=item["portion_method"],
            nutrition_source=item["nutrition_source"],
            is_verified_nutrition=item["is_verified_nutrition"],
            calories=nut["calories"],
            protein=nut["protein"],
            carbs=nut["carbs"],
            fat=nut["fat"],
            fiber=nut["fiber"],
            sugar=nut["sugar"],
        ))

    db.session.commit()
    return meal


@food_bp.route("/analyze", methods=["POST"])
@token_required
def analyze_food():
    user = g.current_user
    files = request.files.getlist("images") or request.files.getlist("image") or request.files.getlist("file")
    files = [f for f in files if f and f.filename]

    json_body = request.get_json(silent=True) if request.is_json else None
    form_data = json_body if isinstance(json_body, dict) else request.form

    food_text = (form_data.get("food_text") or form_data.get("text") or "").strip()

    if not files and not food_text:
        return jsonify({
            "error": "Please upload at least one meal image (JPG, JPEG, PNG) or enter food items in text format."
        }), 400

    for file in files:
        fname = file.filename or ""
        if not allowed_file(fname, current_app.config["ALLOWED_EXTENSIONS"]):
            return jsonify({
                "error": f"Unsupported format for '{fname}'. Please use JPG, JPEG, or PNG."
            }), 400

    # Parse optional user inputs for portion & meal metadata
    meal_type = _normalize_meal_type(form_data.get("meal_type"))
    dietary_preference = _normalize_dietary(form_data.get("dietary_preference"))
    description = (form_data.get("description") or "").strip() or None
    custom_meal_name = (form_data.get("meal_name") or "").strip()

    raw_servings = form_data.get("servings")
    servings = 1.0
    if raw_servings not in (None, ""):
        try:
            servings = float(raw_servings)
            if servings <= 0 or servings > 50:
                return jsonify({"error": "Number of servings must be between 0.1 and 50."}), 400
        except (TypeError, ValueError):
            return jsonify({"error": "Number of servings must be a valid number."}), 400

    raw_portion = form_data.get("portion_grams")
    portion_override = None
    if raw_portion not in (None, ""):
        try:
            portion_override = float(raw_portion)
            if portion_override <= 0 or portion_override > 5000:
                return jsonify({"error": "Portion size in grams must be between 1 and 5000."}), 400
        except (TypeError, ValueError):
            return jsonify({"error": "Portion size must be a valid number in grams."}), 400

    auto_save = (str(form_data.get("auto_save", "true")).strip().lower() != "false")

    try:
        images_meta: list[dict] = []
        all_items: list[dict] = []

        for idx, file in enumerate(files):
            fname = file.filename or f"meal_{idx + 1}.jpg"
            raw_bytes = file.read()
            res = run_food_analysis_pipeline(
                raw_image_bytes=raw_bytes,
                portion_grams_override=portion_override,
                servings=servings,
                dietary_preference=dietary_preference,
                source_image_index=idx,
                source_image_name=fname,
            )
            images_meta.append({
                "image_index": idx,
                "filename": fname,
                "image_path": res["image_path"],
                "annotated_image_path": res["annotated_image_path"],
                "image_width": res["image_width"],
                "image_height": res["image_height"],
                "status": res["status"],
                "message": res["message"],
                "item_count": len(res["items"]),
            })
            all_items.extend(res["items"])

        if food_text:
            text_items = parse_food_text(
                food_text=food_text,
                default_portion_grams=portion_override,
                servings=servings,
            )
            all_items.extend(text_items)
            if not description:
                description = food_text

        totals = calculate_meal_totals(all_items)
        primary_img = images_meta[0] if images_meta else {}

        if not all_items:
            return jsonify({
                "status": "no_food_detected",
                "saved": False,
                "message": (
                    "No distinct food items were confidently detected. "
                    "Please upload clearer photos, enter food names in text format, or add items manually below."
                ),
                "meal_name": custom_meal_name or "Analyzed Meal",
                "meal_type": meal_type,
                "dietary_preference": dietary_preference,
                "servings": round(servings, 2),
                "description": description,
                "food_text": food_text or None,
                "image_path": primary_img.get("image_path", ""),
                "annotated_image_path": primary_img.get("annotated_image_path"),
                "image_width": primary_img.get("image_width"),
                "image_height": primary_img.get("image_height"),
                "images": images_meta,
                "items": [],
                "totals": totals,
            }), 200

        default_name = ", ".join(it["food_name"] for it in all_items[:3])
        if len(all_items) > 3:
            default_name += f" +{len(all_items) - 3} more"
        meal_name = custom_meal_name or default_name

        saved_meal = None
        if auto_save:
            saved_meal = _persist_meal_record(
                user_id=user.id,
                meal_name=meal_name,
                meal_type=meal_type,
                dietary_preference=dietary_preference,
                servings=servings,
                description=description,
                images_meta=images_meta,
                items=all_items,
                totals=totals,
            )

        payload = {
            "status": "success",
            "saved": bool(saved_meal),
            "id": saved_meal.id if saved_meal else None,
            "message": (
                f"Analyzed {len(all_items)} food item(s)"
                + (f" across {len(images_meta)} image(s)" if images_meta else " from text input")
                + "."
            ),
            "meal_name": meal_name,
            "meal_type": meal_type,
            "dietary_preference": dietary_preference,
            "servings": round(servings, 2),
            "description": description,
            "food_text": food_text or None,
            "image_path": primary_img.get("image_path", ""),
            "annotated_image_path": primary_img.get("annotated_image_path"),
            "image_width": primary_img.get("image_width"),
            "image_height": primary_img.get("image_height"),
            "images": images_meta,
            "items": saved_meal.to_dict(include_items=True)["items"] if saved_meal else all_items,
            "totals": totals,
            "analyzed_at": saved_meal.analyzed_at.isoformat() if saved_meal else datetime.now(timezone.utc).isoformat(),
        }
        return jsonify(payload), 200
    except ValueError as exc:
        return jsonify({"error": str(exc)}), 400
    except Exception as exc:
        current_app.logger.exception("Food analysis pipeline error: %s", exc)
        return jsonify({"error": f"AI analysis failed: {str(exc)}"}), 500


@food_bp.route("/recalculate", methods=["POST"])
@token_required
def recalculate_nutrition():
    data = request.get_json(silent=True) or {}
    raw_items = data.get("items")
    if not isinstance(raw_items, list):
        return jsonify({"error": "Request body must contain an 'items' list."}), 400

    items, totals = _recompute_items(raw_items)
    return jsonify({
        "items": items,
        "totals": totals,
    }), 200


@food_bp.route("/history", methods=["GET", "POST"])
@token_required
def meal_history():
    user = g.current_user

    if request.method == "POST":
        data = request.get_json(silent=True) or {}
        image_path = (data.get("image_path") or "").strip()
        raw_images = data.get("images")
        images_meta: list[dict] = raw_images if isinstance(raw_images, list) else []
        if not image_path and images_meta:
            image_path = (images_meta[0].get("image_path") or "").strip()

        if not images_meta and image_path:
            images_meta = [{
                "image_index": 0,
                "filename": image_path.split("/")[-1],
                "image_path": image_path,
                "annotated_image_path": data.get("annotated_image_path"),
                "image_width": data.get("image_width"),
                "image_height": data.get("image_height"),
            }]

        raw_items = data.get("items") or []
        if not isinstance(raw_items, list) or len(raw_items) == 0:
            return jsonify({"error": "At least one food item is required to save the meal."}), 400

        items, totals = _recompute_items(raw_items)
        if not items:
            return jsonify({"error": "No valid food items provided."}), 400

        default_meal_name = ", ".join(it["food_name"] for it in items[:3])
        if len(items) > 3:
            default_meal_name += f" +{len(items) - 3} more"

        meal_name = (data.get("meal_name") or "").strip() or default_meal_name
        meal_type = _normalize_meal_type(data.get("meal_type"))
        dietary_preference = _normalize_dietary(data.get("dietary_preference"))
        description = (data.get("description") or "").strip() or None
        notes = (data.get("notes") or "").strip() or None
        try:
            servings = max(0.1, float(data.get("servings", 1.0) or 1.0))
        except (TypeError, ValueError):
            servings = 1.0

        meal = _persist_meal_record(
            user_id=user.id,
            meal_name=meal_name,
            meal_type=meal_type,
            dietary_preference=dietary_preference,
            servings=servings,
            description=description,
            images_meta=images_meta,
            items=items,
            totals=totals,
            notes=notes,
        )
        return jsonify({
            "message": "Meal analysis saved to history.",
            "meal": meal.to_dict(include_items=True),
        }), 201

    # GET meal history strictly for current authenticated user
    query = MealAnalysis.query.filter_by(user_id=user.id)

    search_q = (request.args.get("q") or "").strip().lower()
    meal_type_filter = (request.args.get("meal_type") or "").strip()
    start_date = (request.args.get("start_date") or "").strip()
    end_date = (request.args.get("end_date") or "").strip()

    if meal_type_filter and meal_type_filter.lower() != "all":
        if meal_type_filter.lower() in ("snack", "snacks"):
            query = query.filter(MealAnalysis.meal_type.in_(["Snack", "Snacks"]))
        else:
            query = query.filter(MealAnalysis.meal_type == _normalize_meal_type(meal_type_filter))

    if start_date:
        try:
            dt_start = datetime.strptime(start_date, "%Y-%m-%d").replace(tzinfo=timezone.utc)
            query = query.filter(MealAnalysis.analyzed_at >= dt_start)
        except ValueError:
            return jsonify({"error": "Invalid start_date format. Use YYYY-MM-DD."}), 400

    if end_date:
        try:
            dt_end = datetime.strptime(end_date, "%Y-%m-%d").replace(
                hour=23, minute=59, second=59, tzinfo=timezone.utc
            )
            query = query.filter(MealAnalysis.analyzed_at <= dt_end)
        except ValueError:
            return jsonify({"error": "Invalid end_date format. Use YYYY-MM-DD."}), 400

    meals = query.order_by(MealAnalysis.analyzed_at.desc()).all()

    if search_q:
        meals = [
            m for m in meals
            if search_q in m.meal_name.lower()
            or (m.description and search_q in m.description.lower())
            or any(search_q in item.food_name.lower() for item in m.items)
        ]

    return jsonify({
        "meals": [m.to_dict(include_items=True) for m in meals],
        "count": len(meals),
    }), 200


@food_bp.route("/history/<int:meal_id>", methods=["GET", "PUT", "DELETE"])
@token_required
def meal_history_detail(meal_id: int):
    user = g.current_user
    meal = MealAnalysis.query.filter_by(id=meal_id, user_id=user.id).first()
    if not meal:
        return jsonify({"error": "Meal analysis record not found."}), 404

    if request.method == "GET":
        return jsonify({"meal": meal.to_dict(include_items=True)}), 200

    if request.method == "DELETE":
        db.session.delete(meal)
        db.session.commit()
        return jsonify({"message": "Meal analysis deleted successfully."}), 200

    # PUT: update items/name/type/servings/dietary/description and persist recalculated totals
    data = request.get_json(silent=True) or {}
    if "meal_name" in data and (data["meal_name"] or "").strip():
        meal.meal_name = data["meal_name"].strip()[:180]
    if "meal_type" in data and (data["meal_type"] or "").strip():
        meal.meal_type = _normalize_meal_type(data["meal_type"])
    if "dietary_preference" in data and (data["dietary_preference"] or "").strip():
        meal.dietary_preference = _normalize_dietary(data["dietary_preference"])
    if "description" in data:
        meal.description = (data["description"] or "").strip() or None
    if "servings" in data and data["servings"] is not None:
        try:
            meal.servings = round(max(0.1, float(data["servings"])), 2)
        except (TypeError, ValueError):
            pass
    if "notes" in data:
        meal.notes = (data["notes"] or "").strip() or None

    if isinstance(data.get("items"), list):
        items, totals = _recompute_items(data["items"])
        if not items:
            return jsonify({"error": "Meal must contain at least one food item."}), 400
        MealItem.query.filter_by(meal_id=meal.id).delete()
        for item in items:
            bbox = item.get("bbox")
            nut = item["nutrition"]
            db.session.add(MealItem(
                meal_id=meal.id,
                food_name=item["food_name"],
                canonical_key=item["canonical_key"],
                detector_label=item.get("detector_label"),
                classifier_label=item.get("classifier_label"),
                source_image_index=int(item.get("source_image_index", 0) or 0),
                source_image_name=item.get("source_image_name"),
                source_image_path=item.get("source_image_path"),
                source_annotated_path=item.get("source_annotated_path"),
                crop_image_path=item.get("crop_image_path"),
                bbox_x1=bbox[0] if bbox and len(bbox) == 4 else None,
                bbox_y1=bbox[1] if bbox and len(bbox) == 4 else None,
                bbox_x2=bbox[2] if bbox and len(bbox) == 4 else None,
                bbox_y2=bbox[3] if bbox and len(bbox) == 4 else None,
                confidence=item["confidence"],
                low_confidence=item["low_confidence"],
                is_manual=item["is_manual"],
                is_corrected=item["is_corrected"],
                portion_grams=item["portion_grams"],
                servings=item.get("servings", 1.0),
                portion_method=item["portion_method"],
                nutrition_source=item["nutrition_source"],
                is_verified_nutrition=item["is_verified_nutrition"],
                calories=nut["calories"],
                protein=nut["protein"],
                carbs=nut["carbs"],
                fat=nut["fat"],
                fiber=nut["fiber"],
                sugar=nut["sugar"],
            ))
        meal.total_calories = totals["calories"]
        meal.total_protein = totals["protein"]
        meal.total_carbs = totals["carbs"]
        meal.total_fat = totals["fat"]
        meal.total_fiber = totals["fiber"]
        meal.total_sugar = totals["sugar"]

    db.session.commit()
    return jsonify({
        "message": "Meal analysis updated successfully.",
        "meal": meal.to_dict(include_items=True),
    }), 200
