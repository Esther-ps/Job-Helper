"""Contrastación del CV adaptado con el modelo y el perfil (campos estructurados)."""

from __future__ import annotations

import re
from dataclasses import dataclass

from job_helper.application.cover_letter_profile_evidence import (
    certification_claims_grounded,
    education_claims_grounded,
    mastery_objects_not_in_profile,
    normalized_profile_corpus,
    years_claim_supported,
)
from job_helper.domain.adapted_cv import AdaptedCvContent, CvExperienceEntry
from job_helper.domain.text_matching import normalize_text

_YEAR = re.compile(r"\b(19|20)\d{2}\b")
_QUANTIFIED = re.compile(r"\d+[\d.,]*\s*%?|\d+")
_EDUCATION_HEADING = re.compile(
    r"^##\s+(formación|formacion|education)\s*$",
    re.IGNORECASE | re.MULTILINE,
)
_EXPERIENCE_HEADING = re.compile(
    r"^##\s+(experiencia|experience)\s*$",
    re.IGNORECASE | re.MULTILINE,
)
_SKILLS_HEADING = re.compile(
    r"^##\s+(aptitudes|skills|competencias)\s*$",
    re.IGNORECASE | re.MULTILINE,
)
_LANGUAGES_HEADING = re.compile(
    r"^##\s+(idiomas|languages)\s*$",
    re.IGNORECASE | re.MULTILINE,
)
_EXP_SUBHEADING = re.compile(r"^###\s+(.+)$", re.MULTILINE)
_PRACTICE_HINT = re.compile(
    r"\b(prácticas?|practicas?|internship|becario|becaria)\b",
    re.IGNORECASE,
)
_LEVEL_HINT = re.compile(
    r"\b(nativo|nativa|b1|b2|c1|c2|a1|a2|fluente|fluido|avanzado|intermedio|"
    r"basic|intermediate|advanced|native)\b",
    re.IGNORECASE,
)
_CEFR_LEVEL = re.compile(r"\b[a-c][12]\b", re.IGNORECASE)
_LANGUAGE_ALIASES: dict[str, frozenset[str]] = {
    "espanol": frozenset({"espanol", "spanish", "castellano"}),
    "ingles": frozenset({"ingles", "english"}),
    "frances": frozenset({"frances", "french"}),
    "aleman": frozenset({"aleman", "german", "deutsch"}),
    "catalan": frozenset({"catalan", "catala", "catalán"}),
    "portugues": frozenset({"portugues", "portuguese"}),
}


@dataclass(frozen=True, slots=True)
class _ModelExperienceEntry:
    role: str
    company: str
    period: str
    block_text: str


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
    skills_block = _extract_section(cv_model_text, _SKILLS_HEADING)
    languages_block = _extract_section(cv_model_text, _LANGUAGES_HEADING)
    model_experience = _parse_model_experience_entries(exp_blocks)
    edu_only = _education_phrases(edu_blocks)
    corpus = normalized_profile_corpus(profile_text, cv_model_text=cv_model_text)

    for entry in content.experience:
        if company := entry.company.strip():
            if _looks_like_education_entry(company, edu_only):
                return (
                    False,
                    "Una formación del modelo aparece como experiencia laboral.",
                )
        grounded_entry, reason = _ground_experience_entry(
            entry,
            model_experience=model_experience,
            education_phrases=edu_only,
            experience_section=exp_blocks,
        )
        if not grounded_entry:
            return False, reason
        highlight_reason = _validate_experience_highlights(entry, corpus=corpus)
        if highlight_reason:
            return False, highlight_reason

    for line in content.education:
        text = line.strip()
        if text and not _education_line_grounded(text, edu_blocks, cv_model_text):
            return False, "La formación generada no está respaldada por el modelo."

    skill_reason = _validate_skill_groups(
        content,
        skills_block=skills_block,
        corpus=corpus,
    )
    if skill_reason:
        return False, skill_reason

    lang_reason = _validate_language_lines(
        content.languages,
        languages_block=languages_block,
        cv_model_text=cv_model_text,
        corpus=corpus,
    )
    if lang_reason:
        return False, lang_reason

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


def _parse_model_experience_entries(section: str) -> tuple[_ModelExperienceEntry, ...]:
    if not section.strip():
        return ()
    matches = list(_EXP_SUBHEADING.finditer(section))
    if not matches:
        return ()
    entries: list[_ModelExperienceEntry] = []
    for index, match in enumerate(matches):
        start = match.end()
        end = matches[index + 1].start() if index + 1 < len(matches) else len(section)
        block = section[start:end].strip()
        heading = match.group(1).strip()
        entries.append(
            _ModelExperienceEntry(
                role=_role_from_heading(heading),
                company=_company_from_heading(heading),
                period=_period_from_heading(heading),
                block_text=block,
            ),
        )
    return tuple(entries)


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


def _period_from_heading(heading: str) -> str:
    if "(" in heading and ")" in heading:
        start = heading.rfind("(")
        end = heading.rfind(")")
        if end > start:
            return heading[start + 1 : end].strip()
    return ""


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


def _ground_experience_entry(
    entry: CvExperienceEntry,
    *,
    model_experience: tuple[_ModelExperienceEntry, ...],
    education_phrases: tuple[str, ...],
    experience_section: str,
) -> tuple[bool, str]:
    company = entry.company.strip()
    role = entry.role.strip()
    period = entry.period.strip()
    if not company and not role:
        return False, "Hay una experiencia sin empresa ni cargo."
    if model_experience:
        for model in model_experience:
            if _joint_experience_match(entry, model):
                return True, ""
        if company and not _phrase_in_model(company, (), education_phrases):
            for model in model_experience:
                if _text_overlap(company, model.company):
                    break
            else:
                if not _heading_fragment_in_model(company, experience_section):
                    return (
                        False,
                        f"La empresa «{company}» no aparece como experiencia "
                        "en el modelo.",
                    )
        if role:
            combined = f"{role} {company}".strip()
            if combined and not _heading_fragment_in_model(
                combined, experience_section
            ):
                if not any(
                    _joint_experience_match(
                        entry,
                        model,
                        require_period=False,
                    )
                    for model in model_experience
                ):
                    return (
                        False,
                        f"El cargo «{role}» no está respaldado por el modelo "
                        f"(empresa o fechas no coinciden).",
                    )
        elif period and not any(
            _period_compatible(period, model.period) for model in model_experience
        ):
            return False, "Las fechas de una experiencia no coinciden con el modelo."
    else:
        if company and not _phrase_in_model(company, (), education_phrases):
            if not _heading_fragment_in_model(company, experience_section):
                return (
                    False,
                    f"La empresa «{company}» no aparece como experiencia en el modelo.",
                )
    return True, ""


def _joint_experience_match(
    generated: CvExperienceEntry,
    model: _ModelExperienceEntry,
    *,
    require_period: bool = True,
) -> bool:
    company_ok = not generated.company.strip() or _text_overlap(
        generated.company,
        model.company,
    )
    role_ok = not generated.role.strip() or _role_matches(
        generated.role,
        model.role,
    )
    period_ok = True
    if require_period and generated.period.strip() and model.period.strip():
        period_ok = _period_compatible(generated.period, model.period)
    return company_ok and role_ok and period_ok


def _role_matches(generated_role: str, model_role: str) -> bool:
    gen = normalize_text(generated_role)
    model = normalize_text(model_role)
    if not gen or not model:
        return True
    if gen in model or model in gen:
        return True
    gen_tokens = _significant_tokens(gen)
    model_tokens = _significant_tokens(model)
    if not gen_tokens or not model_tokens:
        return gen == model
    overlap = set(gen_tokens) & set(model_tokens)
    return len(overlap) >= 1


def _significant_tokens(text: str) -> list[str]:
    raw = re.findall(r"[a-z0-9+#]{3,}", normalize_text(text))
    stop = frozenset({"developer", "desarrollador", "desarrolladora", "engineer"})
    return [token for token in raw if token not in stop or len(token) >= 5]


def _text_overlap(left: str, right: str) -> bool:
    a = normalize_text(left)
    b = normalize_text(right)
    if not a or not b:
        return True
    if a in b or b in a:
        return True
    return bool(set(_significant_tokens(a)) & set(_significant_tokens(b)))


def _period_compatible(generated: str, model: str) -> bool:
    gen_years = {int(m.group()) for m in _YEAR.finditer(generated)}
    model_years = {int(m.group()) for m in _YEAR.finditer(model)}
    if not gen_years or not model_years:
        return True
    return bool(gen_years & model_years)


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


def _validate_experience_highlights(
    entry: CvExperienceEntry,
    *,
    corpus: str,
) -> str:
    for highlight in entry.highlights:
        text = highlight.strip()
        if not text:
            continue
        if not _bullet_grounded(text, corpus=corpus):
            return "Un logro o responsabilidad no está respaldado por el modelo."
        if not _quantified_claim_grounded(text, corpus=corpus):
            return "Un dato cuantificado no está respaldado por el modelo."
    return ""


def _bullet_grounded(text: str, *, corpus: str) -> bool:
    tokens = [t for t in re.findall(r"[a-z0-9]{4,}", normalize_text(text)) if t]
    if len(tokens) < 2:
        needle = normalize_text(text)
        return needle in corpus if needle else True
    hits = sum(1 for token in tokens if token in corpus)
    return hits >= max(1, len(tokens) // 3)


def _quantified_claim_grounded(text: str, *, corpus: str) -> bool:
    numbers = _QUANTIFIED.findall(text)
    if not numbers:
        return True
    for number in numbers:
        compact = normalize_text(number).replace(" ", "")
        if compact and compact not in normalize_text(corpus).replace(" ", ""):
            digits = re.sub(r"\D", "", number)
            if digits and digits not in re.sub(r"\D", "", corpus):
                return False
    return True


def _validate_skill_groups(
    content: AdaptedCvContent,
    *,
    skills_block: str,
    corpus: str,
) -> str:
    skills_corpus = normalize_text(f"{skills_block}\n{corpus}")
    for group in content.skill_groups:
        category = group.category.strip()
        if category and normalize_text(category) not in skills_corpus:
            if not _bullet_grounded(category, corpus=skills_corpus):
                return "Una categoría de aptitudes no está en el modelo."
        for skill in group.skills:
            skill_text = skill.strip()
            if not skill_text:
                continue
            needle = normalize_text(skill_text)
            if needle not in skills_corpus and not _bullet_grounded(
                skill_text,
                corpus=skills_corpus,
            ):
                return f"La aptitud «{skill_text}» no está respaldada por el modelo."
    return ""


def _validate_language_lines(
    languages: tuple[str, ...],
    *,
    languages_block: str,
    cv_model_text: str,
    corpus: str,
) -> str:
    if not languages:
        return ""
    lang_corpus = normalize_text(f"{languages_block}\n{cv_model_text}\n{corpus}")
    model_by_key = _model_language_lines_by_key(languages_block)
    for line in languages:
        text = line.strip()
        if not text:
            continue
        needle = normalize_text(text)
        if needle in lang_corpus:
            continue
        head = _language_line_head(text)
        canonical = _canonical_language_key(head)
        model_line = model_by_key.get(canonical) if canonical else None
        if model_line is None:
            if head and head in lang_corpus:
                model_line = lang_corpus
            else:
                return "Un idioma generado no está respaldado por el modelo."
        if not _language_level_grounded(text, model_line):
            return "Un nivel de idioma no está respaldado por el modelo."
    return ""


def _language_line_head(line: str) -> str:
    without_bullet = line.strip().lstrip("-").strip()
    for separator in (":", "—", "–", "-"):
        if separator in without_bullet:
            return without_bullet.split(separator, 1)[0].strip()
    return without_bullet.split()[0] if without_bullet.split() else without_bullet


def _canonical_language_key(head: str) -> str | None:
    token = normalize_text(head).split()[0] if head.strip() else ""
    if not token:
        return None
    for key, aliases in _LANGUAGE_ALIASES.items():
        if token in aliases:
            return key
    return None


def _model_language_lines_by_key(languages_block: str) -> dict[str, str]:
    mapping: dict[str, str] = {}
    for raw in languages_block.splitlines():
        stripped = raw.strip().lstrip("-").strip()
        if not stripped:
            continue
        head = _language_line_head(stripped)
        key = _canonical_language_key(head)
        if key is None:
            continue
        mapping[key] = normalize_text(stripped)
    return mapping


def _language_level_grounded(generated_line: str, model_line: str) -> bool:
    if not _LEVEL_HINT.search(generated_line) and not _CEFR_LEVEL.search(
        generated_line,
    ):
        return True
    generated_norm = normalize_text(generated_line)
    model_norm = normalize_text(model_line)
    for level in _CEFR_LEVEL.findall(generated_norm):
        if level not in model_norm:
            return False
    if re.search(r"\b(native|nativo|nativa)\b", generated_norm):
        if not re.search(r"\b(native|nativo|nativa)\b", model_norm):
            return False
    for match in _LEVEL_HINT.finditer(generated_line):
        token = normalize_text(match.group())
        if token in {"native", "nativo", "nativa"}:
            continue
        if re.fullmatch(r"[a-c][12]", token):
            continue
        if token not in model_norm:
            return False
    return True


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
