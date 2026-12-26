"""
Download and extract the labeled Indian Food Classification dataset
(`rajistics/indian_food_images`, 20 classes, train + test splits) from Hugging Face
into `dataset/indian_food/` for reproducible PyTorch transfer learning.
Supports resumable HTTP Range downloads and retry on transient network drops.
"""

import io
import json
import os
import time
import requests
import pandas as pd
import pyarrow.parquet as pq
from PIL import Image

BASE_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
DATASET_ROOT = os.path.join(BASE_DIR, "dataset", "indian_food")
PARQUET_DIR = os.path.join(DATASET_ROOT, "_parquet")

PARQUET_FILES = {
    "train": "https://huggingface.co/datasets/rajistics/indian_food_images/resolve/main/data/train-00000-of-00001-dbae6752a5d31c49.parquet",
    "test": "https://huggingface.co/datasets/rajistics/indian_food_images/resolve/main/data/test-00000-of-00001-899c7c7e401d279b.parquet",
}
INFO_URL = "https://huggingface.co/datasets/rajistics/indian_food_images/raw/main/dataset_infos.json"


import shutil
import subprocess


def _is_valid_parquet(path: str) -> bool:
    if not os.path.isfile(path) or os.path.getsize(path) < 10_000:
        return False
    try:
        pq.ParquetFile(path)
        return True
    except Exception:
        return False


def download_file_resumable(url: str, dest: str, max_retries: int = 8) -> None:
    if _is_valid_parquet(dest):
        print(f"Using verified cached {os.path.basename(dest)} ({os.path.getsize(dest) / 1e6:.1f} MB)")
        return

    os.makedirs(os.path.dirname(dest), exist_ok=True)
    curl_bin = shutil.which("curl.exe") or shutil.which("curl")
    if curl_bin:
        print(f"Downloading {os.path.basename(dest)} with curl ...")
        subprocess.run(
            [curl_bin, "-L", "-C", "-", "--retry", "5", "--speed-limit", "10240", "--speed-time", "20", "-o", dest, url],
            check=True,
        )
        if _is_valid_parquet(dest):
            print(f"Verified {dest} ({os.path.getsize(dest) / 1e6:.1f} MB)")
            return
    for attempt in range(1, max_retries + 1):
        existing = os.path.getsize(dest) if os.path.isfile(dest) else 0
        headers = {"Range": f"bytes={existing}-"} if existing > 0 else {}
        try:
            print(f"[Attempt {attempt}/{max_retries}] Downloading {os.path.basename(dest)} from byte {existing:,} ...")
            with requests.get(url, headers=headers, stream=True, timeout=60) as resp:
                if resp.status_code == 416 and _is_valid_parquet(dest):
                    return
                resp.raise_for_status()
                mode = "ab" if (existing > 0 and resp.status_code == 206) else "wb"
                if mode == "wb" and existing > 0:
                    existing = 0
                total_len = resp.headers.get("Content-Length")
                expected_total = existing + int(total_len) if total_len else None

                with open(dest, mode) as f:
                    for chunk in resp.iter_content(chunk_size=1024 * 512):
                        if chunk:
                            f.write(chunk)

                if expected_total and os.path.getsize(dest) >= expected_total and _is_valid_parquet(dest):
                    print(f"Completed {dest} ({os.path.getsize(dest) / 1e6:.1f} MB)")
                    return
                if _is_valid_parquet(dest):
                    print(f"Verified {dest} ({os.path.getsize(dest) / 1e6:.1f} MB)")
                    return
        except Exception as exc:
            print(f"Download interrupted ({exc}); retrying in 3s...")
            time.sleep(3)

    if not _is_valid_parquet(dest):
        raise RuntimeError(f"Failed to download valid parquet file after {max_retries} attempts: {dest}")


def main() -> None:
    os.makedirs(DATASET_ROOT, exist_ok=True)
    os.makedirs(PARQUET_DIR, exist_ok=True)

    info_resp = requests.get(INFO_URL, timeout=30).json()
    ds_meta = next(iter(info_resp.values()))
    class_names: list[str] = ds_meta["features"]["label"]["names"]

    with open(os.path.join(DATASET_ROOT, "classes.json"), "w", encoding="utf-8") as f:
        json.dump(class_names, f, indent=2)

    summary = {"classes": class_names, "splits": {}}
    for split, url in PARQUET_FILES.items():
        pq_path = os.path.join(PARQUET_DIR, f"{split}.parquet")
        download_file_resumable(url, pq_path)

        split_dir = os.path.join(DATASET_ROOT, split)
        for cls_name in class_names:
            os.makedirs(os.path.join(split_dir, cls_name), exist_ok=True)

        df = pd.read_parquet(pq_path)
        count = 0
        for idx, row in df.iterrows():
            cls_idx = int(row["label"])
            cls_name = class_names[cls_idx]
            out_path = os.path.join(split_dir, cls_name, f"{split}_{idx:05d}.jpg")
            if os.path.isfile(out_path):
                count += 1
                continue
            img_obj = row["image"]
            raw_bytes = img_obj["bytes"] if isinstance(img_obj, dict) else img_obj
            with Image.open(io.BytesIO(raw_bytes)) as pil_img:
                pil_img.convert("RGB").save(out_path, format="JPEG", quality=92)
            count += 1

        summary["splits"][split] = count
        print(f"Extracted {count} images for split '{split}'")

    with open(os.path.join(DATASET_ROOT, "summary.json"), "w", encoding="utf-8") as f:
        json.dump(summary, f, indent=2)
    print("Dataset preparation complete:", summary)


if __name__ == "__main__":
    main()
