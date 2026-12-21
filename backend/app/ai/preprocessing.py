import os
import uuid
import cv2
import numpy as np
from PIL import Image, ImageOps, UnidentifiedImageError


BOX_COLORS = [
    (34, 197, 94),   # Emerald
    (16, 185, 129),  # Teal-green
    (59, 130, 246),  # Blue
    (245, 158, 11),  # Amber
    (168, 85, 247),  # Purple
    (239, 68, 68),   # Rose/Red
    (6, 182, 212),   # Cyan
    (234, 88, 12),   # Orange
]


def allowed_file(filename: str, allowed_extensions: set[str]) -> bool:
    return "." in filename and filename.rsplit(".", 1)[1].lower() in allowed_extensions


def validate_and_prepare_image(
    raw_bytes: bytes,
    upload_folder: str,
    max_dimension: int = 1280,
) -> tuple[str, np.ndarray, int, int]:
    """
    Validate uploaded image bytes with Pillow, normalize orientation/size,
    save standardized JPEG copy, and return (saved_path, rgb_array, width, height).
    """
    if not raw_bytes:
        raise ValueError("Uploaded file is empty.")

    # Verify image structure safely
    from io import BytesIO
    try:
        with Image.open(BytesIO(raw_bytes)) as img_check:
            img_check.verify()
        with Image.open(BytesIO(raw_bytes)) as img:
            img = ImageOps.exif_transpose(img)
            if img.mode != "RGB":
                img = img.convert("RGB")

            w, h = img.size
            if w < 32 or h < 32:
                raise ValueError("Image resolution is too small for food analysis (minimum 32x32).")

            if max(w, h) > max_dimension:
                scale = max_dimension / float(max(w, h))
                new_size = (int(round(w * scale)), int(round(h * scale)))
                img = img.resize(new_size, Image.Resampling.LANCZOS)

            os.makedirs(upload_folder, exist_ok=True)
            filename = f"meal_{uuid.uuid4().hex}.jpg"
            saved_path = os.path.join(upload_folder, filename)
            img.save(saved_path, format="JPEG", quality=92)

            rgb_array = np.array(img)
            height, width = rgb_array.shape[:2]
            return saved_path, rgb_array, width, height
    except UnidentifiedImageError as exc:
        raise ValueError("Uploaded file is not a valid supported image.") from exc


def preprocess_for_detection(rgb_image: np.ndarray) -> np.ndarray:
    """
    Apply OpenCV preprocessing before YOLO object detection:
    - Mild bilateral filtering to suppress sensor noise while keeping food edges sharp.
    - Gentle CLAHE on L-channel in LAB colorspace to handle uneven plate/table lighting.
    Returns BGR uint8 image ready for YOLO/OpenCV pipelines.
    """
    bgr = cv2.cvtColor(rgb_image, cv2.COLOR_RGB2BGR)
    denoised = cv2.bilateralFilter(bgr, d=5, sigmaColor=35, sigmaSpace=35)

    lab = cv2.cvtColor(denoised, cv2.COLOR_BGR2LAB)
    l_chan, a_chan, b_chan = cv2.split(lab)
    clahe = cv2.createCLAHE(clipLimit=1.1, tileGridSize=(8, 8))
    l_enhanced = clahe.apply(l_chan)
    enhanced_lab = cv2.merge((l_enhanced, a_chan, b_chan))
    return cv2.cvtColor(enhanced_lab, cv2.COLOR_LAB2BGR)


def extract_crop_and_save(
    rgb_image: np.ndarray,
    bbox: list[float],
    crops_folder: str,
    padding_ratio: float = 0.05,
) -> tuple[Image.Image, str]:
    """
    Crop a detected bounding box [x1, y1, x2, y2] with slight context padding
    and persist it for individual food display.
    """
    img_h, img_w = rgb_image.shape[:2]
    x1, y1, x2, y2 = bbox
    bw = max(1.0, x2 - x1)
    bh = max(1.0, y2 - y1)

    pad_x = bw * padding_ratio
    pad_y = bh * padding_ratio

    cx1 = max(0, int(round(x1 - pad_x)))
    cy1 = max(0, int(round(y1 - pad_y)))
    cx2 = min(img_w, int(round(x2 + pad_x)))
    cy2 = min(img_h, int(round(y2 + pad_y)))

    crop_np = rgb_image[cy1:cy2, cx1:cx2]
    if crop_np.size == 0:
        crop_np = rgb_image

    crop_pil = Image.fromarray(crop_np)
    os.makedirs(crops_folder, exist_ok=True)
    crop_filename = f"crop_{uuid.uuid4().hex}.jpg"
    crop_path = os.path.join(crops_folder, crop_filename)
    crop_pil.save(crop_path, format="JPEG", quality=90)
    return crop_pil, crop_filename


def render_annotated_image(
    rgb_image: np.ndarray,
    items: list[dict],
    annotated_folder: str,
) -> str:
    """Draw clean bounding boxes and food labels onto the meal image using OpenCV."""
    bgr = cv2.cvtColor(rgb_image, cv2.COLOR_RGB2BGR)
    for idx, item in enumerate(items):
        bbox = item.get("bbox")
        if not bbox:
            continue
        x1, y1, x2, y2 = [int(round(v)) for v in bbox]
        rgb_color = BOX_COLORS[idx % len(BOX_COLORS)]
        bgr_color = (rgb_color[2], rgb_color[1], rgb_color[0])

        cv2.rectangle(bgr, (x1, y1), (x2, y2), bgr_color, 3)

        conf_pct = int(round(item.get("confidence", 0.0) * 100))
        label = f"{item.get('food_name', 'Food')} ({conf_pct}%)"
        font = cv2.FONT_HERSHEY_SIMPLEX
        font_scale = 0.55
        thickness = 2
        (tw, th), baseline = cv2.getTextSize(label, font, font_scale, thickness)
        ty1 = max(0, y1 - th - baseline - 8)
        ty2 = ty1 + th + baseline + 8
        cv2.rectangle(bgr, (x1, ty1), (min(bgr.shape[1], x1 + tw + 10), ty2), bgr_color, -1)
        cv2.putText(
            bgr,
            label,
            (x1 + 5, ty2 - baseline - 4),
            font,
            font_scale,
            (255, 255, 255),
            thickness,
            cv2.LINE_AA,
        )

    os.makedirs(annotated_folder, exist_ok=True)
    out_filename = f"annotated_{uuid.uuid4().hex}.jpg"
    out_path = os.path.join(annotated_folder, out_filename)
    cv2.imwrite(out_path, bgr, [cv2.IMWRITE_JPEG_QUALITY, 92])
    return out_filename
