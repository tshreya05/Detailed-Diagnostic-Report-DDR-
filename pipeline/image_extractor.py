from __future__ import annotations

import logging
from pathlib import Path
from typing import Dict, List

import fitz
from PIL import Image


logger = logging.getLogger(__name__)


class ImageExtractor:
    """Extracts images from PDFs and stores them by source type."""

    def __init__(self, base_dir: Path) -> None:
        self.inspection_dir = base_dir / "inspection"
        self.thermal_dir = base_dir / "thermal"
        self.inspection_dir.mkdir(parents=True, exist_ok=True)
        self.thermal_dir.mkdir(parents=True, exist_ok=True)
        self.inspection_counter = 1
        self.thermal_counter = 1

    def extract_images(self, fitz_doc: fitz.Document, source: str) -> List[str]:
        if source not in {"inspection", "thermal"}:
            raise ValueError("source must be 'inspection' or 'thermal'")
        save_dir = self.inspection_dir if source == "inspection" else self.thermal_dir

        out: List[str] = []
        for page_idx in range(len(fitz_doc)):
            page = fitz_doc[page_idx]
            for img_idx, img in enumerate(page.get_images(full=True)):
                xref = img[0]
                data = fitz_doc.extract_image(xref)
                image_bytes = data["image"]

                ext = "jpg"
                if source == "inspection":
                    filename = f"photo_{self.inspection_counter}.{ext}"
                else:
                    filename = f"thermal_{self.thermal_counter}.{ext}"
                path = save_dir / filename

                try:
                    import io

                    pil_img = Image.open(io.BytesIO(image_bytes))
                    if pil_img.mode in ("RGBA", "P"):
                        pil_img = pil_img.convert("RGB")
                    pil_img.save(path, format="JPEG")
                except Exception as e:
                    logger.warning("Failed to convert or save as jpg, writing raw bytes: %s", e)
                    with open(path, "wb") as f:
                        f.write(image_bytes)

                try:
                    pil_img = Image.open(path)
                    pil_img.verify()
                    out.append(str(path))
                    if source == "inspection":
                        self.inspection_counter += 1
                    else:
                        self.thermal_counter += 1
                except Exception as e:
                    logger.warning("Error processing image %s: %s", filename, e)
                    path.unlink(missing_ok=True)

        if not out:
            logger.warning("No suitable images extracted for %s", source)
            return []
        return out

    def build_thermal_page_metadata(
        self,
        thermal_images: List[str],
        hotspot_temperature: str,
        coldspot_temperature: str,
    ) -> List[Dict[str, object]]:
        """Build per-page thermal metadata from a flat image list.

        Assumes images are in reading order where every two images correspond
        to one page: [thermal_heatmap, visual_reference, thermal_heatmap, ...].
        """
        pages: List[Dict[str, object]] = []
        try:
            hot = float(hotspot_temperature) if hotspot_temperature not in ("Not Available", "") else None
            cold = float(coldspot_temperature) if coldspot_temperature not in ("Not Available", "") else None
            delta = abs(hot - cold) if hot is not None and cold is not None else None
        except ValueError:
            hot = cold = delta = None

        for idx in range(0, len(thermal_images), 2):
            page_no = idx // 2 + 1
            thermal_img = thermal_images[idx] if idx < len(thermal_images) else "Image Not Available"
            visual_img = thermal_images[idx + 1] if idx + 1 < len(thermal_images) else "Image Not Available"
            pages.append(
                {
                    "thermal_id": f"page_{page_no}",
                    "thermal_image": thermal_img,
                    "visual_image": visual_img,
                    "hotspot": hot if hot is not None else "Not Available",
                    "coldspot": cold if cold is not None else "Not Available",
                    "delta": delta if delta is not None else "Not Available",
                }
            )

        return pages

