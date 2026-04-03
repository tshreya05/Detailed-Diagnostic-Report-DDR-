from __future__ import annotations

import json
import os
from typing import Dict, List

from openai import OpenAI
from pipeline.prompt_templates import DDR_REASONING_TEMPLATE

try:
    from PIL import Image
except ImportError:
    Image = None


class ReasoningEngine:
    """LLM-backed reasoning with deterministic fallback when API key is missing."""

    def __init__(self) -> None:
        self.api_key = os.getenv("OPENAI_API_KEY")
        self.client = OpenAI(api_key=self.api_key) if self.api_key else None

    def enrich(self, merged_rows: List[Dict[str, object]]) -> List[Dict[str, object]]:
        if self.client:
            return self._enrich_with_llm(merged_rows)
        return self._enrich_rule_based(merged_rows)

    def _enrich_with_llm(self, rows: List[Dict[str, object]]) -> List[Dict[str, object]]:
        prompt = (
            "You are a diagnostic engineer. For each object return: probable_root_cause, severity "
            "(LOW|MEDIUM|HIGH|CRITICAL), severity_reasoning, recommended_action. "
            "Input JSON:\n"
            + json.dumps(rows, ensure_ascii=True)
        )
        try:
            res = self.client.chat.completions.create(
                model="gpt-4o-mini",
                messages=[
                    {"role": "system", "content": DDR_REASONING_TEMPLATE},
                    {"role": "user", "content": prompt},
                ],
                temperature=0.2,
            )
            content = res.choices[0].message.content or "[]"
            enriched = json.loads(content)
            if isinstance(enriched, list) and len(enriched) == len(rows):
                return enriched
        except Exception:
            pass
        return self._enrich_rule_based(rows)

    def _detect_blue_thermal_region(self, image_path: str) -> bool:
        if not Image:
            return False
        try:
            img = Image.open(image_path).convert("RGB")
            pixels = img.getdata()
            total = 0
            blue = 0
            for r, g, b in pixels:
                total += 1
                if b > 120 and b > r + 30 and b > g + 30:
                    blue += 1
            if total == 0:
                return False
            return (blue / total) >= 0.03
        except Exception:
            return False

    def _enrich_rule_based(self, rows: List[Dict[str, object]]) -> List[Dict[str, object]]:
        enriched: List[Dict[str, object]] = []
        for row in rows:
            text = f"{row.get('inspection_observation', '')} {row.get('thermal_data', '')}".lower()
            severity = "LOW"
            root_cause = "General wear and environmental exposure."
            action = "Monitor and perform routine maintenance."
            reason = "Minor or unclear indicators."

            # thermal image color analysis: strong visible blue pattern = high thermal risk
            thermal_images = row.get("thermal_images", [])
            has_blue_region = False
            if thermal_images and isinstance(thermal_images, list):
                for thermal_img in thermal_images:
                    if thermal_img in ("Not Available", "Image Not Available"):
                        continue
                    if self._detect_blue_thermal_region(thermal_img):
                        has_blue_region = True
                        break

            if has_blue_region:
                severity = "HIGH"
                root_cause = (
                    "1) Prominent blue thermal region indicates possible cold/moisture intrusion. "
                    "2) Potential insulation or thermal envelope failure."
                )
                action = (
                    "1) Immediate thermal re-survey and moisture inspection. "
                    "2) Repair insulation/penetration and verify dryness after works."
                )
                reason = "Clear blue thermal anomaly found in image evidence."
            elif any(k in text for k in ["major crack", "critical", "severe"]):
                severity = "CRITICAL"
                root_cause = (
                    "1) Probable ongoing severe structural or water damage. "
                    "2) High-risk component failure requiring urgent attention."
                )
                action = (
                    "1) Immediate remediation and safety assessment required. "
                    "2) Emergency stabilization and detailed engineering survey."
                )
                reason = "Critical risk terms detected in report text."
            elif any(k in text for k in ["leak", "crack", "structural"]):
                severity = "HIGH"
                root_cause = (
                    "1) Likely active leakage or structural stress. "
                    "2) Possible material fatigue or joint failure."
                )
                action = (
                    "1) Inspect by civil/plumbing specialist and repair source urgently. "
                    "2) Reinforce affected area and apply protective coating."
                )
                reason = "Leakage or structural symptoms present."
            elif any(k in text for k in ["damp", "moisture", "coldspot"]):
                severity = "MEDIUM"
                root_cause = (
                    "1) Possible moisture ingress from nearby plumbing or seepage. "
                    "2) Condensation risk due to temperature differentials."
                )
                action = (
                    "1) Perform moisture meter validation and seal affected surfaces. "
                    "2) Improve ventilation and thermal insulation."
                )
                reason = "Moisture-related indicators found."

            row["probable_root_cause"] = root_cause
            row["severity"] = severity
            row["severity_reasoning"] = reason
            row["recommended_action"] = action
            enriched.append(row)
        return enriched
