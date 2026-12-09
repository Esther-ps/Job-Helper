"""Renderizado PDF del currículum adaptado con ReportLab."""

from __future__ import annotations

from io import BytesIO
from pathlib import Path

from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import inch
from reportlab.platypus import (
    Image,
    ListFlowable,
    ListItem,
    Paragraph,
    SimpleDocTemplate,
    Spacer,
)

from job_helper.application.cv_photo_validation import is_valid_cv_photo_file
from job_helper.domain.adapted_cv import AdaptedCv

HEADING_COLOR = (0x1B / 255, 0x4F / 255, 0x72 / 255)

_SECTION_LABELS: dict[str, dict[str, str]] = {
    "español": {
        "profile": "Perfil",
        "experience": "Experiencia",
        "skills": "Aptitudes",
        "education": "Formación",
        "languages": "Idiomas",
    },
    "inglés": {
        "profile": "Profile",
        "experience": "Experience",
        "skills": "Skills",
        "education": "Education",
        "languages": "Languages",
    },
}


def _labels_for_language(output_language: str) -> dict[str, str]:
    key = output_language.strip().lower()
    if key.startswith("ingl"):
        return _SECTION_LABELS["inglés"]
    return _SECTION_LABELS["español"]


def _escape_paragraph_text(text: str) -> str:
    return text.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")


def _experience_heading(role: str, company: str, period: str) -> str:
    heading = role.strip()
    if company.strip():
        company_text = company.strip()
        heading = f"{heading} — {company_text}" if heading else company_text
    if period.strip():
        period_text = period.strip()
        heading = f"{heading} ({period_text})" if heading else period_text
    return heading


class ReportLabCvPdfRenderer:
    """Implementa el puerto ``CvPdfRenderer`` con plantilla fija ATS-friendly."""

    def render(
        self,
        cv: AdaptedCv,
        *,
        photo_path: Path | None,
        output_language: str,
    ) -> bytes:
        labels = _labels_for_language(output_language)
        buffer = BytesIO()
        doc = SimpleDocTemplate(
            buffer,
            pagesize=A4,
            leftMargin=0.75 * inch,
            rightMargin=0.75 * inch,
            topMargin=0.75 * inch,
            bottomMargin=0.75 * inch,
        )
        styles = getSampleStyleSheet()
        name_style = ParagraphStyle(
            "CvName",
            parent=styles["Normal"],
            fontName="Helvetica-Bold",
            fontSize=18,
            leading=22,
            spaceAfter=4,
        )
        title_style = ParagraphStyle(
            "CvProfessionalTitle",
            parent=styles["Normal"],
            fontName="Helvetica",
            fontSize=11,
            leading=14,
            spaceAfter=8,
        )
        contact_style = ParagraphStyle(
            "CvContact",
            parent=styles["Normal"],
            fontName="Helvetica",
            fontSize=9,
            leading=12,
            spaceAfter=4,
        )
        heading_style = ParagraphStyle(
            "CvSectionHeading",
            parent=styles["Normal"],
            fontName="Helvetica-Bold",
            fontSize=12,
            leading=14,
            textColor=colors.Color(*HEADING_COLOR),
            spaceBefore=10,
            spaceAfter=6,
        )
        body_style = ParagraphStyle(
            "CvBody",
            parent=styles["Normal"],
            fontName="Helvetica",
            fontSize=10,
            leading=13,
        )
        subheading_style = ParagraphStyle(
            "CvSubheading",
            parent=body_style,
            fontName="Helvetica-Bold",
            spaceBefore=4,
            spaceAfter=2,
        )
        story: list[object] = []

        name = cv.identity.full_name.strip()
        if name:
            story.append(Paragraph(_escape_paragraph_text(name), name_style))

        professional_title = cv.content.professional_title.strip()
        if professional_title:
            story.append(
                Paragraph(_escape_paragraph_text(professional_title), title_style),
            )

        for line in cv.identity.contact_lines:
            text = line.strip()
            if text:
                story.append(Paragraph(_escape_paragraph_text(text), contact_style))

        if photo_path is not None and is_valid_cv_photo_file(photo_path):
            try:
                photo = Image(str(photo_path), width=1.2 * inch, height=1.2 * inch)
                photo.hAlign = "LEFT"
                story.append(Spacer(1, 6))
                story.append(photo)
                story.append(Spacer(1, 8))
            except (OSError, ValueError):
                pass

        if cv.content.profile_bullets:
            story.append(
                Paragraph(_escape_paragraph_text(labels["profile"]), heading_style),
            )
            story.extend(
                _bullet_flowables(cv.content.profile_bullets, body_style),
            )

        if cv.content.experience:
            story.append(
                Paragraph(_escape_paragraph_text(labels["experience"]), heading_style),
            )
            for entry in cv.content.experience:
                heading = _experience_heading(
                    entry.role,
                    entry.company,
                    entry.period,
                )
                if heading:
                    story.append(
                        Paragraph(_escape_paragraph_text(heading), subheading_style),
                    )
                story.extend(_bullet_flowables(entry.highlights, body_style))

        if cv.content.skill_groups:
            story.append(
                Paragraph(_escape_paragraph_text(labels["skills"]), heading_style),
            )
            for group in cv.content.skill_groups:
                category = group.category.strip()
                if category:
                    story.append(
                        Paragraph(_escape_paragraph_text(category), subheading_style),
                    )
                story.extend(_bullet_flowables(group.skills, body_style))

        if cv.content.education:
            story.append(
                Paragraph(_escape_paragraph_text(labels["education"]), heading_style),
            )
            story.extend(_bullet_flowables(cv.content.education, body_style))

        if cv.content.languages:
            story.append(
                Paragraph(_escape_paragraph_text(labels["languages"]), heading_style),
            )
            story.extend(_bullet_flowables(cv.content.languages, body_style))

        doc.build(story)
        return buffer.getvalue()


def _bullet_flowables(
    items: tuple[str, ...],
    body_style: ParagraphStyle,
) -> list[object]:
    bullets = [
        ListItem(Paragraph(_escape_paragraph_text(item.strip()), body_style))
        for item in items
        if item.strip()
    ]
    if not bullets:
        return []
    return [
        ListFlowable(
            bullets,
            bulletType="bullet",
            start="•",
            leftIndent=12,
        ),
        Spacer(1, 4),
    ]
