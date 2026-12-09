"""Modelo estructurado del currículum adaptado (cuerpo sin contacto en Groq)."""

from __future__ import annotations

from dataclasses import dataclass

from job_helper.domain.model import DomainModel


class CvExperienceEntry(DomainModel):
    role: str
    company: str
    period: str
    highlights: tuple[str, ...]


class CvSkillGroup(DomainModel):
    category: str
    skills: tuple[str, ...]


class AdaptedCvContent(DomainModel):
    """Cuerpo adaptado por Groq; sin nombre ni contacto."""

    professional_title: str
    profile_bullets: tuple[str, ...]
    experience: tuple[CvExperienceEntry, ...]
    skill_groups: tuple[CvSkillGroup, ...]
    education: tuple[str, ...]
    languages: tuple[str, ...]


@dataclass(frozen=True, slots=True)
class CvModelIdentity:
    full_name: str
    contact_lines: tuple[str, ...]


@dataclass(frozen=True, slots=True)
class ParsedCvModel:
    identity: CvModelIdentity
    body_markdown: str
    body_for_prompt: str
    outline_for_prompt: str


@dataclass(frozen=True, slots=True)
class AdaptedCv:
    identity: CvModelIdentity
    content: AdaptedCvContent
    photo_reference: str | None = None


def serialize_adapted_cv_markdown(cv: AdaptedCv) -> str:
    lines: list[str] = []
    name = cv.identity.full_name.strip()
    if name:
        lines.append(f"# {name}")
        lines.append("")
    title = cv.content.professional_title.strip()
    if title:
        lines.append("## Título profesional")
        lines.append("")
        lines.append(title)
        lines.append("")
    if cv.identity.contact_lines:
        lines.append("## Contacto")
        lines.append("")
        lines.extend(cv.identity.contact_lines)
        lines.append("")
    if cv.photo_reference:
        lines.append(f"![Fotografía]({cv.photo_reference})")
        lines.append("")
    if cv.content.profile_bullets:
        lines.append("## Perfil")
        lines.append("")
        for bullet in cv.content.profile_bullets:
            text = bullet.strip()
            if text:
                lines.append(f"- {text}")
        lines.append("")
    if cv.content.experience:
        lines.append("## Experiencia")
        lines.append("")
        for entry in cv.content.experience:
            heading = entry.role.strip()
            if entry.company.strip():
                company = entry.company.strip()
                heading = f"{heading} — {company}" if heading else company
            if entry.period.strip():
                heading = (
                    f"{heading} ({entry.period.strip()})"
                    if heading
                    else (entry.period.strip())
                )
            if heading:
                lines.append(f"### {heading}")
                lines.append("")
            for item in entry.highlights:
                text = item.strip()
                if text:
                    lines.append(f"- {text}")
            lines.append("")
    if cv.content.skill_groups:
        lines.append("## Aptitudes")
        lines.append("")
        for group in cv.content.skill_groups:
            category = group.category.strip()
            if category:
                lines.append(f"### {category}")
                lines.append("")
            for skill in group.skills:
                text = skill.strip()
                if text:
                    lines.append(f"- {text}")
            lines.append("")
    if cv.content.education:
        lines.append("## Formación")
        lines.append("")
        for item in cv.content.education:
            text = item.strip()
            if text:
                lines.append(f"- {text}")
        lines.append("")
    if cv.content.languages:
        lines.append("## Idiomas")
        lines.append("")
        for item in cv.content.languages:
            text = item.strip()
            if text:
                lines.append(f"- {text}")
        lines.append("")
    return "\n".join(lines).strip() + "\n"


def adapted_cv_body_has_minimum_content(model: ParsedCvModel) -> bool:
    body = model.body_markdown.strip().lower()
    if not body:
        return False
    has_profile = "## perfil" in body or "## profile" in body
    has_experience = "## experiencia" in body or "## experience" in body
    return has_profile or has_experience


def adapted_cv_content_from_mapping(data: object) -> AdaptedCvContent:
    if not isinstance(data, dict):
        msg = "La respuesta del CV no es un objeto."
        raise ValueError(msg)
    return AdaptedCvContent(
        professional_title=_required_str(data.get("professional_title")),
        profile_bullets=_str_tuple(data.get("profile_bullets")),
        experience=_experience_tuple(data.get("experience")),
        skill_groups=_skill_groups_tuple(data.get("skill_groups")),
        education=_str_tuple(data.get("education")),
        languages=_str_tuple(data.get("languages")),
    )


def _experience_tuple(value: object) -> tuple[CvExperienceEntry, ...]:
    if not isinstance(value, list):
        return ()
    entries: list[CvExperienceEntry] = []
    for item in value:
        if not isinstance(item, dict):
            continue
        entries.append(
            CvExperienceEntry(
                role=_optional_str(item.get("role")),
                company=_optional_str(item.get("company")),
                period=_optional_str(item.get("period")),
                highlights=_str_tuple(item.get("highlights")),
            ),
        )
    return tuple(entries)


def _skill_groups_tuple(value: object) -> tuple[CvSkillGroup, ...]:
    if not isinstance(value, list):
        return ()
    groups: list[CvSkillGroup] = []
    for item in value:
        if not isinstance(item, dict):
            continue
        groups.append(
            CvSkillGroup(
                category=_optional_str(item.get("category")),
                skills=_str_tuple(item.get("skills")),
            ),
        )
    return tuple(groups)


def _str_tuple(value: object) -> tuple[str, ...]:
    if not isinstance(value, list):
        return ()
    return tuple(
        item.strip() for item in value if isinstance(item, str) and item.strip()
    )


def _required_str(value: object) -> str:
    return _optional_str(value)


def _optional_str(value: object) -> str:
    if not isinstance(value, str):
        return ""
    return value.strip()
