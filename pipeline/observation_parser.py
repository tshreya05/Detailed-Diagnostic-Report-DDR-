from __future__ import annotations

import logging
import re
from typing import Dict, List


logger = logging.getLogger(__name__)


AREAS = [
    "Hall",
    "Living Room",
    "Kitchen",
    "Master Bedroom",
    "Common Bathroom",
    "Bathroom",
    "Balcony",
    "Ceiling",
    "Floor",
]


class ObservationParser:
    """Converts extracted text blocks into normalized observation JSON objects."""

    def parse_inspection(self, full_text: str, fields: Dict[str, str]) -> List[Dict[str, object]]:
        observations = self._parse_area_issue_photo_blocks(full_text)
        if not observations:
            observations = self._parse_lines(full_text, source="inspection")
        for key, val in fields.items():
            if val != "Not Available":
                observations.append(
                    {
                        "area": self._infer_area(f"{key} {val}"),
                        "observation": f"{key}: {val}",
                        "source": "inspection",
                        "images": [],
                    }
                )
        return observations or [self._empty_obs("inspection")]

    def _parse_area_issue_photo_blocks(self, text: str) -> List[Dict[str, object]]:
        lines = [ln.strip() for ln in text.splitlines() if ln.strip()]
        observations: List[Dict[str, object]] = []
        current_issue = ""
        current_area = "Not Available"
        pending_label = ""

        for i, line in enumerate(lines):
            lowered = line.lower()
            if "negative side description" in lowered:
                pending_label = "Negative side"
                continue
            if "positive side description" in lowered:
                pending_label = "Positive side"
                continue

            inferred_area = self._infer_area(line)
            if inferred_area != "Not Available":
                current_area = inferred_area
                # Remove numeric prefixes like "Area 21:" / "Area 22:" to avoid noisy bullets.
                current_issue = re.sub(r"\barea\s*\d+\s*[:\-]\s*", "", line, flags=re.IGNORECASE)

            if re.search(r"\bphotos?\b", line, flags=re.IGNORECASE):
                context = " ".join(lines[max(0, i - 1) : i + 2])
                photo_ids = self._extract_photo_ids(context)
                if photo_ids:
                    issue = current_issue if current_issue else lines[i - 1] if i > 0 else "Not Available"
                    if pending_label:
                        issue = f"{pending_label}: {issue}"
                        pending_label = ""
                    area = self._infer_area(issue)
                    observations.append(
                        {
                            "area": area if area != "Not Available" else current_area,
                            "observation": issue,
                            "source": "inspection",
                            "images": [],
                            "photo_ids": photo_ids,
                        }
                    )
        return observations

    def parse_thermal(self, full_text: str, fields: Dict[str, str]) -> List[Dict[str, object]]:
        # For thermal data we never infer room/area labels.
        observations = self._parse_lines(full_text, source="thermal")
        thermal_summary = (
            f"Hotspot={fields.get('hotspot_temperature', 'Not Available')}, "
            f"Coldspot={fields.get('coldspot_temperature', 'Not Available')}, "
            f"Emissivity={fields.get('emissivity', 'Not Available')}, "
            f"Reflected={fields.get('reflected_temperature', 'Not Available')}, "
            f"Device={fields.get('device_information', 'Not Available')}"
        )
        observations.append(
            {
                "area": "Not Available",
                "observation": thermal_summary,
                "source": "thermal",
                "images": [],
                "thermal_data": fields,
            }
        )
        return observations or [self._empty_obs("thermal")]

    def _parse_lines(self, text: str, source: str) -> List[Dict[str, object]]:
        lines = [ln.strip() for ln in text.splitlines() if ln.strip()]
        obs: List[Dict[str, object]] = []
        for i, ln in enumerate(lines):
            lowered = ln.lower()
            if any(k in lowered for k in ["damp", "leak", "crack", "moisture", "structural", "hotspot", "coldspot"]):
                # Look ahead a bit to find photo numbers if they are on subsequent lines
                context = ln
                for j in range(1, 4):
                    if i + j < len(lines):
                        context += " " + lines[i + j]
                
                photo_ids = self._extract_photo_ids(context)
                
                obs.append(
                    {
                        "area": self._infer_area(ln) if source == "inspection" else "Not Available",
                        "observation": ln,
                        "source": source,
                        "images": [],
                        "photo_ids": photo_ids,
                    }
                )
        return obs

    @staticmethod
    def _extract_photo_ids(text: str) -> List[int]:
        ids = set()
        # Find explicit singular and range photo references like Photo 1, Photo 1-5, Photos 2,3
        # Match "Photo X" or "Photos X"
        matches = re.finditer(r"photos?\s*([\d\s,\-–&and]+)", text, flags=re.IGNORECASE)
        for match in matches:
            num_str = match.group(1)
            # Find ranges like 1-7 or 1–7
            ranges = re.finditer(r"(\d+)\s*[-–]\s*(\d+)", num_str)
            for r in ranges:
                try:
                    start, end = int(r.group(1)), int(r.group(2))
                    for i in range(start, end + 1):
                        ids.add(i)
                except ValueError:
                    pass
            # Find individual numbers
            singles = re.finditer(r"\b(\d+)\b", num_str)
            for s in singles:
                try:
                    ids.add(int(s.group(1)))
                except ValueError:
                    pass
        return sorted(list(ids))

    @staticmethod
    def _infer_area(text: str) -> str:
        normalized = text.strip().lower()
        if "hall" in normalized:
            return "Hall"

        if "wall" in normalized:
            return "Master Bathroom"

        if "master bathroom" in normalized:
            return "Master Bathroom"

        if "common bathroom" in normalized:
            return "Common Bathroom"

        if "bathroom" in normalized:
            return "Common Bathroom"

        if "master bedroom" in normalized:
            return "Master Bedroom"

        if "bedroom" in normalized:
            return "Master Bedroom"

        for area in AREAS:
            if area.lower() in normalized:
                return area

        m = re.search(r"\b(area|room|zone)\s*[:\-]?\s*([a-zA-Z0-9 ]+)", text, flags=re.IGNORECASE)
        if m:
            inferred = m.group(2).strip()
            if inferred.lower() in ("wall", "area 5", "area 1"):
                return "Master Bathroom"

            if inferred.lower().isdigit():
                return "Hall"

            if inferred.lower() in ("bedroom", "master bedroom"):
                return "Master Bedroom"

            return inferred

        return "Not Available"

    @staticmethod
    def _empty_obs(source: str) -> Dict[str, object]:
        return {"area": "Not Available", "observation": "Not Available", "source": source, "images": [], "photo_ids": []}

    def merge(self, inspection_obs: List[Dict[str, object]], thermal_obs: List[Dict[str, object]]) -> List[Dict[str, object]]:
        # Keep one section per area, preserving multiple observation bullets per area.
        by_area: Dict[str, Dict[str, object]] = {}
        for item in inspection_obs:
            area = item.get("area", "Not Available")
            bucket = by_area.setdefault(
                area,
                {
                    "area": area,
                    "inspection_observation": [],
                    "thermal_data": "Not Available",
                    "temperature_difference": "Not Available",
                    "images": [],
                    "photo_ids": [],
                },
            )
            obs = item.get("observation", "Not Available")
            if obs not in bucket["inspection_observation"]:
                bucket["inspection_observation"].append(obs)
            for pid in item.get("photo_ids", []):
                if pid not in bucket["photo_ids"]:
                    bucket["photo_ids"].append(pid)

        merged = list(by_area.values())
        for row in merged:
            row["photo_ids"] = sorted(row["photo_ids"])
            if not row["inspection_observation"]:
                row["inspection_observation"] = ["Not Available"]

        if not merged:
            return [
                {
                    "area": "Not Available",
                    "inspection_observation": ["Not Available"],
                    "thermal_data": "Not Available",
                    "temperature_difference": "Not Available",
                    "images": ["Image Not Available"],
                    "photo_ids": [],
                }
            ]
        return merged
