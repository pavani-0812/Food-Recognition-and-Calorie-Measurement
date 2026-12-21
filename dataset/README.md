# NutriVision Datasets & Pretrained Weights

- **Object Detection (`models/food_detector/`)**:
  - `yolov8_indian_food.pt` (from `Hiren2386/yolov8-Indian-food-detection`)
  - `yolov8s-worldv2.pt` (Ultralytics YOLO-World open-vocabulary food region detector)
- **Food Classification (`models/food_classifier/`)**:
  - `mobilenet_v2_food101.bin` (from `AlexKoff88/mobilenet_v2_food101`, Torchvision MobileNetV2 fine-tuned on Food-101, 76.35% top-1 accuracy)
- **Nutritional Reference (`backend/app/nutrition/food_database.py`)**:
  - Verified USDA FoodData Central per-100g records (with FDC IDs) paired with standardized composite meal entries.
- **Sample Multi-Food Test Images (`dataset/sample_images/`)**:
  - `indian_thali.jpg`
  - `chicken_rice_salad.jpg`
  - `breakfast_plate.jpg`
