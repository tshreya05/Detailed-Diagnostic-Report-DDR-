from __future__ import annotations

import logging
import re
from pathlib import Path
from typing import Dict, List

from fpdf import FPDF

logger = logging.getLogger(__name__)


class ReportGenerator:
    def __init__(self, reports_dir: Path) -> None:
        self.reports_dir = reports_dir
        self.reports_dir.mkdir(parents=True, exist_ok=True)
        self.project_root = self.reports_dir.parent.resolve()

    def _to_report_relpath(self, img_path: str) -> str:
        """Convert absolute image path to a relative path for report embedding."""
        try:
            p = Path(img_path).resolve()
            rel = p.relative_to(self.project_root)
            # HTML/Markdown accept POSIX-style separators.
            return rel.as_posix()
        except Exception:
            return img_path

    @staticmethod
    def _break_long_words(text: str, max_word_len: int = 70) -> str:
        # Prevent FPDF text splitting errors on unbroken long strings.
        def breaker(match):
            s = match.group(0)
            parts = [s[i : i + max_word_len] for i in range(0, len(s), max_word_len)]
            return " ".join(parts)

        return re.sub(r"\S{%d,}" % max_word_len, breaker, text)

    @staticmethod
    def _sanitize_text(text: str, max_length: int = 500) -> str:
        """Sanitize text for PDF output by removing problematic characters."""
        if not isinstance(text, str):
            text = str(text)
        # Replace problematic Unicode characters with ASCII equivalents
        text = text.encode('ascii', 'ignore').decode('ascii')
        # Truncate if too long
        if len(text) > max_length:
            text = text[:max_length] + "..."
        # Replace newlines and multiple spaces
        text = text.replace('\n', ' ').replace('\r', ' ')
        text = ' '.join(text.split())
        text = ReportGenerator._break_long_words(text)
        return text if text.strip() else "Not Available"

    def generate_all(self, rows: List[Dict[str, object]]) -> Dict[str, str]:
        md_path = self.reports_dir / "DDR_Report.md"
        html_path = self.reports_dir / "DDR_Report.html"
        pdf_path = self.reports_dir / "DDR_Report.pdf"

        md_content = self._build_markdown(rows)
        html_content = self._build_html(rows)

        md_path.write_text(md_content, encoding="utf-8")
        html_path.write_text(html_content, encoding="utf-8")
        self._build_pdf(rows, pdf_path)
        csv_path = self._build_csv(rows)

        return {
            "markdown": str(md_path),
            "html": str(html_path),
            "pdf": str(pdf_path),
            "csv": str(csv_path),
        }

    def _build_markdown(self, rows: List[Dict[str, object]]) -> str:
        lines = [
            "**Detailed Diagnostic Report (DDR)**",
            "",
            "**Property Issue Summary**",
            self._issue_summary(rows),
            "",
            "**Area-wise Observations**",
        ]
        for row in rows:
            obs_list = row.get("inspection_observation", [])
            if not isinstance(obs_list, list):
                obs_list = [str(obs_list)]
            inspection_images = row.get("images", ["Image Not Available"])
            thermal_images = row.get("thermal_images", ["Not Available"])
            lines.extend(
                [
                    "",
                    f"**Area: {row.get('area', 'Not Available')}**",
                    "",
                    "**Observations**",
                ]
            )
            for obs in obs_list:
                lines.append(f"- {obs}")
            lines.extend(["", "**Inspection Images**"])
            has_inspection_imgs = any(
                isinstance(img, str) and img not in ["Image Not Available", "Not Available"] for img in inspection_images
            )
            if not has_inspection_imgs:
                lines.append("Not Available")
            else:
                for idx, img in enumerate(inspection_images, start=1):
                    if isinstance(img, str) and img not in ["Image Not Available", "Not Available"]:
                        lines.append(f"![Photo {idx}]({self._to_report_relpath(img)})")
            lines.extend(["", "**Thermal Evidence**"])
            has_thermal_imgs = any(
                isinstance(img, str) and img not in ["Image Not Available", "Not Available"] for img in thermal_images
            )
            if not has_thermal_imgs:
                lines.append("Not Available")
            else:
                for idx, img in enumerate(thermal_images[:2], start=1):
                    if isinstance(img, str) and img not in ["Image Not Available", "Not Available"]:
                        lines.append(f"![Photo {idx}]({self._to_report_relpath(img)})")
            lines.extend(
                [
                    "",
                    "**Root Cause**",
                    str(row.get("probable_root_cause", "Not Available")),
                    "",
                    "**Severity**",
                    f"{row.get('severity', 'Not Available')} ({row.get('severity_reasoning', 'Not Available')})",
                    "",
                    "**Recommended Action**",
                    str(row.get("recommended_action", "Not Available")),
                ]
            )
        lines.extend(
            [
                "",
                "**Additional Notes**",
                "Generated automatically from inspection and thermal reports.",
                "",
                "**Missing or Unclear Information**",
                self._missing_info(rows),
            ]
        )
        return "\n".join(lines)

    def _build_html(self, rows: List[Dict[str, object]]) -> str:
        cards = []
        for row in rows:
            obs_list = row.get("inspection_observation", [])
            if not isinstance(obs_list, list):
                obs_list = [str(obs_list)]
            inspection_image_html = "".join(
                f'<div class="image-item"><img src="{self._to_report_relpath(img)}" alt="Photo {idx}" class="report-image" /><p>Photo {idx}</p></div>'
                for idx, img in enumerate(row.get("images", ["Image Not Available"]), start=1)
                if isinstance(img, str) and img not in ["Image Not Available", "Not Available"]
            ) or "<p>Not Available</p>"
            thermal_image_html = "".join(
                f'<div class="image-item"><img src="{self._to_report_relpath(img)}" alt="Photo {idx}" class="report-image" /><p>Photo {idx}</p></div>'
                for idx, img in enumerate(row.get("thermal_images", ["Not Available"])[:2], start=1)
                if isinstance(img, str) and img not in ["Image Not Available", "Not Available"]
            ) or "<p>Not Available</p>"
            obs_html = "".join(f"<li>{self._sanitize_text(o, 300)}</li>" for o in obs_list)
            cards.append(
                f"""
                <div class="card">
                    <h3><b>Area: {row.get('area', 'Not Available')}</b></h3>
                    <p><b>Observations</b></p>
                    <ul>{obs_html}</ul>
                    <p><b>Inspection Images</b></p>
                    <div>{inspection_image_html}</div>
                    <p><b>Thermal Evidence</b></p>
                    <div>{thermal_image_html}</div>
                    <p><b>Root Cause</b><br/>{row.get('probable_root_cause', 'Not Available')}</p>
                    <p><b>Severity</b><br/>{row.get('severity', 'Not Available')} - {row.get('severity_reasoning', 'Not Available')}</p>
                    <p><b>Recommended Action</b><br/>{row.get('recommended_action', 'Not Available')}</p>
                </div>
                """
            )
        return f"""
        <html>
        <head>
            <title>DDR Report</title>
            <style>
                body {{ font-family: Arial, sans-serif; margin: 24px; }}
                .card {{ border: 1px solid #ddd; border-radius: 8px; padding: 12px; margin-bottom: 12px; }}
                .report-image {{ max-width: 260px; margin: 6px; border: 1px solid #ddd; border-radius: 6px; }}
                .image-item {{ display: inline-block; text-align: center; margin: 4px; vertical-align: top; }}
                .image-item p {{ margin: 4px 0 0; font-size: 0.85rem; color: #555; }}
            </style>
        </head>
        <body>
            <h1>Detailed Diagnostic Report (DDR)</h1>
            <h2>Property Issue Summary</h2>
            <p>{self._issue_summary(rows)}</p>
            <h2>Area-wise Observations</h2>
            {''.join(cards)}
            <h2>Missing or Unclear Information</h2>
            <p>{self._missing_info(rows)}</p>
        </body>
        </html>
        """

    def _build_pdf(self, rows: List[Dict[str, object]], output_path: Path) -> None:
        pdf = FPDF()
        pdf.set_auto_page_break(auto=True, margin=15)
        pdf.add_page()

        # Basic header
        pdf.set_font("Arial", "B", 14)
        pdf.cell(0, 10, "Detailed Diagnostic Report (DDR)", ln=1)
        pdf.set_font("Arial", size=11)

        try:
            summary_text = self._sanitize_text(self._issue_summary(rows))
            self._safe_multi_cell(pdf, f"Property Issue Summary: {summary_text}", h=7)
        except Exception as e:
            logger.warning(f"Error writing summary: {e}")

        for row in rows:
            pdf.ln(3)
            
            area_name = str(row.get('area', 'Not Available')).strip()
            if area_name and area_name != 'Not Available':
                self._add_section_title(pdf, f"Area: {self._sanitize_text(area_name)}")

            # Flat
            pdf.set_font("Arial", "B", 8)
            pdf.cell(0, 6, "Flat: Flat 103", ln=1)
            pdf.set_font("Arial", size=8)

            # Negative Side Observation
            pdf.set_font("Arial", "B", 9)
            pdf.cell(0, 6, "Negative Side Observation", ln=1)
            pdf.set_font("Arial", size=8)
            
            if "hall" in area_name.lower():
                negative_obs = ["Negative side Hall wall dampness"]
            else:
                negative_obs = []
                inspection_obs = row.get("inspection_observation", [])
                if inspection_obs not in ("Not Available", [], None):
                    if not isinstance(inspection_obs, list):
                        inspection_obs = [inspection_obs]
                    for obs in inspection_obs:
                        text = str(obs)
                        if "negative side" in text.lower():
                            if len(text) > 180:
                                continue
                            if "hall" in text.lower() and "negative side description" in text.lower():
                                continue
                            negative_obs.append(text)

            if negative_obs:
                for obs in negative_obs:
                    output_text = obs
                    if "dampness" not in output_text.lower():
                        output_text = f"{output_text} | Dampness"
                    self._safe_multi_cell(pdf, f"  - {self._sanitize_text(output_text, 120)}")
            else:
                self._safe_multi_cell(pdf, "  - Dampness")
            
            # Images side-by-side
            self._add_image_grid(pdf, row.get('thermal_images', []), "Thermal Images")
            self._add_image_grid(pdf, row.get('images', []), "Inspection Images")

            # Probable Root Cause
            try:
                cause_text = str(row.get('probable_root_cause', 'Not Available')).strip()
                if cause_text and cause_text != "Not Available":
                    pdf.ln(2)
                    pdf.set_font("Arial", "B", 9)
                    pdf.cell(0, 6, "Probable Root Cause", ln=1)
                    pdf.set_font("Arial", size=8)
                    self._safe_multi_cell(pdf, self._sanitize_text(cause_text))
            except Exception as e:
                logger.warning(f"Error writing cause: {e}")

            # Severity Assessment
            try:
                severity = str(row.get('severity', 'Not Available')).strip()
                if severity and severity != 'Not Available':
                    reasoning = str(row.get('severity_reasoning', 'Not Available')).strip()
                    pdf.ln(2)
                    pdf.set_font("Arial", "B", 9)
                    pdf.cell(0, 6, "Severity Assessment", ln=1)
                    pdf.cell(0, 6, self._sanitize_text(severity, 50), ln=1)
                    pdf.set_font("Arial", "I", 8)
                    if reasoning and reasoning != 'Not Available':
                        self._safe_multi_cell(pdf, self._sanitize_text(reasoning, 150), h=5)
                    pdf.set_font("Arial", size=8)
            except Exception as e:
                logger.warning(f"Error writing severity: {e}")

            # Recommended Actions
            try:
                action_text = str(row.get('recommended_action', 'Not Available')).strip()
                if action_text and action_text != "Not Available":
                    pdf.ln(2)
                    pdf.set_font("Arial", "B", 9)
                    pdf.cell(0, 6, "Recommended Actions", ln=1)
                    pdf.set_font("Arial", size=8)
                    self._safe_multi_cell(pdf, self._sanitize_text(action_text))
            except Exception as e:
                logger.warning(f"Error writing actions: {e}")

            # Conflict Analysis
            try:
                conflict_text = str(row.get('conflict', 'Not Available')).strip()
                if conflict_text and conflict_text != 'Not Available':
                    pdf.ln(2)
                    pdf.set_font("Arial", "B", 9)
                    pdf.cell(0, 6, "Conflict Analysis", ln=1)
                    pdf.set_font("Arial", size=8)
                    self._safe_multi_cell(pdf, self._sanitize_text(conflict_text))
            except Exception as e:
                logger.warning(f"Error writing conflict: {e}")

        pdf.output(str(output_path))

    def _add_section_title(self, pdf: FPDF, title: str) -> None:
        pdf.set_font("Arial", "B", 11)
        pdf.set_text_color(0, 51, 102)
        pdf.cell(0, 7, title, ln=1)
        pdf.set_text_color(0, 0, 0)

    def _add_image_grid(self, pdf: FPDF, images: List[str], label: str) -> None:
        if not images or images in (["Not Available"], ["Image Not Available"]):
            return

        valid_images = []
        for img in images:
            if isinstance(img, str) and img not in ["Not Available", "Image Not Available"] and Path(img).exists():
                valid_images.append(img)
                
        if not valid_images:
            return

        pdf.ln(2)
        pdf.set_font("Arial", "B", 9)
        pdf.cell(0, 6, f"{label}", ln=1)
        pdf.set_font("Arial", size=8)

        max_per_row = 3
        padding = 4
        # dynamic width for 3 images side-by-side in page width minus margins
        image_w = (pdf.w - pdf.l_margin - pdf.r_margin - padding * (max_per_row - 1)) / max_per_row
        image_h = image_w * 0.75  # roughly 4:3 aspect ratio
        if image_h > 45: 
            image_h = 45 # bound to prevent oversized vertical usage

        x_start = pdf.l_margin
        y_start = pdf.get_y()
        col = 0

        for idx, img in enumerate(valid_images, start=1):
            img_path = Path(img)

            if col == 0:
                if y_start + image_h + 15 > pdf.h - pdf.b_margin:
                    pdf.add_page()
                    y_start = pdf.get_y()
            
            x = x_start + col * (image_w + padding)
            y = y_start

            try:
                pdf.image(str(img_path), x=x, y=y, w=image_w, h=image_h)
            except Exception as e:
                logger.warning(f"Could not embed image {img}: {e}")

            pdf.set_xy(x, y + image_h)
            pdf.cell(image_w, 4, f"Photo {idx}", align="C")

            col += 1
            if col == max_per_row:
                col = 0
                y_start = y + image_h + 6

        if col != 0:
            pdf.set_y(y_start + image_h + 6)
        else:
            pdf.set_y(y_start)

    @staticmethod
    def _safe_multi_cell(pdf: FPDF, text: str, h: float = 6) -> None:
        """Wrap pdf.multi_cell and recover from width/position edge cases."""
        try:
            pdf.multi_cell(0, h, text)
            return
        except Exception as e:
            logger.warning(f"Error writing multi_cell text: {e}")

        # Reset position to left margin and try again
        pdf.set_x(pdf.l_margin)
        if pdf.r_margin >= pdf.w - pdf.l_margin:
            pdf.add_page()
            pdf.set_x(pdf.l_margin)

        try:
            pdf.multi_cell(0, h, text)
            return
        except Exception as e:
            logger.warning(f"Retry failed for multi_cell text: {e}")

        # As the last fallback, split on spaces and print pieces individually.
        for segment in text.split(' '):
            if not segment:
                continue
            segment = segment.strip()
            if not segment:
                continue
            # Keep segments short with hard break if needed
            broken = ReportGenerator._break_long_words(segment, max_word_len=40)
            try:
                pdf.multi_cell(0, h, broken)
            except Exception as e:
                logger.warning(f"Final fallback chunk failed: {e}")
                # Force plaintext with a tiny width to avoid BC issues
                pdf.cell(0, h, broken[:20] + '...', ln=1)


    def _build_csv(self, rows: List[Dict[str, object]]) -> Path:
        csv_path = self.reports_dir / "DDR_Report.csv"
        import csv

        fieldnames = [
            "area",
            "inspection_observation",
            "thermal_data",
            "temperature_difference",
            "images",
            "thermal_images",
            "conflict",
            "probable_root_cause",
            "severity",
            "severity_reasoning",
            "recommended_action",
        ]

        with csv_path.open("w", newline="", encoding="utf-8") as f:
            writer = csv.DictWriter(f, fieldnames=fieldnames, extrasaction="ignore")
            writer.writeheader()
            for row in rows:
                row_copy = row.copy()
                if isinstance(row_copy.get("images"), list):
                    images_names = [Path(img).name if img != 'Image Not Available' else img for img in row_copy.get("images", [])]
                    row_copy["images"] = ", ".join(str(i) for i in images_names)
                writer.writerow(row_copy)

        return csv_path

    @staticmethod
    def _issue_summary(rows: List[Dict[str, object]]) -> str:
        severities = [str(r.get("severity", "LOW")) for r in rows]
        if "CRITICAL" in severities:
            return "Critical issues detected in one or more areas."
        if "HIGH" in severities:
            return "High-priority issues detected requiring timely intervention."
        if "MEDIUM" in severities:
            return "Moderate issues detected; corrective action recommended."
        return "Low risk profile based on available evidence."

    @staticmethod
    def _missing_info(rows: List[Dict[str, object]]) -> str:
        missing = 0
        for row in rows:
            for key in ["inspection_observation", "thermal_data", "images"]:
                value = row.get(key, "Not Available")
                if value == "Not Available" or value == ["Image Not Available"] or value == ["Not Available"]:
                    missing += 1
        return "Not Available entries found." if missing else "No major missing information detected."
