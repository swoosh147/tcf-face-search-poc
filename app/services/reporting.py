from pathlib import Path
from typing import List, Dict, Any, Optional
from datetime import datetime
import re
from app.db import Person, GeneratedReport, SessionLocal
from reportlab.lib.pagesizes import letter, A4
from reportlab.lib.units import inch
from reportlab.platypus import (
    SimpleDocTemplate,
    Paragraph,
    Spacer,
    Table,
    TableStyle,
    Image,
    KeepTogether,
    PageBreak,
)
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib import colors
from app.config import artifacts_dir, settings


class ReportGenerator:
    def __init__(self):
        page_size = A4 if settings.report_page_size.upper() == "A4" else letter
        self.page_size = page_size
        self.styles = getSampleStyleSheet()
        self.title_style = ParagraphStyle(
            "CustomTitle",
            parent=self.styles["Heading1"],
            fontSize=18,
            textColor=colors.HexColor("#2c3e50"),
            spaceAfter=20,
        )
        self.heading_style = ParagraphStyle(
            "CustomHeading",
            parent=self.styles["Heading2"],
            fontSize=14,
            textColor=colors.HexColor("#34495e"),
            spaceAfter=12,
        )
        self.normal_style = ParagraphStyle(
            "CustomNormal",
            parent=self.styles["Normal"],
            fontSize=10,
            spaceAfter=8,
        )

    @staticmethod
    def sanitize_filename(filename: str) -> str:
        """Remove or replace characters that are unsafe in filenames."""
        sanitized = re.sub(r'[<>:"/\\|?*]', "", filename)
        sanitized = sanitized.strip()
        return sanitized

    def generate_person_report(self, person: Person) -> Path:
        report_dir = artifacts_dir / "reports"
        report_dir.mkdir(parents=True, exist_ok=True)

        safe_code = self.sanitize_filename(person.person_code)
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        report_filename = f"{safe_code}_report_{timestamp}.pdf"
        report_path = report_dir / report_filename

        doc = SimpleDocTemplate(
            str(report_path),
            pagesize=self.page_size,
            rightMargin=72,
            leftMargin=72,
            topMargin=72,
            bottomMargin=18,
        )

        story = []

        story.append(
            Paragraph("TC Fest Face Search POC - Person Report", self.title_style)
        )
        story.append(Spacer(1, 12))

        story.append(
            Paragraph(
                f"Generated: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}",
                self.normal_style,
            )
        )
        story.append(Spacer(1, 12))

        story.append(Paragraph("Person Preview", self.heading_style))

        preview_path = Path(person.preview_path)
        if preview_path.exists():
            img = Image(str(preview_path), width=2.5 * inch, height=2.5 * inch)
            story.append(img)
        else:
            story.append(Paragraph("Preview image not available", self.normal_style))
        story.append(Spacer(1, 24))

        story.append(Paragraph("Person Information", self.heading_style))

        person_data = [
            ["Person Code:", person.person_code],
            ["Total Faces:", str(person.face_count)],
            ["Total Photos:", str(person.image_count)],
            [
                "Age (est.):",
                str(person.age_estimate) if person.age_estimate else "unknown",
            ],
            [
                "Gender (est.):",
                person.gender_estimate if person.gender_estimate else "unknown",
            ],
            [
                "Glasses (est.):",
                person.glasses_estimate if person.glasses_estimate else "unknown",
            ],
            [
                "Beard (est.):",
                person.beard_estimate if person.beard_estimate else "unknown",
            ],
        ]

        table = Table(person_data, colWidths=[2 * inch, 3 * inch])
        table.setStyle(
            TableStyle(
                [
                    ("BACKGROUND", (0, 0), (0, -1), colors.lightgrey),
                    ("TEXTCOLOR", (0, 0), (0, -1), colors.black),
                    ("ALIGN", (0, 0), (-1, -1), "LEFT"),
                    ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
                    ("FONTSIZE", (0, 0), (-1, 0), 11),
                    ("BOTTOMPADDING", (0, 0), (-1, 0), 12),
                    ("GRID", (0, 0), (-1, -1), 1, colors.black),
                ]
            )
        )

        story.append(table)
        story.append(Spacer(1, 24))

        story.append(
            Paragraph(
                "Note: Attributes marked as 'est.' are estimates and should not be used as strict facts.",
                self.normal_style,
            )
        )

        doc.build(story)

        self._save_report_metadata(
            report_type="person",
            file_path=str(report_path),
            filter_params={"person_code": person.person_code},
            person_count=1,
        )

        return report_path

    def generate_search_results_report(
        self, search_result: Dict[str, Any], filters: Optional[Dict[str, Any]] = None
    ) -> Path:
        report_dir = artifacts_dir / "reports"
        report_dir.mkdir(parents=True, exist_ok=True)

        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        report_filename = f"search_results_{timestamp}.pdf"
        report_path = report_dir / report_filename

        doc = SimpleDocTemplate(
            str(report_path),
            pagesize=self.page_size,
            rightMargin=72,
            leftMargin=72,
            topMargin=72,
            bottomMargin=18,
        )

        story = []

        story.append(
            Paragraph(
                "TC Fest Face Search POC - Search Results Report", self.title_style
            )
        )
        story.append(Spacer(1, 12))

        story.append(
            Paragraph(
                f"Generated: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}",
                self.normal_style,
            )
        )
        story.append(
            Paragraph(
                f"Similarity Threshold: {search_result.get('threshold', 'N/A')}",
                self.normal_style,
            )
        )

        if filters:
            filter_info = []
            if filters.get("min_age") is not None:
                filter_info.append(f"Min Age: {filters['min_age']}")
            if filters.get("max_age") is not None:
                filter_info.append(f"Max Age: {filters['max_age']}")
            if filters.get("gender"):
                filter_info.append(f"Gender: {filters['gender']}")
            if filters.get("glasses"):
                filter_info.append(f"Glasses: {filters['glasses']}")
            if filters.get("beard"):
                filter_info.append(f"Beard: {filters['beard']}")

            if filter_info:
                story.append(
                    Paragraph(
                        f"Applied Filters: {', '.join(filter_info)}",
                        self.normal_style,
                    )
                )

        story.append(Spacer(1, 12))

        results = search_result.get("results", [])
        story.append(
            Paragraph(f"Total Matches Found: {len(results)}", self.heading_style)
        )

        if results:
            for idx, person_data in enumerate(results, 1):
                person_code = person_data.get("person_code", "unknown")
                score_pct = f"{person_data.get('score', 0) * 100:.1f}%"
                story.append(
                    Paragraph(
                        f"{idx}. {person_code} (score: {score_pct})", self.heading_style
                    )
                )

                preview_path = Path(person_data.get("preview_path") or "")
                if preview_path.exists():
                    story.append(
                        Image(str(preview_path), width=1.5 * inch, height=1.5 * inch)
                    )
                else:
                    story.append(
                        Paragraph("Preview image not available", self.normal_style)
                    )

                person_table = Table(
                    [
                        ["Photos:", str(person_data.get("image_count", 0))],
                        [
                            "Age (est.):",
                            str(person_data.get("age_estimate"))
                            if person_data.get("age_estimate")
                            else "unknown",
                        ],
                        [
                            "Gender (est.):",
                            person_data.get("gender_estimate") or "unknown",
                        ],
                        [
                            "Glasses (est.):",
                            person_data.get("glasses_estimate") or "unknown",
                        ],
                        [
                            "Beard (est.):",
                            person_data.get("beard_estimate") or "unknown",
                        ],
                    ],
                    colWidths=[1.5 * inch, 3 * inch],
                )
                person_table.setStyle(
                    TableStyle(
                        [
                            ("BACKGROUND", (0, 0), (0, -1), colors.lightgrey),
                            ("TEXTCOLOR", (0, 0), (0, -1), colors.black),
                            ("ALIGN", (0, 0), (-1, -1), "LEFT"),
                            ("FONTSIZE", (0, 0), (-1, -1), 9),
                            ("GRID", (0, 0), (-1, -1), 1, colors.black),
                        ]
                    )
                )
                story.append(person_table)
                story.append(Spacer(1, 18))
        else:
            story.append(Paragraph("No matches found.", self.normal_style))

        story.append(Spacer(1, 24))
        story.append(
            Paragraph("Note: All attributes are estimates.", self.normal_style)
        )

        doc.build(story)

        self._save_report_metadata(
            report_type="search_results",
            file_path=str(report_path),
            filter_params=filters or {},
            person_count=len(results),
        )

        return report_path

    def generate_person_list_report(
        self, persons: List[Person], filters: Optional[Dict[str, Any]] = None
    ) -> Path:
        """Generate a report for a filtered list of persons."""
        report_dir = artifacts_dir / "reports"
        report_dir.mkdir(parents=True, exist_ok=True)

        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        report_filename = f"person_list_{timestamp}.pdf"
        report_path = report_dir / report_filename

        doc = SimpleDocTemplate(
            str(report_path),
            pagesize=self.page_size,
            rightMargin=72,
            leftMargin=72,
            topMargin=72,
            bottomMargin=18,
        )

        story = []

        story.append(
            Paragraph("TC Fest Face Search POC - Person List Report", self.title_style)
        )
        story.append(Spacer(1, 12))

        story.append(
            Paragraph(
                f"Generated: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}",
                self.normal_style,
            )
        )

        if filters:
            filter_info = []
            if filters.get("min_age") is not None:
                filter_info.append(f"Min Age: {filters['min_age']}")
            if filters.get("max_age") is not None:
                filter_info.append(f"Max Age: {filters['max_age']}")
            if filters.get("gender"):
                filter_info.append(f"Gender: {filters['gender']}")
            if filters.get("glasses"):
                filter_info.append(f"Glasses: {filters['glasses']}")
            if filters.get("beard"):
                filter_info.append(f"Beard: {filters['beard']}")

            if filter_info:
                story.append(
                    Paragraph(
                        f"Applied Filters: {', '.join(filter_info)}",
                        self.normal_style,
                    )
                )

        story.append(Spacer(1, 12))
        story.append(Paragraph(f"Total Persons: {len(persons)}", self.heading_style))

        if persons:
            for person in persons:
                person_section = KeepTogether([])

                preview_path = Path(person.preview_path)
                if preview_path.exists():
                    person_section.append(
                        Paragraph(f"{person.person_code}", self.heading_style)
                    )
                    img = Image(str(preview_path), width=1.5 * inch, height=1.5 * inch)
                    person_section.append(img)
                    person_section.append(Spacer(1, 6))
                else:
                    person_section.append(
                        Paragraph(f"{person.person_code}", self.heading_style)
                    )
                    person_section.append(
                        Paragraph("Preview not available", self.normal_style)
                    )
                    person_section.append(Spacer(1, 6))

                person_data = [
                    ["Faces:", str(person.face_count)],
                    ["Photos:", str(person.image_count)],
                    [
                        "Age (est.):",
                        str(person.age_estimate) if person.age_estimate else "unknown",
                    ],
                    [
                        "Gender (est.):",
                        person.gender_estimate if person.gender_estimate else "unknown",
                    ],
                    [
                        "Glasses (est.):",
                        person.glasses_estimate
                        if person.glasses_estimate
                        else "unknown",
                    ],
                    [
                        "Beard (est.):",
                        person.beard_estimate if person.beard_estimate else "unknown",
                    ],
                ]

                table = Table(person_data, colWidths=[1.5 * inch, 2 * inch])
                table.setStyle(
                    TableStyle(
                        [
                            ("BACKGROUND", (0, 0), (0, -1), colors.lightgrey),
                            ("TEXTCOLOR", (0, 0), (0, -1), colors.black),
                            ("ALIGN", (0, 0), (-1, -1), "LEFT"),
                            ("FONTSIZE", (0, 0), (-1, -1), 9),
                            ("GRID", (0, 0), (-1, -1), 1, colors.black),
                        ]
                    )
                )

                person_section.append(table)
                person_section.append(Spacer(1, 18))

                story.append(person_section)

        else:
            story.append(
                Paragraph("No persons found matching the filters.", self.normal_style)
            )

        story.append(Spacer(1, 24))
        story.append(
            Paragraph("Note: All attributes are estimates.", self.normal_style)
        )

        doc.build(story)

        self._save_report_metadata(
            report_type="person_list",
            file_path=str(report_path),
            filter_params=filters or {},
            person_count=len(persons),
        )

        return report_path

    def _save_report_metadata(
        self,
        report_type: str,
        file_path: str,
        filter_params: Optional[Dict[str, Any]] = None,
        person_count: int = 0,
    ) -> None:
        """Save report metadata to the database."""
        db = SessionLocal()
        try:
            report = GeneratedReport(
                report_type=report_type,
                file_path=file_path,
                filter_params=filter_params,
                person_count=person_count,
                generated_at=datetime.now(),
            )
            db.add(report)
            db.commit()
        finally:
            db.close()
