from __future__ import annotations

from pathlib import Path
from typing import Dict, List

from PIL import Image


def map_inspection_images_by_photo_ids(all_images: List[str], photo_ids: List[int]) -> List[str]:
    """Map inspection images strictly from extracted photo IDs."""
    if not all_images or not photo_ids:
        return ["Image Not Available"]

    photo_map: Dict[int, str] = {}
    for img in all_images:
        name = Path(img).stem.lower()
        if name.startswith("photo_"):
            try:
                pid = int(name.replace("photo_", ""))
                photo_map[pid] = img
            except ValueError:
                continue

    mapped = [photo_map[pid] for pid in photo_ids if pid in photo_map]
    return mapped if mapped else ["Image Not Available"]


def select_best_thermal_images(
    inspection_images: List[str],
    thermal_pages: List[Dict[str, object]],
) -> List[str]:
    """Return up to two thermal images by visual similarity and delta rule.

    Rules:
    - Requires at least one valid inspection image.
    - Uses page visual image for matching.
    - Accepts only pages with delta > 3.0.
    - Returns up to 2 corresponding thermal heatmap images.
    """
    valid_inspection = [p for p in inspection_images if p != "Image Not Available" and Path(p).exists()]
    if not valid_inspection:
        return ["Not Available"]

    ref_img_path = valid_inspection[0]
    scored: List[tuple[float, str]] = []

    for page in thermal_pages:
        visual = page.get("visual_image", "Image Not Available")
        thermal = page.get("thermal_image", "Image Not Available")
        delta = page.get("delta", "Not Available")
        try:
            delta_value = float(delta)
        except (TypeError, ValueError):
            continue
        if delta_value <= 3.0:
            continue
        if not isinstance(visual, str) or visual == "Image Not Available" or not Path(visual).exists():
            continue
        if not isinstance(thermal, str) or thermal == "Image Not Available" or not Path(thermal).exists():
            continue

        score = _histogram_similarity(ref_img_path, visual)
        if score >= 0.70:
            scored.append((score, thermal))

    if not scored:
        return ["Not Available"]
    scored.sort(key=lambda x: x[0], reverse=True)
    top = []
    for _, img in scored:
        if img not in top:
            top.append(img)
        if len(top) == 2:
            break
    return top if top else ["Not Available"]


def _histogram_similarity(path_a: str, path_b: str) -> float:
    try:
        with Image.open(path_a).convert("RGB").resize((256, 256)) as img_a:
            with Image.open(path_b).convert("RGB").resize((256, 256)) as img_b:
                hist_a = img_a.histogram()
                hist_b = img_b.histogram()
        total = max(sum(hist_a), 1)
        distance = sum(abs(a - b) for a, b in zip(hist_a, hist_b)) / total
        similarity = max(0.0, 1.0 - distance)
        return similarity
    except Exception:
        return 0.0
