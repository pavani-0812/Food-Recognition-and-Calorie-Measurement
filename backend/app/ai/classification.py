import os
import threading
from typing import Any, cast
import torch
import torch.nn as nn
import torch.nn.functional as F
import torchvision.models as models
import torchvision.transforms as transforms
from PIL import Image
from app.nutrition.food_database import FOOD101_CLASSES, lookup_food


# Multi-prompt semantic food vocabulary for CLIP ViT-B/32 crop recognition.
# Covers Indian dishes, everyday staples, breakfast items, salads/produce, and global dishes,
# plus explicit non-food classes to filter false plate/water/cutlery detections.
CLIP_FOOD_PROMPTS: list[tuple[str, list[str]]] = [
    ("steamed_rice", ["a close-up of steamed white rice", "a mound or bowl of cooked white rice"]),
    ("fried_rice", ["a plate of fried rice with vegetables"]),
    ("biryani", ["a plate of spiced Indian biryani rice"]),
    ("chicken_curry", ["a bowl or serving of Indian chicken curry with gravy"]),
    ("stir_fried_chicken", ["a plate of stir-fried chicken with bell peppers and onions", "stir-fried chicken pieces with colorful vegetables"]),
    ("butter_chicken", ["a bowl of creamy orange butter chicken curry"]),
    ("dal", ["a bowl of yellow Indian lentil dal soup curry"]),
    ("dal_makhani", ["a bowl of dark creamy dal makhani"]),
    ("vegetable_curry", ["a serving of cooked Indian vegetable curry sabzi or masala"]),
    ("paneer", ["a bowl of Indian paneer cheese curry"]),
    ("chole", ["dark brown spiced chickpea chole masala"]),
    ("chapati", ["folded brown whole wheat Indian chapati roti flatbread", "Indian chapati roti on a thali plate"]),
    ("naan", ["baked white Indian naan flatbread"]),
    ("paratha", ["pan-fried layered Indian paratha flatbread"]),
    ("idli", ["steamed white round South Indian idli"]),
    ("masala_dosa", ["crispy golden rolled South Indian masala dosa"]),
    ("samosa", ["crispy fried triangular Indian samosa"]),
    ("raita", ["a small bowl of yogurt raita with spices"]),
    ("yogurt", ["a small bowl of plain white yogurt or curd"]),
    ("pickle", ["a small spoonful of spicy Indian mango pickle"]),
    ("papad", ["crispy roasted Indian papad"]),
    ("boiled_egg", ["a peeled or halved hard-boiled egg"]),
    ("fried_egg", ["a sunny-side up fried egg with yellow yolk"]),
    ("scrambled_eggs", ["a serving of soft scrambled eggs"]),
    ("omelette", ["a folded cooked egg omelette"]),
    ("bacon", ["crispy brown cooked bacon strips", "fried pork bacon strip"]),
    ("toast", ["golden toasted slice of sandwich bread", "a slice of toasted white or wheat bread"]),
    ("grilled_chicken", ["grilled or roasted chicken breast meat"]),
    ("chicken_wings", ["crispy cooked chicken wings"]),
    ("steak", ["grilled beef steak slice"]),
    ("pork_chop", ["grilled or pan-seared pork chop"]),
    ("grilled_salmon", ["grilled salmon fish fillet"]),
    ("vegetable_salad", ["fresh shredded cabbage and carrot salad", "mixed green leafy vegetable salad"]),
    ("caesar_salad", ["romaine lettuce caesar salad with dressing"]),
    ("greek_salad", ["greek salad with olives tomatoes and feta"]),
    ("cucumber", ["fresh sliced green cucumber rounds"]),
    ("beans", ["cooked chopped green beans stir fry"]),
    ("broccoli", ["steamed green broccoli florets"]),
    ("tomato", ["fresh red sliced or whole tomato"]),
    ("potato", ["cooked or roasted potatoes"]),
    ("corn", ["cooked sweet yellow corn"]),
    ("carrot", ["fresh or cooked orange carrots"]),
    ("avocado", ["sliced green avocado"]),
    ("apple", ["fresh red or green apple"]),
    ("banana", ["peeled or whole yellow banana"]),
    ("orange", ["fresh orange fruit slices"]),
    ("cheese", ["sliced or cubed cheddar cheese"]),
    ("french_fries", ["golden crispy french fries"]),
    ("pizza", ["a slice or whole pizza with melted cheese"]),
    ("hamburger", ["a burger sandwich in a bun"]),
    ("club_sandwich", ["a layered club sandwich"]),
    ("hot_dog", ["a hot dog in a bun"]),
    ("tacos", ["filled Mexican tacos"]),
    ("pasta", ["a bowl of cooked pasta with sauce"]),
    ("spaghetti_bolognese", ["spaghetti pasta with meat tomato sauce"]),
    ("spaghetti_carbonara", ["creamy spaghetti carbonara pasta"]),
    ("noodles", ["stir-fried Asian noodles"]),
    ("ramen", ["a bowl of ramen noodle soup with toppings"]),
    ("pho", ["a bowl of Vietnamese pho noodle soup"]),
    ("pad_thai", ["a plate of stir-fried pad thai noodles"]),
    ("sushi", ["sliced sushi rolls"]),
    ("sashimi", ["fresh raw sashimi fish slices"]),
    ("dumplings", ["steamed or fried dumplings or momos"]),
    ("spring_rolls", ["crispy fried spring rolls"]),
    ("soup", ["a bowl of hot vegetable or lentil soup"]),
    ("pancakes", ["a stack of breakfast pancakes"]),
    ("waffles", ["golden Belgian waffles"]),
    ("french_toast", ["slices of breakfast french toast"]),
    ("donuts", ["glazed or frosted donuts"]),
    ("cheesecake", ["a slice of cheesecake"]),
    ("chocolate_cake", ["a slice of chocolate cake"]),
    ("ice_cream", ["scoops of ice cream"]),
    ("__non_food__", [
        "a glass of clear drinking water",
        "an empty plate or ceramic dish",
        "a wooden or tiled table surface",
        "metal spoon fork knife or napkin",
    ]),
]

NON_VEG_KEYS = {
    "chicken_curry", "stir_fried_chicken", "butter_chicken", "bacon",
    "grilled_chicken", "chicken_wings", "steak", "pork_chop", "grilled_salmon",
    "hamburger", "hot_dog", "pork_chop", "sashimi", "spaghetti_bolognese",
}
EGG_KEYS = {"boiled_egg", "fried_egg", "scrambled_eggs", "omelette", "croque_madame", "eggs_benedict"}


def _humanize_label(raw_label: str) -> str:
    return raw_label.replace("_", " ").strip().title()


class FoodClassifier:
    """
    Hybrid Food Classifier combining:
    1. Custom fine-tuned MobileNetV2-Indian20 (20 Indian & everyday dishes, 88.31% Top-1).
    2. CLIP ViT-B/32 multi-prompt zero-shot visual recognition (broad culinary & staple coverage + non-food rejection).
    3. MobileNetV2 fine-tuned on Food-101 (101 plated dish categories).
    """

    def __init__(self, weights_path: str, indian_weights_path: str | None = None):
        self.weights_path = weights_path
        self.indian_weights_path = indian_weights_path
        self._lock = threading.Lock()
        self._mobilenet = None
        self._indian_mobilenet = None
        self._indian_classes: list[str] = []
        self._clip_model = None
        self._clip_preprocess = None
        self._clip_keys: list[str] = []
        self._clip_text_matrix: torch.Tensor | None = None
        self._transform = transforms.Compose([
            transforms.Resize(256),
            transforms.CenterCrop(224),
            transforms.ToTensor(),
            transforms.Normalize(
                mean=[0.485, 0.456, 0.406],
                std=[0.229, 0.224, 0.225],
            ),
        ])

    def _ensure_loaded(self) -> None:
        if (
            self._mobilenet is not None
            and self._clip_model is not None
            and (not self.indian_weights_path or not os.path.isfile(self.indian_weights_path) or self._indian_mobilenet is not None)
        ):
            return
        with self._lock:
            if self._mobilenet is None:
                if not os.path.isfile(self.weights_path):
                    raise RuntimeError(
                        f"MobileNetV2 weights not found at {self.weights_path}."
                    )
                model = models.mobilenet_v2(num_classes=len(FOOD101_CLASSES))
                checkpoint = torch.load(self.weights_path, map_location="cpu", weights_only=False)
                state_dict = (
                    checkpoint["state_dict"]
                    if isinstance(checkpoint, dict) and "state_dict" in checkpoint
                    else checkpoint
                )
                cleaned = {k.replace("module.", ""): v for k, v in state_dict.items()}
                model.load_state_dict(cleaned)
                model.eval()
                self._mobilenet = model

            if (
                self._indian_mobilenet is None
                and self.indian_weights_path
                and os.path.isfile(self.indian_weights_path)
            ):
                ind_ckpt = torch.load(self.indian_weights_path, map_location="cpu", weights_only=False)
                ind_classes = list(ind_ckpt.get("classes", []))
                if ind_classes:
                    ind_model = models.mobilenet_v2(num_classes=len(ind_classes))
                    ind_model.classifier = nn.Sequential(
                        nn.Dropout(p=0.30),
                        nn.Linear(ind_model.last_channel, 256),
                        nn.ReLU(inplace=True),
                        nn.Dropout(p=0.20),
                        nn.Linear(256, len(ind_classes)),
                    )
                    ind_model.load_state_dict(ind_ckpt["state_dict"])
                    ind_model.eval()
                    self._indian_classes = ind_classes
                    self._indian_mobilenet = ind_model

            if self._clip_model is None:
                import clip

                clip_model, clip_preprocess = clip.load("ViT-B/32", device="cpu")
                clip_model.eval()

                keys: list[str] = []
                embs: list[torch.Tensor] = []
                with torch.no_grad():
                    for key, prompts in CLIP_FOOD_PROMPTS:
                        tok = clip.tokenize(prompts)
                        feat = clip_model.encode_text(tok)
                        feat = feat / feat.norm(dim=-1, keepdim=True)
                        mean_feat = feat.mean(dim=0)
                        mean_feat = mean_feat / mean_feat.norm()
                        keys.append(key)
                        embs.append(mean_feat)

                self._clip_keys = keys
                self._clip_text_matrix = torch.stack(embs)
                self._clip_preprocess = clip_preprocess
                self._clip_model = clip_model

    def warm_up(self) -> None:
        self._ensure_loaded()

    def classify_crop(
        self,
        crop_image: Image.Image,
        detector_label: str = "food",
        detector_confidence: float = 0.0,
        dietary_preference: str = "Other",
        top_k: int = 3,
    ) -> dict:
        """
        Classify a cropped food region using CLIP ViT-B/32 + MobileNetV2 ensemble.
        """
        self._ensure_loaded()
        assert self._mobilenet is not None
        assert self._clip_model is not None
        assert self._clip_preprocess is not None
        assert self._clip_text_matrix is not None

        # 1. MobileNetV2 Food-101 + Custom MobileNetV2-Indian20 inference
        mn_tensor = cast(torch.Tensor, self._transform(crop_image)).unsqueeze(0)
        with torch.no_grad():
            mn_logits = self._mobilenet(mn_tensor)
            mn_probs = F.softmax(mn_logits, dim=1)[0]

        mn_top_probs, mn_top_indices = torch.topk(mn_probs, k=min(top_k, len(FOOD101_CLASSES)))
        mn_top = [
            {
                "label": _humanize_label(FOOD101_CLASSES[idx]),
                "raw_class": FOOD101_CLASSES[idx],
                "probability": round(float(p), 4),
            }
            for p, idx in zip(mn_top_probs.tolist(), mn_top_indices.tolist())
        ]

        ind_top: list[dict[str, Any]] = []
        if self._indian_mobilenet is not None and self._indian_classes:
            with torch.no_grad():
                ind_logits = self._indian_mobilenet(mn_tensor)
                ind_probs = F.softmax(ind_logits, dim=1)[0]
            ind_top_probs, ind_top_indices = torch.topk(ind_probs, k=min(top_k, len(self._indian_classes)))
            for p, idx in zip(ind_top_probs.tolist(), ind_top_indices.tolist()):
                raw_cls = self._indian_classes[idx]
                _, ind_entry = lookup_food(raw_cls)
                ind_top.append({
                    "label": ind_entry["display_name"] if ind_entry else _humanize_label(raw_cls),
                    "raw_class": raw_cls,
                    "probability": round(float(p), 4),
                })

        # 2. CLIP ViT-B/32 multi-prompt zero-shot inference
        clip_tensor = cast(torch.Tensor, self._clip_preprocess(crop_image)).unsqueeze(0)
        with torch.no_grad():
            img_feat = self._clip_model.encode_image(clip_tensor)
            img_feat = img_feat / img_feat.norm(dim=-1, keepdim=True)
            clip_probs = (100.0 * img_feat @ self._clip_text_matrix.T).softmax(dim=-1)[0]

        clip_top_probs, clip_top_indices = torch.topk(clip_probs, k=min(top_k + 1, len(self._clip_keys)))
        clip_candidates = []
        non_food_prob = 0.0
        for p, idx in zip(clip_top_probs.tolist(), clip_top_indices.tolist()):
            k_name = self._clip_keys[idx]
            if k_name == "__non_food__":
                non_food_prob = float(p)
                continue
            _, entry = lookup_food(k_name)
            clip_candidates.append({
                "label": entry["display_name"] if entry else _humanize_label(k_name),
                "raw_class": k_name,
                "probability": round(float(p), 4),
            })

        # Filter out non-food detections (water glasses, empty plates, tables, cutlery)
        if not clip_candidates or (
            self._clip_keys[int(clip_top_indices[0])] == "__non_food__" and non_food_prob >= 0.30
        ):
            return {
                "is_non_food": True,
                "food_name": "Non-Food Region",
                "detector_label": _humanize_label(detector_label),
                "classifier_label": mn_top[0]["label"],
                "confidence": 0.0,
                "top_predictions": [],
            }

        clip_best = clip_candidates[0]
        mn_best = mn_top[0]
        clip_key, _ = lookup_food(clip_best["raw_class"])
        mn_key, _ = lookup_food(mn_best["raw_class"])

        # Gentle vegetarian/vegan disambiguation ONLY when top-2 CLIP candidates are close (e.g. chicken_curry vs vegetable_curry)
        if (
            dietary_preference in ("Vegetarian", "Vegan")
            and len(clip_candidates) >= 2
            and clip_best["raw_class"] in NON_VEG_KEYS
        ):
            alt = clip_candidates[1]
            if (
                alt["raw_class"] not in NON_VEG_KEYS
                and not (dietary_preference == "Vegan" and alt["raw_class"] in EGG_KEYS)
                and alt["probability"] >= clip_best["probability"] * 0.25
            ):
                clip_best = alt
                clip_key, _ = lookup_food(clip_best["raw_class"])

        # Ensemble fusion between custom MobileNetV2-Indian20, CLIP ViT-B/32, and MobileNetV2 Food-101:
        ind_best = ind_top[0] if ind_top else None
        ind_key, _ = lookup_food(ind_best["raw_class"]) if ind_best else (None, None)

        if ind_best and clip_key and ind_key and ind_key == clip_key:
            chosen_raw = ind_best["raw_class"]
            final_conf = min(0.99, 0.50 * ind_best["probability"] + 0.50 * clip_best["probability"] + 0.12)
        elif ind_best and ind_best["probability"] >= 0.80 and clip_best["probability"] < 0.55:
            chosen_raw = ind_best["raw_class"]
            final_conf = ind_best["probability"]
        elif clip_key and mn_key and clip_key == mn_key:
            chosen_raw = clip_best["raw_class"]
            final_conf = min(0.99, 0.55 * clip_best["probability"] + 0.45 * mn_best["probability"] + 0.15)
        elif mn_best["probability"] >= 0.80 and clip_best["probability"] < 0.40:
            chosen_raw = mn_best["raw_class"]
            final_conf = mn_best["probability"]
        else:
            chosen_raw = clip_best["raw_class"]
            final_conf = clip_best["probability"]

        _, entry = lookup_food(chosen_raw)
        display_name = entry["display_name"] if entry else _humanize_label(chosen_raw)

        # Merge top predictions cleanly for user correction suggestions
        merged_top = []
        seen_raw = set()
        for item in clip_candidates[:top_k] + ind_top[:2] + mn_top[:2]:
            ck, _ = lookup_food(item["raw_class"])
            dedup_id = ck or item["raw_class"]
            if dedup_id not in seen_raw:
                seen_raw.add(dedup_id)
                merged_top.append(item)
            if len(merged_top) >= top_k:
                break

        det_clean = (detector_label or "food").strip().lower()
        ind_desc = f" | MNv2-Ind20: {ind_best['label']}" if ind_best else ""
        return {
            "is_non_food": False,
            "food_name": display_name,
            "detector_label": _humanize_label(det_clean) if det_clean != "food" else "Food Region",
            "classifier_label": f"CLIP: {clip_best['label']}{ind_desc} | MNv2-101: {mn_best['label']}",
            "classifier_confidence": clip_best["probability"],
            "confidence": round(float(final_conf), 4),
            "top_predictions": merged_top,
        }
