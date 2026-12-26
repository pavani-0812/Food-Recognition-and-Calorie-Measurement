import os
from flask import current_app
from app.ai.classification import FoodClassifier
from app.ai.detection import FoodDetector, compute_iou, containment_ratio
from app.ai.preprocessing import (
    extract_crop_and_save,
    preprocess_for_detection,
    render_annotated_image,
    validate_and_prepare_image,
)
from app.nutrition.calculator import (
    calculate_item_nutrition,
    calculate_meal_totals,
    estimate_portion_grams,
)
from app.nutrition.food_database import lookup_food

_DETECTOR_SINGLETON: FoodDetector | None = None
_CLASSIFIER_SINGLETON: FoodClassifier | None = None


def get_ai_models() -> tuple[FoodDetector, FoodClassifier]:
    global _DETECTOR_SINGLETON, _CLASSIFIER_SINGLETON
    if _DETECTOR_SINGLETON is None:
        _DETECTOR_SINGLETON = FoodDetector(
            indian_model_path=current_app.config["FOOD_DETECTOR_MODEL"],
            world_model_path=current_app.config["GENERAL_FOOD_DETECTOR_MODEL"],
            instance_dir=current_app.config["INSTANCE_DIR"],
        )
    if _CLASSIFIER_SINGLETON is None:
        _CLASSIFIER_SINGLETON = FoodClassifier(
            weights_path=current_app.config["FOOD_CLASSIFIER_MODEL"],
            indian_weights_path=current_app.config.get("INDIAN_FOOD_CLASSIFIER_MODEL"),
        )
    return _DETECTOR_SINGLETON, _CLASSIFIER_SINGLETON


def _deduplicate_classified_items(candidates: list[dict], max_items: int = 10) -> list[dict]:
    """
    Remove overlapping duplicate detections after classification:
    - Higher-confidence predictions win.
    - Drop heavily overlapping boxes (IoU > 0.45).
    - Drop same-food overlapping/contained duplicates (IoU > 0.15 or containment > 0.45).
    """
    candidates.sort(key=lambda c: -c["confidence"])
    kept: list[dict] = []
    for cand in candidates:
        bx = cand["bbox"]
        ck = cand.get("canonical_key") or cand["food_name"]
        duplicate = False
        for existing in kept:
            ex_bx = existing["bbox"]
            iou = compute_iou(bx, ex_bx)
            if iou > 0.45:
                duplicate = True
                break
            ex_ck = existing.get("canonical_key") or existing["food_name"]
            if ck == ex_ck and (
                iou > 0.15
                or containment_ratio(bx, ex_bx) > 0.45
                or containment_ratio(ex_bx, bx) > 0.45
            ):
                duplicate = True
                break
        if not duplicate:
            kept.append(cand)
        if len(kept) >= max_items:
            break
    return kept


def run_food_analysis_pipeline(
    raw_image_bytes: bytes,
    portion_grams_override: float | None = None,
    servings: float = 1.0,
    dietary_preference: str = "Other",
    source_image_index: int = 0,
    source_image_name: str = "meal.jpg",
) -> dict:
    """
    Execute the full 10-step AI food recognition and nutritional estimation pipeline:
    1. Validate uploaded image (Pillow)
    2. Preprocess with OpenCV (bilateral filter + LAB CLAHE)
    3. Run YOLO food region proposal detection
    4. Extract bounding box food regions
    5. Classify each region with CLIP ViT-B/32 + MobileNetV2 ensemble
    6. Reject non-food regions and deduplicate overlapping boxes
    7. Compute confidence scores & low-confidence warnings
    8. Estimate portion sizes in grams (or apply user-specified portion & servings)
    9. Retrieve per-100g USDA/reference nutrition and scale
    10. Calculate combined meal nutrition totals
    """
    upload_folder = current_app.config["UPLOAD_FOLDER"]
    crops_folder = current_app.config["CROPS_FOLDER"]
    annotated_folder = current_app.config["ANNOTATED_FOLDER"]
    conf_thresh = current_app.config.get("DETECTION_CONFIDENCE_THRESHOLD", 0.09)
    low_conf_thresh = current_app.config.get("LOW_CONFIDENCE_WARNING_THRESHOLD", 0.50)

    # Step 1 & 2
    saved_path, rgb_image, width, height = validate_and_prepare_image(raw_image_bytes, upload_folder)
    preprocessed_bgr = preprocess_for_detection(rgb_image)
    saved_url = f"/uploads/{os.path.basename(saved_path)}"

    # Step 3
    detector, classifier = get_ai_models()
    detections = detector.detect(preprocessed_bgr, conf_threshold=conf_thresh)

    if not detections:
        return {
            "status": "no_food_detected",
            "message": (
                f"No distinct food items were confidently detected in {source_image_name}. "
                "Please upload a clearer photo or add food items manually."
            ),
            "image_index": source_image_index,
            "filename": source_image_name,
            "image_path": saved_url,
            "annotated_image_path": None,
            "image_width": width,
            "image_height": height,
            "items": [],
            "totals": calculate_meal_totals([]),
        }

    # Steps 4 - 6: Crop in-memory, classify with CLIP + MobileNetV2, filter non-food & duplicates
    from PIL import Image as PILImage

    classified_candidates: list[dict] = []
    for det in detections:
        x1, y1, x2, y2 = det["bbox"]
        bw, bh = max(1.0, x2 - x1), max(1.0, y2 - y1)
        cx1 = max(0, int(round(x1 - bw * 0.04)))
        cy1 = max(0, int(round(y1 - bh * 0.04)))
        cx2 = min(width, int(round(x2 + bw * 0.04)))
        cy2 = min(height, int(round(y2 + bh * 0.04)))
        crop_np = rgb_image[cy1:cy2, cx1:cx2]
        crop_pil = PILImage.fromarray(crop_np if crop_np.size > 0 else rgb_image)

        cls_result = classifier.classify_crop(
            crop_pil,
            detector_label=det["detector_label"],
            detector_confidence=det["detector_confidence"],
            dietary_preference=dietary_preference,
        )
        if cls_result.get("is_non_food"):
            continue
        if det["detector_label"] in ("plate", "bowl", "food") and cls_result["confidence"] < 0.25:
            continue

        canonical_key, db_entry = lookup_food(cls_result["food_name"])
        classified_candidates.append({
            "bbox": det["bbox"],
            "cls_result": cls_result,
            "canonical_key": canonical_key,
            "db_entry": db_entry,
            "confidence": cls_result["confidence"],
            "food_name": db_entry["display_name"] if db_entry else cls_result["food_name"],
        })

    kept_candidates = _deduplicate_classified_items(classified_candidates)
    if not kept_candidates:
        return {
            "status": "no_food_detected",
            "message": (
                f"No distinct food items were confidently detected in {source_image_name}. "
                "Please upload a clearer photo or add food items manually."
            ),
            "image_index": source_image_index,
            "filename": source_image_name,
            "image_path": saved_url,
            "annotated_image_path": None,
            "image_width": width,
            "image_height": height,
            "items": [],
            "totals": calculate_meal_totals([]),
        }

    # Steps 7 - 9: Persist crops and compute portion + nutrition
    analyzed_items: list[dict] = []
    use_override = portion_grams_override is not None and portion_grams_override > 0
    for cand in kept_candidates:
        bbox = cand["bbox"]
        cls_result = cand["cls_result"]
        db_entry = cand["db_entry"]

        _, crop_filename = extract_crop_and_save(rgb_image, bbox, crops_folder)
        food_name = cand["food_name"]
        if portion_grams_override is not None and portion_grams_override > 0:
            base_grams = float(portion_grams_override)
        else:
            base_grams, _ = estimate_portion_grams(bbox, width, height, db_entry)

        nut_result = calculate_item_nutrition(
            food_name=food_name,
            portion_grams=base_grams,
            servings=servings,
            bbox=bbox,
            img_width=width,
            img_height=height,
            user_portion_override=use_override,
        )

        confidence = cls_result["confidence"]
        analyzed_items.append({
            "food_name": nut_result["food_name"],
            "canonical_key": nut_result["canonical_key"],
            "detector_label": cls_result["detector_label"],
            "classifier_label": cls_result["classifier_label"],
            "top_predictions": cls_result["top_predictions"],
            "source_image_index": source_image_index,
            "source_image_name": source_image_name,
            "source_image_path": saved_url,
            "crop_image_path": f"/uploads/crops/{crop_filename}",
            "bbox": [round(v, 1) for v in bbox],
            "confidence": confidence,
            "low_confidence": confidence < low_conf_thresh,
            "is_manual": False,
            "is_corrected": False,
            "portion_grams": nut_result["portion_grams"],
            "servings": nut_result["servings"],
            "effective_grams": nut_result["effective_grams"],
            "portion_method": nut_result["portion_method"],
            "nutrition_source": nut_result["nutrition_source"],
            "is_verified_nutrition": nut_result["is_verified_nutrition"],
            "nutrition": nut_result["nutrition"],
        })

    # Render annotated image with OpenCV
    annotated_filename = render_annotated_image(rgb_image, analyzed_items, annotated_folder)
    annotated_url = f"/uploads/annotated/{annotated_filename}"
    for item in analyzed_items:
        item["source_annotated_path"] = annotated_url

    # Step 10
    totals = calculate_meal_totals(analyzed_items)

    return {
        "status": "success",
        "message": f"Detected and analyzed {len(analyzed_items)} food item(s) in {source_image_name}.",
        "image_index": source_image_index,
        "filename": source_image_name,
        "image_path": saved_url,
        "annotated_image_path": annotated_url,
        "image_width": width,
        "image_height": height,
        "items": analyzed_items,
        "totals": totals,
    }
