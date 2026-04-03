from __future__ import annotations

from typing import Dict, List


class ConflictDetector:
    """Detects conflicts between inspection statements and thermal findings."""

    NEGATIVE_PATTERNS = ["no leakage", "no damp", "no moisture", "dry wall", "dry surface"]
    THERMAL_MOISTURE_PATTERNS = ["coldspot", "moisture", "thermal anomaly", "possible seepage"]

    def detect(self, merged: List[Dict[str, object]]) -> List[Dict[str, object]]:
        for row in merged:
            inspection = str(row.get("inspection_observation", "")).lower()
            thermal = str(row.get("thermal_data", "")).lower()

            conflict = any(p in inspection for p in self.NEGATIVE_PATTERNS) and any(
                p in thermal for p in self.THERMAL_MOISTURE_PATTERNS
            )
            row["conflict"] = (
                "Conflict detected between inspection data and thermal analysis."
                if conflict
                else "No conflict detected."
            )
        return merged
