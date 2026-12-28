from __future__ import annotations

import re


SECTION_NAMES = (
    "SUMMARY",
    "TECHNICAL SKILLS",
    "PROFESSIONAL EXPERIENCE",
    "CORE ENGINEERING STRENGTHS",
    "SELECTED PROJECTS",
    "CERTIFICATIONS",
    "EDUCATION",
)


def _section(text: str, name: str) -> str:
    pattern = rf"\b{re.escape(name)}\b"
    match = re.search(pattern, text, flags=re.IGNORECASE)
    if not match:
        return ""
    start = match.end()
    following = [
        candidate
        for candidate in (
            re.search(rf"\b{re.escape(other)}\b", text[start:], flags=re.IGNORECASE)
            for other in SECTION_NAMES
            if other.upper() != name.upper()
        )
        if candidate
    ]
    end = min((start + candidate.start() for candidate in following), default=len(text))
    return text[start:end].strip(" \n:-")


def extract_profile_sections(resume_text: str) -> dict[str, str]:
    normalized = " ".join(resume_text.split())
    return {
        "summary": _section(normalized, "SUMMARY"),
        "skills": _section(normalized, "TECHNICAL SKILLS"),
        "experience": _section(normalized, "PROFESSIONAL EXPERIENCE"),
        "strengths": _section(normalized, "CORE ENGINEERING STRENGTHS"),
        "projects": _section(normalized, "SELECTED PROJECTS"),
    }


def summarize_text(text: str, limit: int = 800) -> str:
    text = " ".join(text.split())
    if len(text) <= limit:
        return text
    cutoff = text.rfind(" ", 0, limit)
    return text[: cutoff if cutoff > 0 else limit].rstrip(" .,;") + "..."


def skill_groups(skills_text: str) -> dict[str, list[str]]:
    groups: dict[str, list[str]] = {}
    current = "Skills"
    for piece in re.split(r"\s+(?=[A-Z][A-Za-z &]+:\s)", skills_text):
        match = re.match(r"([A-Za-z &]+):\s*(.+)", piece)
        if match:
            current = match.group(1).strip()
            value = match.group(2)
        else:
            value = piece
        values = [
            item.strip(" .•\n")
            for item in re.split(r"[,\|]", value)
            if item.strip(" .•\n")
        ]
        groups.setdefault(current, []).extend(values)
    return groups
