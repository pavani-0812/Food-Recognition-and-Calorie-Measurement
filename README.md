# NutriVision – AI-Based Food Recognition & Nutritional Analysis System

NutriVision is a full-stack web application that detects **multiple food items across one or multiple uploaded meal images** (and/or parses **text-format food inputs**), classifies each food item, estimates portion sizes in grams and servings, computes per-item and total meal nutrition from USDA FoodData Central and reference compositions, and tracks daily/weekly nutritional intake.

## Architecture & Tech Stack

- **Frontend**: React 18, Vite, React Router, Tailwind CSS, Recharts, Lucide Icons
- **Backend**: Python 3.10+, Flask, Flask-CORS, SQLAlchemy ORM, SQLite, Werkzeug + PyJWT
- **AI / Computer Vision & Text Pipeline**:
  1. **Pillow + OpenCV (`app/ai/preprocessing.py`)**: Validates uploaded images (JPG, JPEG, PNG), normalizes EXIF orientation and resolution, applies bilateral denoising & gentle LAB CLAHE lighting normalization, extracts padded food crops, and draws annotated bounding boxes.
  2. **Multi-Food Object Detection (`app/ai/detection.py`)**: Combines open-vocabulary `YOLOWorld` (`yolov8s-worldv2.pt`) and custom-trained `YOLOv8` Indian Food Detector (`yolov8_indian_food.pt`) with class-aware region proposals and container-box suppression.
  3. **Hybrid Food Classification (`app/ai/classification.py`)**: Ensembles `CLIP ViT-B/32` multi-prompt zero-shot recognition with PyTorch `MobileNetV2` (`mobilenet_v2_food101.bin`, trained on Food-101), filters out non-food detections, and flags low-confidence items (`< 50%`) for review.
  4. **Text Meal Parser (`app/nutrition/text_parser.py`)**: Parses natural-language meal inputs (e.g., `"2 boiled eggs, 150g steamed rice, 1 bowl dal, 2 chapati"`) with quantity and gram extraction.
  5. **Portion Estimation & Nutrition Engine (`app/nutrition/calculator.py`, `app/nutrition/food_database.py`)**: Estimates serving size in grams from bounding-box area or user-specified grams & servings, and scales per-100g USDA FoodData Central / reference values.

## Project Structure

```text
nutrivision/
  backend/
    app/
      ai/               # preprocessing.py, detection.py, classification.py, pipeline.py
      models/           # SQLAlchemy User, PasswordResetToken, MealAnalysis, MealItem
      nutrition/        # food_database.py, calculator.py, text_parser.py
      routes/           # auth.py, food.py, nutrition.py
      utils/            # auth_helpers.py
    instance/           # SQLite DB & Ultralytics config (gitignored)
    uploads/            # Saved meal images, crops, and annotated outputs (gitignored)
    config.py
    requirements.txt
    run.py
  frontend/
    src/
      components/       # ProtectedRoute, NutritionCharts, FoodAnalysisResultsView, PasswordStrengthChecklist
      hooks/            # useAuth
      layouts/          # DashboardLayout
      pages/            # Login, Register, Dashboard, AnalyzeFood, Results, History, HistoryDetail, Insights, Profile
      services/         # api.js
      styles/           # index.css
  models/
    food_detector/      # yolov8_indian_food.pt (6.2 MB), yolov8s-worldv2.pt (25.9 MB)
    food_classifier/    # mobilenet_v2_food101.bin (19.1 MB), mobilenet_v2_indian20.pth (10.5 MB)
  training/
    prepare_dataset.py  # Downloads & extracts rajistics/indian_food_images (20 classes)
    train_mobilenetv2.py # Two-stage PyTorch MobileNetV2 transfer learning & metrics
    train_yolo_food.py  # YOLOv8 multi-food bounding box fine-tuning (GPU/Colab)
    evaluate_pipeline.py # End-to-end multi-food detection & nutrition benchmark
    artifacts/          # training_curves.png, confusion_matrix.png, evaluation_report.json
  dataset/
    sample_images/      # Multi-food test meal photos
  start_nutrivision.bat
```

## Model Training & Evaluation Results

### Custom Fine-Tuned Classifier (`MobileNetV2-Indian20`)

Trained locally with two-stage PyTorch transfer learning ([train_mobilenetv2.py](training/train_mobilenetv2.py)) on the 20-class `rajistics/indian_food_images` dataset (**5,328** training images, **941** held-out test images):

- **Stage 1 (2 epochs):** Frozen ImageNet backbone, trained custom Dropout + 2-layer MLP head (`lr=1.5e-3`, AdamW, label smoothing `0.05`) → `80.34%` Top-1 validation accuracy.
- **Stage 2 (4 epochs):** Unfroze upper inverted residual blocks (`features[14:]`) with cosine annealing (`lr=3e-4`) → **`88.31%` Top-1 accuracy**, **`97.45%` Top-5 accuracy**, **`0.8844` Macro F1-score**, and **`35.29 ms` CPU inference latency per crop**.
- Saved artifacts: `models/food_classifier/mobilenet_v2_indian20.pth`, `training/artifacts/training_curves.png`, `training/artifacts/confusion_matrix.png`, and `training/artifacts/evaluation_report.json`.

### End-to-End Multi-Food Benchmark (`evaluate_pipeline.py`)

- **`indian_thali.jpg`**: 6 detected items (`avg_conf = 0.768`), `647.7 kcal` total
- **`chicken_rice_salad.jpg`**: 3 detected items (`avg_conf = 0.702`), `545.3 kcal` total
- **`breakfast_plate.jpg`**: 2 detected items (`avg_conf = 0.842`), `548.0 kcal` total

## Setup & Running Locally (Windows)

### 1. Backend Setup

```powershell
cd nutrivision\backend
python -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt
python run.py
```

The Flask API starts on `http://127.0.0.1:5055` (note: on first run, CLIP `ViT-B/32` downloads and caches automatically in `~/.cache/clip`).

### 2. Frontend Setup

```powershell
cd nutrivision\frontend
npm install
npm run dev
```

The Vite React dev server starts on `http://127.0.0.1:5175` and proxies `/api/*` and `/uploads/*` requests to Flask on port `5055`.

### Quick Launch on Windows

Double-click or run `start_nutrivision.bat` from `nutrivision\` to launch both servers and open `http://127.0.0.1:5175`.

## API Endpoints

- `POST /api/auth/register` — Register user account (enforces strong password rules)
- `POST /api/auth/login` — Authenticate and receive JWT token
- `POST /api/auth/logout` — Logout confirmation
- `GET /api/auth/profile` / `PUT /api/auth/profile` — Get or update profile & daily targets
- `POST /api/auth/forgot-password` / `POST /api/auth/verify-reset-token` / `POST /api/auth/reset-password` — OTP/token-verified password recovery
- `POST /api/food/analyze` — Run multi-image AI recognition and/or text-format meal analysis (auto-saves to history)
- `POST /api/food/recalculate` — Recalculate item & total nutrition after user edits
- `POST /api/food/history` / `GET /api/food/history` — Save or query per-user meal history
- `GET /api/food/history/<id>` / `PUT /api/food/history/<id>` / `DELETE /api/food/history/<id>` — View, update, or delete a saved meal
- `GET /api/nutrition/foods` — Search verified/reference food composition database
- `GET /api/nutrition/daily` — Today's calorie & macronutrient totals
- `GET /api/nutrition/weekly` — 7-day nutritional trends & meal-wise calorie distribution

> **Disclaimer**: NutriVision nutritional figures are automated estimates intended for informational meal tracking only, not medical advice or dietary prescriptions.
