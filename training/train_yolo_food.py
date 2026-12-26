"""
YOLOv8 Multi-Food Object Detection Fine-Tuning Script (Colab GPU / Local).

Usage (e.g., on Google Colab T4 GPU with a YOLO-format food dataset such as
UECFood256, FoodSeg103, or Roboflow multi-food plate annotations):
    python training/train_yolo_food.py --data path/to/food_data.yaml --epochs 50 --imgsz 640

Automatically validates mAP@50, mAP@50-95, Precision, and Recall, and copies the
best weights into `models/food_detector/custom_food_yolov8.pt`.
"""

import argparse
import os
import shutil

BASE_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
DEFAULT_EXPORT_PATH = os.path.join(BASE_DIR, "models", "food_detector", "custom_food_yolov8.pt")


def main() -> None:
    parser = argparse.ArgumentParser(description="Fine-tune YOLOv8 for multi-food bounding box detection.")
    parser.add_argument("--data", required=True, help="Path to YOLO dataset YAML file (train/val images & labels).")
    parser.add_argument("--base-weights", default="yolov8s.pt", help="Pretrained Ultralytics YOLO weights.")
    parser.add_argument("--epochs", type=int, default=50)
    parser.add_argument("--imgsz", type=int, default=640)
    parser.add_argument("--batch", type=int, default=16)
    parser.add_argument("--device", default="0", help="CUDA device ('0') or 'cpu'.")
    parser.add_argument("--export-path", default=DEFAULT_EXPORT_PATH)
    args = parser.parse_args()

    os.environ.setdefault("YOLO_CONFIG_DIR", os.path.join(BASE_DIR, "backend", "instance"))
    from ultralytics import YOLO

    model = YOLO(args.base_weights)
    results = model.train(
        data=args.data,
        epochs=args.epochs,
        imgsz=args.imgsz,
        batch=args.batch,
        device=args.device,
        project=os.path.join(os.path.dirname(__file__), "runs"),
        name="yolov8_food_detector",
        patience=12,
        cos_lr=True,
        hsv_h=0.015,
        hsv_s=0.5,
        hsv_v=0.4,
        fliplr=0.5,
    )

    metrics = model.val()
    print(
        f"Validation mAP@50: {metrics.box.map50:.4f} | "
        f"mAP@50-95: {metrics.box.map:.4f} | "
        f"Precision: {metrics.box.mp:.4f} | Recall: {metrics.box.mr:.4f}"
    )

    best_pt = os.path.join(str(results.save_dir), "weights", "best.pt")
    if os.path.isfile(best_pt):
        os.makedirs(os.path.dirname(args.export_path), exist_ok=True)
        shutil.copy2(best_pt, args.export_path)
        print(f"Exported best YOLOv8 food detector weights to: {args.export_path}")


if __name__ == "__main__":
    main()
