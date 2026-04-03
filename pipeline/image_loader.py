from __future__ import annotations

import re
from pathlib import Path
from typing import Dict, List, Optional, Tuple


IMAGE_EXTS = {".jpg", ".jpeg", ".png", ".webp", ".bmp"}


def _normalize_area_label(area: str) -> str:
    area = (area or "").strip().lower()
    area = re.sub(r"\s+", " ", area)
    return area


def _find_case_insensitive_folder(parent: Path, folder_name: str) -> Optional[Path]:
    candidate = parent / folder_name
    if candidate.exists() and candidate.is_dir():
        return candidate

    lower_target = folder_name.lower()
    if not parent.exists() or not parent.is_dir():
        return None

    for child in parent.iterdir():
        if child.is_dir() and child.name.lower() == lower_target:
            return child

    return None


def area_to_folder_key(area: str) -> Optional[str]:
    """Map a parsed area label to the folder key in `data/*_images/<key>/`."""
    normalized = _normalize_area_label(area)

    mapping = {
        "hall": "Hall",
        "common bathroom": "C_bathroom",
        "c bathroom": "C_bathroom",
        "c_bathroom": "C_bathroom",
        "bathroom": "C_bathroom",
        "master bedroom": "Master_Bedroom",
        "master bathroom": "MB_Bathroom",
        "wall": "MB_Bathroom",
        "kitchen": "Kitchen",
    }
    return mapping.get(normalized)


def _resolve_image_folder(output_root: Path, area: str, kind: str) -> Optional[Path]:
    """Resolve candidate image folder for inspection or thermal images."""
    folder_key = area_to_folder_key(area)
    normalized_area = _normalize_area_label(area).replace(" ", "_")

    base_dirs = {
        "inspection": ["inspection_images", "inspection"],
        "thermal": ["thermal_images", "thermal"],
    }

    for base in base_dirs.get(kind, []):
        area_root = output_root / "data" / "images" / base

        if folder_key:
            candidate = _find_case_insensitive_folder(area_root, folder_key)
            if candidate:
                return candidate

        if normalized_area:
            candidate = _find_case_insensitive_folder(area_root, normalized_area)
            if candidate:
                return candidate

        # fallback: try known bathroom aliases for general dst
        if normalized_area in ("wall", "bathroom", "common_bathroom"):
            candidate = _find_case_insensitive_folder(area_root, "C_bathroom")
            if candidate:
                return candidate
        if normalized_area in ("master_bathroom", "masterbathroom"):
            candidate = _find_case_insensitive_folder(area_root, "MB_Bathroom")
            if candidate:
                return candidate

    # fallback: any root by category if no specific area folder exists
    for base in base_dirs.get(kind, []):
        candidate = output_root / "data" / "images" / base
        if candidate.exists() and candidate.is_dir():
            return candidate

    return None


def _list_image_files(folder: Path) -> List[Path]:
    if not folder.exists() or not folder.is_dir():
        return []
    files = [p for p in folder.iterdir() if p.is_file() and p.suffix.lower() in IMAGE_EXTS]
    # stable deterministic ordering
    files.sort(key=lambda p: p.name.lower())
    return files


def load_inspection_images(output_root: Path, area: str) -> List[str]:
    """Load inspection images for an area from `data/inspection_images/<folder_key>/` or `data/inspection/<folder_key>/`."""
    folder = _resolve_image_folder(output_root, area, kind="inspection")
    images = _list_image_files(folder) if folder else []
    if not images:
        return ["Not Available"]
    return [str(p) for p in images]


def load_thermal_images(output_root: Path, area: str, limit: int = 2) -> List[str]:
    """Load thermal images for an area from `data/thermal_images/<folder_key>/` or `data/thermal/<folder_key>/`."""
    folder = _resolve_image_folder(output_root, area, kind="thermal")
    images = _list_image_files(folder)[:limit] if folder else []
    if not images:
        return ["Not Available"]
    return [str(p) for p in images]

