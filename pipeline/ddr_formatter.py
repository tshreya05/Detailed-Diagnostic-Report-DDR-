from __future__ import annotations

from pathlib import Path
from typing import Dict, List


def finalize_rows(rows: List[Dict[str, object]]) -> List[Dict[str, object]]:
    """Normalize final rows for clean, professional DDR layout."""
    grouped: Dict[str, Dict[str, object]] = {}
    for row in rows:
        area = str(row.get("area", "Not Available"))
        bucket = grouped.setdefault(
            area,
            {
                "area": area,
                "inspection_observation": [],
                "negative_side": row.get("negative_side", "Not Available"),
                "thermal_data": "Not Available",
                "temperature_difference": row.get("temperature_difference", "Not Available"),
                "images": [],
                "thermal_images": [],
                "conflict": row.get("conflict", "Not Available"),
                "probable_root_cause": row.get("probable_root_cause", "Not Available"),
                "severity": row.get("severity", "Not Available"),
                "severity_reasoning": row.get("severity_reasoning", "Not Available"),
                "recommended_action": row.get("recommended_action", "Not Available"),
            },
        )

        if row.get("negative_side") and row.get("negative_side") != "Not Available":
            bucket["negative_side"] = row.get("negative_side")
        if row.get("probable_root_cause") and row.get("probable_root_cause") != "Not Available":
            bucket["probable_root_cause"] = row.get("probable_root_cause")
        if row.get("severity") and row.get("severity") != "Not Available":
            bucket["severity"] = row.get("severity")
        if row.get("severity_reasoning") and row.get("severity_reasoning") != "Not Available":
            bucket["severity_reasoning"] = row.get("severity_reasoning")
        if row.get("recommended_action") and row.get("recommended_action") != "Not Available":
            bucket["recommended_action"] = row.get("recommended_action")


        obs = row.get("inspection_observation", [])
        obs_list = obs if isinstance(obs, list) else [str(obs)]
        for item in obs_list:
            if item and item not in bucket["inspection_observation"]:
                bucket["inspection_observation"].append(item)

        for img in row.get("images", []):
            if isinstance(img, str) and img not in bucket["images"]:
                bucket["images"].append(img)
        for timg in row.get("thermal_images", []):
            if isinstance(timg, str) and timg not in bucket["thermal_images"]:
                bucket["thermal_images"].append(timg)

        if bucket["thermal_data"] == "Not Available" and row.get("thermal_data") not in (None, "", "Not Available"):
            bucket["thermal_data"] = row.get("thermal_data")

    result = list(grouped.values())

    has_real_area = any(r["area"] != "Not Available" for r in result)
    if has_real_area:
        result = [r for r in result if r["area"] != "Not Available"]

    for row in result:
        if not row["inspection_observation"]:
            row["inspection_observation"] = ["Not Available"]
        # Per requirement: Inspection Images should show "Not Available" when missing.
        row["images"] = _clean_images(row["images"], default="Not Available")
        row["thermal_images"] = _clean_images(row["thermal_images"], default="Not Available", limit=2)
    return result


def _clean_images(images: List[str], default: str = "Not Available", limit: int | None = None) -> List[str]:
    cleaned: List[str] = []
    for img in images:
        if img in ("Image Not Available", "Not Available"):
            continue
        p = Path(img)
        if p.exists():
            cleaned.append(img)
    if limit is not None:
        cleaned = cleaned[:limit]
    return cleaned or [default]
