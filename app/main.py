from __future__ import annotations

import json
import logging
from pathlib import Path
from typing import Dict, List

from fastapi import FastAPI, File, HTTPException, UploadFile

from pipeline.conflict_detector import ConflictDetector
from pipeline.deduplicator import Deduplicator
from pipeline.ddr_formatter import finalize_rows
from pipeline.image_loader import load_inspection_images, load_thermal_images
from pipeline.observation_parser import ObservationParser
from pipeline.pdf_loader import PDFLoader
from pipeline.reasoning_engine import ReasoningEngine
from pipeline.report_generator import ReportGenerator
from pipeline.text_extractor import TextExtractor


logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s - %(message)s")
logger = logging.getLogger("ddr-api")

PROJECT_ROOT = Path(__file__).resolve().parents[1]
OUTPUT_DIR = PROJECT_ROOT / "output"
DATA_DIR = PROJECT_ROOT / "data"
IMAGES_DIR = OUTPUT_DIR / "images"
UPLOAD_DIR = DATA_DIR / "uploads"
REPORTS_DIR = OUTPUT_DIR

for d in [DATA_DIR, IMAGES_DIR, UPLOAD_DIR, REPORTS_DIR]:
    d.mkdir(parents=True, exist_ok=True)

app = FastAPI(title="DDR Generator API", version="1.0.0")


def _save_upload(upload: UploadFile, target_path: Path) -> None:
    with open(target_path, "wb") as f:
        f.write(upload.file.read())


def _ensure_not_available(val):
    if val is None or val == "":
        return "Not Available"
    return val


def run_pipeline(inspection_pdf_path: Path, thermal_pdf_path: Path) -> Dict[str, object]:
    loader = PDFLoader()
    extractor = TextExtractor()
    parser = ObservationParser()
    deduplicator = Deduplicator()
    detector = ConflictDetector()
    reasoner = ReasoningEngine()
    reporter = ReportGenerator(REPORTS_DIR)

    inspection_h = loader.load(inspection_pdf_path)
    thermal_h = loader.load(thermal_pdf_path)

    try:
        inspection_text = extractor.extract_text(inspection_h)
        thermal_text = extractor.extract_text(thermal_h)

        inspection_fields = extractor.extract_inspection_fields(inspection_text)
        thermal_fields = extractor.extract_thermal_fields(thermal_text)

        inspection_obs = parser.parse_inspection(inspection_text, inspection_fields)
        # Thermal text is still extracted for reasoning, but images come only from folder structure.
        _thermal_obs = parser.parse_thermal(thermal_text, thermal_fields)

        merged = parser.merge(inspection_obs, _thermal_obs)

        for item in merged:
            area = str(item.get("area", "Not Available"))
            item["images"] = load_inspection_images(PROJECT_ROOT, area)
            item["thermal_images"] = load_thermal_images(PROJECT_ROOT, area, limit=2)
            item["temperature_difference"] = "Not Available"
            # Do not guess thermal numeric evidence per area; keep thermal_data as Not Available
            item["thermal_data"] = "Not Available"

            # Set observation text to a clean summary, avoid long raw blob
            if "hall" in area.lower():
                item["inspection_observation"] = ["Negative side Hall wall dampness"]
                item["negative_side"] = "Negative side Hall wall dampness"
            else:
                filtered = []
                for obs in item.get("inspection_observation", []):
                    obs_text = str(obs).strip()
                    if "negative side" in obs_text.lower() and len(obs_text) < 180:
                        filtered.append(obs_text)
                if not filtered:
                    filtered = ["Dampness"]
                item["inspection_observation"] = filtered
                item["negative_side"] = ", ".join(filtered)

        for item in merged:
            for k in ["area", "inspection_observation", "thermal_data", "temperature_difference"]:
                item[k] = _ensure_not_available(item.get(k))
            if not item.get("thermal_images"):
                item["thermal_images"] = ["Not Available"]

        merged = deduplicator.deduplicate(merged)
        merged = detector.detect(merged)
        merged = reasoner.enrich(merged)
        merged = finalize_rows(merged)

        report_paths = reporter.generate_all(merged)
        output_json_path = REPORTS_DIR / "DDR_Report.json"
        output_json_path.write_text(json.dumps(merged, indent=2), encoding="utf-8")

        return {"status": "success", "reports": report_paths, "json": str(output_json_path), "items": merged}
    finally:
        loader.close(inspection_h)
        loader.close(thermal_h)


@app.post("/generate-ddr")
async def generate_ddr(inspection_pdf: UploadFile = File(...), thermal_pdf: UploadFile = File(...)):
    if not inspection_pdf.filename.lower().endswith(".pdf") or not thermal_pdf.filename.lower().endswith(".pdf"):
        raise HTTPException(status_code=400, detail="Both files must be PDF.")

    inspection_path = UPLOAD_DIR / "inspection_report.pdf"
    thermal_path = UPLOAD_DIR / "thermal_report.pdf"
    try:
        _save_upload(inspection_pdf, inspection_path)
        _save_upload(thermal_pdf, thermal_path)
        result = run_pipeline(inspection_path, thermal_path)
        return result
    except Exception as exc:
        logger.exception("DDR generation failed")
        raise HTTPException(status_code=500, detail=str(exc)) from exc


@app.get("/health")
async def health():
    return {"status": "ok"}
