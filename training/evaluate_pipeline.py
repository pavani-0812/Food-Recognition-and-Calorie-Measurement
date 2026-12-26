"""
End-to-End NutriVision Pipeline Benchmark & Nutrition Evaluation Script.

Measures multi-food detection counts, classification confidence, latency per meal,
and verified vs. estimated nutritional output across `dataset/sample_images/`.
"""

import json
import os
import sys
import time

BASE_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
BACKEND_DIR = os.path.join(BASE_DIR, "backend")
sys.path.insert(0, BACKEND_DIR)

from app import create_app
from app.ai.pipeline import get_ai_models, run_food_analysis_pipeline

ARTIFACTS_DIR = os.path.join(os.path.dirname(__file__), "artifacts")
SAMPLE_DIR = os.path.join(BASE_DIR, "dataset", "sample_images")


def main() -> None:
    app = create_app()
    os.makedirs(ARTIFACTS_DIR, exist_ok=True)

    with app.app_context():
        detector, classifier = get_ai_models()
        detector.warm_up()
        classifier.warm_up()

        records = []
        sample_files = sorted(
            f for f in os.listdir(SAMPLE_DIR) if f.lower().endswith((".jpg", ".jpeg", ".png"))
        )
        for fname in sample_files:
            fpath = os.path.join(SAMPLE_DIR, fname)
            with open(fpath, "rb") as f:
                raw_bytes = f.read()

            pref = "Vegetarian" if "thali" in fname.lower() else "Non-Vegetarian"
            t0 = time.perf_counter()
            res = run_food_analysis_pipeline(
                raw_image_bytes=raw_bytes,
                dietary_preference=pref,
                source_image_name=fname,
            )
            elapsed_ms = round((time.perf_counter() - t0) * 1000.0, 1)

            items = res.get("items", [])
            avg_conf = (
                round(sum(i["confidence"] for i in items) / len(items), 4) if items else 0.0
            )
            records.append({
                "image": fname,
                "latency_ms": elapsed_ms,
                "detected_items": len(items),
                "avg_confidence": avg_conf,
                "totals": res.get("totals"),
                "items": [
                    {
                        "food_name": i["food_name"],
                        "confidence": i["confidence"],
                        "portion_grams": i["portion_grams"],
                        "calories": i["nutrition"]["calories"],
                        "is_verified_nutrition": i["is_verified_nutrition"],
                    }
                    for i in items
                ],
            })
            print(
                f"{fname}: {len(items)} items | avg_conf={avg_conf:.3f} | "
                f"kcal={res['totals']['calories']} | latency={elapsed_ms} ms"
            )

        out_path = os.path.join(ARTIFACTS_DIR, "pipeline_benchmark.json")
        with open(out_path, "w", encoding="utf-8") as f:
            json.dump({"benchmarks": records}, f, indent=2)
        print(f"Saved pipeline benchmark to {out_path}")


if __name__ == "__main__":
    main()
