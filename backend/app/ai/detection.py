import os
import threading
import numpy as np


# Concise food + dish region proposal vocabulary for YOLOWorld.
# Fine-grained food recognition is handled by the CLIP + MobileNetV2 ensemble.
FOOD_VOCABULARY = [
    "food", "rice", "curry", "dal", "paneer", "egg", "fried egg", "boiled egg",
    "omelette", "chapati", "naan", "bread", "toast", "bacon", "chicken",
    "salad", "beans", "cucumber", "tomato", "broccoli", "potato",
    "pizza", "burger", "fries", "pasta", "noodles", "sushi", "steak", "fish",
    "soup", "samosa", "idli", "dosa", "yogurt", "cake", "bowl", "plate",
]


def compute_iou(box_a: list[float], box_b: list[float]) -> float:
    ax1, ay1, ax2, ay2 = box_a
    bx1, by1, bx2, by2 = box_b
    ix1, iy1 = max(ax1, bx1), max(ay1, by1)
    ix2, iy2 = min(ax2, bx2), min(ay2, by2)
    inter = max(0.0, ix2 - ix1) * max(0.0, iy2 - iy1)
    if inter <= 0.0:
        return 0.0
    area_a = max(1.0, (ax2 - ax1) * (ay2 - ay1))
    area_b = max(1.0, (bx2 - bx1) * (by2 - by1))
    return inter / (area_a + area_b - inter)


def containment_ratio(inner: list[float], outer: list[float]) -> float:
    """Fraction of inner box covered by outer box."""
    ax1, ay1, ax2, ay2 = inner
    bx1, by1, bx2, by2 = outer
    ix1, iy1 = max(ax1, bx1), max(ay1, by1)
    ix2, iy2 = min(ax2, bx2), min(ay2, by2)
    inter = max(0.0, ix2 - ix1) * max(0.0, iy2 - iy1)
    inner_area = max(1.0, (ax2 - ax1) * (ay2 - ay1))
    return inter / inner_area


class FoodDetector:
    """
    Two-model food region proposal detector:
    1. YOLOWorld open-vocabulary detector configured for multi-food & plate regions.
    2. Custom-trained YOLOv8 Indian Food detector (yolov8_indian_food.pt).
    """

    def __init__(self, indian_model_path: str, world_model_path: str, instance_dir: str):
        self.indian_model_path = indian_model_path
        self.world_model_path = world_model_path
        self.instance_dir = instance_dir
        self._lock = threading.Lock()
        self._indian_model = None
        self._world_model = None

    def _ensure_loaded(self) -> None:
        if self._world_model is not None or self._indian_model is not None:
            return
        with self._lock:
            if self._world_model is not None or self._indian_model is not None:
                return
            os.makedirs(self.instance_dir, exist_ok=True)
            os.environ.setdefault("YOLO_CONFIG_DIR", self.instance_dir)
            from ultralytics import YOLO, YOLOWorld

            if os.path.isfile(self.world_model_path):
                world = YOLOWorld(self.world_model_path)
                world.set_classes(FOOD_VOCABULARY)
                self._world_model = world

            if os.path.isfile(self.indian_model_path):
                self._indian_model = YOLO(self.indian_model_path)

            if self._world_model is None and self._indian_model is None:
                raise RuntimeError(
                    "No food detection model weights found. Ensure food_detector weights exist."
                )

    def warm_up(self) -> None:
        self._ensure_loaded()

    def detect(
        self,
        bgr_image: np.ndarray,
        conf_threshold: float = 0.09,
        max_items: int = 16,
    ) -> list[dict]:
        """
        Detect food region proposals in a preprocessed BGR image.
        Class-aware NMS preserves distinct adjacent/overlapping items for downstream
        CLIP + MobileNetV2 classification and deduplication.
        """
        self._ensure_loaded()
        img_h, img_w = bgr_image.shape[:2]
        img_area = float(img_w * img_h)
        candidates: list[dict] = []

        if self._world_model is not None:
            res_world = self._world_model.predict(
                bgr_image,
                conf=conf_threshold,
                iou=0.50,
                agnostic_nms=False,
                verbose=False,
            )[0]
            for box in (res_world.boxes or []):
                x1, y1, x2, y2 = [float(v) for v in box.xyxy[0].tolist()]
                area = max(0.0, (x2 - x1) * (y2 - y1))
                if area < img_area * 0.015:
                    continue
                cls_id = int(box.cls[0])
                label = self._world_model.names.get(cls_id, "food")
                conf = float(box.conf[0])
                candidates.append({
                    "bbox": [x1, y1, x2, y2],
                    "detector_label": label,
                    "detector_confidence": conf,
                    "detector_source": "YOLOWorld-Food",
                })

        if self._indian_model is not None:
            res_ind = self._indian_model.predict(
                bgr_image,
                conf=0.22,
                iou=0.50,
                verbose=False,
            )[0]
            for box in (res_ind.boxes or []):
                x1, y1, x2, y2 = [float(v) for v in box.xyxy[0].tolist()]
                area = max(0.0, (x2 - x1) * (y2 - y1))
                if area < img_area * 0.015:
                    continue
                cls_id = int(box.cls[0])
                label = self._indian_model.names.get(cls_id, "food")
                conf = float(box.conf[0])
                candidates.append({
                    "bbox": [x1, y1, x2, y2],
                    "detector_label": label,
                    "detector_confidence": conf,
                    "detector_source": "YOLOv8-FoodDetector",
                })

        if not candidates:
            return []

        # Deduplicate near-identical boxes (IoU > 0.72), preferring non-container specific boxes
        candidates.sort(
            key=lambda d: (
                1 if d["detector_label"] in ("plate", "bowl", "food") else 0,
                -d["detector_confidence"],
            )
        )
        deduped: list[dict] = []
        for cand in candidates:
            if any(compute_iou(cand["bbox"], k["bbox"]) > 0.72 for k in deduped):
                continue
            deduped.append(cand)

        # Suppress container/plate boxes (>35% image or labeled 'plate'/'bowl') that enclose >=2 smaller boxes
        final_boxes: list[dict] = []
        for idx, box_item in enumerate(deduped):
            bx = box_item["bbox"]
            box_area = max(1.0, (bx[2] - bx[0]) * (bx[3] - bx[1]))
            is_container = box_item["detector_label"] in ("plate", "bowl") or (box_area / img_area > 0.45)
            if is_container:
                enclosed_count = sum(
                    1
                    for j, other in enumerate(deduped)
                    if j != idx
                    and ((other["bbox"][2] - other["bbox"][0]) * (other["bbox"][3] - other["bbox"][1])) < box_area * 0.75
                    and containment_ratio(other["bbox"], bx) > 0.65
                )
                if enclosed_count >= 2:
                    continue
            final_boxes.append(box_item)

        return final_boxes[:max_items]
