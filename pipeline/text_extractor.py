from __future__ import annotations

import logging
import re
from typing import Dict, List


logger = logging.getLogger(__name__)


class TextExtractor:
    """Extracts raw text and key fields from inspection and thermal PDFs."""

    INSPECTION_KEYS = [
        "impacted areas",
        "negative side",
        "positive side",
        "dampness",
        "leakage",
        "structural condition",
        "checklist",
        "summary",
    ]
    THERMAL_KEYS = [
        "hotspot",
        "coldspot",
        "emissivity",
        "reflected temperature",
        "device",
        "timestamp",
        "time",
        "date",
    ]

    def extract_text(self, pdf_handle: Dict[str, object]) -> str:
        pages = pdf_handle["plumber"].pages
        full_text: List[str] = []
        for page in pages:
            full_text.append(page.extract_text() or "")
        text = "\n".join(full_text)
        logger.info("Extracted %d chars from %s", len(text), pdf_handle["path"])
        return text

    def extract_inspection_fields(self, text: str) -> Dict[str, str]:
        return self._extract_by_keywords(text, self.INSPECTION_KEYS)

    def extract_thermal_fields(self, text: str) -> Dict[str, str]:
        fields = self._extract_by_keywords(text, self.THERMAL_KEYS)
        fields["hotspot_temperature"] = self._extract_temperature(text, "hotspot")
        fields["coldspot_temperature"] = self._extract_temperature(text, "coldspot")
        fields["emissivity"] = fields.get("emissivity", "Not Available")
        fields["reflected_temperature"] = self._extract_temperature(text, "reflected")
        fields["device_information"] = fields.get("device", "Not Available")
        fields["timestamps"] = self._extract_timestamps(text)
        return fields

    def _extract_by_keywords(self, text: str, keywords: List[str]) -> Dict[str, str]:
        lines = [ln.strip() for ln in text.splitlines() if ln.strip()]
        extracted: Dict[str, str] = {}
        for key in keywords:
            bucket: List[str] = []
            for i, line in enumerate(lines):
                if key.lower() in line.lower():
                    snippet = [line]
                    snippet.extend(lines[i + 1 : i + 3])
                    bucket.append(" | ".join(snippet))
            extracted[key] = "\n".join(bucket) if bucket else "Not Available"
        return extracted

    @staticmethod
    def _extract_temperature(text: str, label_hint: str) -> str:
        pattern = re.compile(rf"{label_hint}[\w\s:=-]*?(-?\d+(\.\d+)?)\s*°?\s*[CF]", re.IGNORECASE)
        match = pattern.search(text)
        return match.group(1) if match else "Not Available"

    @staticmethod
    def _extract_timestamps(text: str) -> str:
        patterns = [
            r"\b\d{1,2}[/-]\d{1,2}[/-]\d{2,4}\b",
            r"\b\d{1,2}:\d{2}(?::\d{2})?\s*(AM|PM)?\b",
        ]
        hits: List[str] = []
        for p in patterns:
            hits.extend(re.findall(p, text, flags=re.IGNORECASE))
        if not hits:
            return "Not Available"
        normalized = [h if isinstance(h, str) else " ".join(h) for h in hits]
        return ", ".join(dict.fromkeys(normalized))
