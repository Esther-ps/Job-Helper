"""Contrastación del CV adaptado con el modelo y el perfil (campos estructurados)."""

from __future__ import annotations

import re

from job_helper.application.cover_letter_profile_evidence import (
    certification_claims_grounded,
    education_claims_grounded,
    mastery_objects_not_in_profile,
    years_claim_supported,
)
from job_helper.domain.adapted_cv import AdaptedCvContent, CvExperienceEntry
from job_helper.domain.text_matching import normalize_text

_YEAR = re.compile(r"\b(19|20)\d{2}\b")
_EDUCATION_HEADING = re.compile(
    r"^##\s+(formación|formacion|education)\s*$",
    re.IGNORECASE | re.MULTILINE,
)
_EXPERIENCE_HEADING = re.compile(
    r"^##\s+(experiencia|experience)\s*$",
    re.IGNORECASE | re.MULTILINE,
)
_EXP_SUBHEADING = re.compile(r"^###\s+(.+)$", re.MULTILINE)
_PRACTICE_HINT = re.compile(
    r"\b(prácticas?|practicas?|internship|becario|becaria)\b",
    re.IGNORECASE,
)


def validate_adapted_cv_content(
    content: AdaptedCvContent,
    *,
    cv_model_text: str,
    profile_text: str,
    candidate_full_name: str,
) -> tuple[bool, str]:
    flat = _flatten_content(content)
    if not flat.strip():
        return False, "El currículum adaptado está vacío."
    if candidate_full_name.strip():
        if _name_leaks_into_content(content, candidate_full_name):
            return (
                False,
                "el cuerpo incluye el nombre del candidato "
                "(debe añadirse solo en local).",
            )
    invented = mastery_objects_not_in_profile(
        flat,
        profile_text=profile_text,
        cv_model_text=cv_model_text,
    )
    if invented:
        return False, "El currículum atribuye competencias sin respaldo en el modelo."
    if not years_claim_supported(
        flat,
        profile_text=profile_text,
        cv_model_text=cv_model_text,
    ):
        return False, "El currículum cita años de experiencia sin respaldo."
    if not education_claims_grounded(
        flat,
        profile_text=profile_text,
        cv_model_text=cv_model_text,
    ):
        return False, "La formación citada no está respaldada por el modelo."
    if not certification_claims_grounded(
        flat,
        profile_text=profile_text,
        cv_model_text=cv_model_text,
    ):
        return False, "Las certificaciones citadas no están respaldadas por el modelo."
    exp_blocks = _extract_section(cv_model_text, _EXPERIENCE_HEADING)
    edu_blocks = _extract_section(cv_model_text, _EDUCATION_HEADING)
    model_companies = _companies_from_experience_section(exp_blocks)
    model_roles = _roles_from_experience_section(exp_blocks)
    edu_only = _education_phrases(edu_blocks)
    for entry in content.experience:
        company = entry.company.strip()
        role = entry.role.strip()
        if company and not _phrase_in_model(company, model_companies, edu_only):
            return (
                False,
                f"La empresa «{company}» no aparece como experiencia en el modelo.",
            )
        if role and model_roles and not _phrase_in_model(role, model_roles, ()):
            combined = f"{role} {company}".strip()
            if combined and not _heading_fragment_in_model(combined, exp_blocks):
                return (
                    False,
                    f"El cargo «{role}» no está respaldado por el modelo.",
                )
        if company and _looks_like_education_entry(company, edu_only):
            return (
                False,
                "Una formación del modelo aparece como experiencia laboral.",
            )
    for line in content.education:
        text = line.strip()
        if text and not _education_line_grounded(text, edu_blocks, cv_model_text):
            return False, "La formación generada no está respaldada por el modelo."
    if not _experience_reverse_chronological(content.experience):
        return False, "La experiencia no está en orden cronológico inverso."
    return True, ""


def _flatten_content(content: AdaptedCvContent) -> str:
    parts: list[str] = [content.professional_title, *content.profile_bullets]
    for entry in content.experience:
        parts.extend(
            (entry.role, entry.company, entry.period, *entry.highlights),
        )
    for group in content.skill_groups:
        parts.extend((group.category, *group.skills))
    parts.extend(content.education)
    parts.extend(content.languages)
    return "\n".join(part for part in parts if part.strip())


def _name_leaks_into_content(content: AdaptedCvContent, full_name: str) -> bool:
    tokens = [token for token in full_name.split() if len(token) > 2]
    if len(tokens) < 2:
        needle = normalize_text(full_name)
        if not needle:
            return False
        return needle in normalize_text(_flatten_content(content))
    flat = normalize_text(_flatten_content(content))
    return all(normalize_text(token) in flat for token in tokens[:2])


def _extract_section(text: str, heading: re.Pattern[str]) -> str:
    match = heading.search(text)
    if not match:
        return ""
    start = match.end()
    rest = text[start:]
    next_sec = re.search(r"^##\s+", rest, re.MULTILINE)
    if next_sec:
        return rest[: next_sec.start()]
    return rest


def _companies_from_experience_section(section: str) -> tuple[str, ...]:
    found: list[str] = []
    for raw in _EXP_SUBHEADING.findall(section):
        company = _company_from_heading(raw)
        if company:
            found.append(company)
    return tuple(found)


def _roles_from_experience_section(section: str) -> tuple[str, ...]:
    found: list[str] = []
    for raw in _EXP_SUBHEADING.findall(section):
        role = _role_from_heading(raw)
        if role:
            found.append(role)
    return tuple(found)


def _company_from_heading(heading: str) -> str:
    if "—" in heading:
        parts = heading.split("—", 1)
        tail = parts[1].strip()
        return _strip_period_suffix(tail)
    if " - " in heading:
        parts = heading.split(" - ", 1)
        tail = parts[1].strip()
        return _strip_period_suffix(tail)
    return ""


def _role_from_heading(heading: str) -> str:
    if "—" in heading:
        return heading.split("—", 1)[0].strip()
    if " - " in heading:
        return heading.split(" - ", 1)[0].strip()
    return heading.strip()


def _strip_period_suffix(text: str) -> str:
    if "(" in text:
        return text[: text.rfind("(")].strip()
    return text.strip()


def _education_phrases(education_section: str) -> tuple[str, ...]:
    lines: list[str] = []
    for line in education_section.splitlines():
        stripped = line.strip().lstrip("-").strip()
        if stripped:
            lines.append(stripped)
    return tuple(lines)


def _phrase_in_model(
    phrase: str,
    experience_phrases: tuple[str, ...],
    education_phrases: tuple[str, ...],
) -> bool:
    normalized = normalize_text(phrase)
    if not normalized:
        return True
    for candidate in (*experience_phrases, *education_phrases):
        if (
            normalized in normalize_text(candidate)
            or normalize_text(
                candidate,
            )
            in normalized
        ):
            return True
    return False


def _heading_fragment_in_model(fragment: str, experience_section: str) -> bool:
    needle = normalize_text(fragment)
    return needle in normalize_text(experience_section)


def _looks_like_education_entry(
    company: str, education_phrases: tuple[str, ...]
) -> bool:
    norm_company = normalize_text(company)
    for edu in education_phrases:
        edu_norm = normalize_text(edu)
        if not edu_norm:
            continue
        if norm_company in edu_norm or edu_norm in norm_company:
            if not _PRACTICE_HINT.search(company) and not _PRACTICE_HINT.search(edu):
                return True
    return False


def _education_line_grounded(
    line: str,
    education_section: str,
    cv_model_text: str,
) -> bool:
    needle = normalize_text(line)
    if needle in normalize_text(education_section):
        return True
    return needle in normalize_text(cv_model_text)


def _experience_reverse_chronological(
    experience: tuple[CvExperienceEntry, ...],
) -> bool:
    years: list[int] = []
    for entry in experience:
        period = entry.period
        match = _YEAR.search(period)
        if match:
            years.append(int(match.group()))
    if len(years) < 2:
        return True
    return all(years[i] >= years[i + 1] for i in range(len(years) - 1))
