"""Zero-cost rule-based, regex, and pattern parser for Admission & Resume forms."""

import json
import os
import re
from typing import Dict, List, Optional, Tuple
import httpx
from rapidfuzz import fuzz

ADMISSION_LABELS: Dict[str, List[str]] = {
    "full_name": ["full name", "student name", "applicant name", "name of student", "candidate name", "name"],
    "dob": ["date of birth", "dob", "birth date", "d.o.b"],
    "gender": ["gender", "sex"],
    "email": ["email", "email id", "e-mail", "email address"],
    "phone": ["phone", "mobile", "mobile no", "contact no", "phone number", "contact"],
    "guardian_name": ["guardian name", "father name", "father's name", "parent name", "mother name", "guardian"],
    "address": ["address", "permanent address", "residential address", "correspondence address", "city"],
    "tenth_percentage": ["10th percentage", "10th marks", "ssc percentage", "ssc marks", "class 10", "10th %", "matric"],
    "twelfth_percentage": ["12th percentage", "12th marks", "hsc percentage", "hsc marks", "class 12", "12th %", "intermediate"],
    "course": ["course", "course applied", "program", "branch", "stream", "degree"],
    "category": ["category", "caste category", "reservation"],
}

RESUME_LABELS: Dict[str, List[str]] = {
    "full_name": ["full name", "name", "candidate name"],
    "email": ["email", "email id", "e-mail"],
    "phone": ["phone", "mobile", "contact", "phone number", "mobile no"],
    "location": ["location", "address", "city", "residing at"],
    "linkedin": ["linkedin", "linkedin url", "linkedin profile"],
    "github": ["github", "github url", "github profile"],
    "skills": ["skills", "technical skills", "core competencies", "technologies", "tech stack"],
    "education": ["education", "academic background", "qualification", "degree"],
    "experience": ["experience", "work experience", "professional experience", "employment", "internship", "work history"],
    "projects": ["projects", "technical projects", "featured projects", "featured ai/ml projects", "additional projects", "personal projects", "key projects"],
    "certifications": ["certifications", "certifications & awards", "certifications & achievements", "certificates", "awards", "achievements"],
    "summary": ["summary", "professional summary", "career summary", "profile", "objective", "career objective", "about me"],
}

# Maps canonical section group -> keyword triggers for flexible heading matching
SECTION_GROUPS: Dict[str, List[str]] = {
    "summary": ["summary", "profile", "objective", "about me"],
    "skills": ["skills", "competencies", "technologies", "tech stack"],
    "education": ["education", "academic background", "qualification"],
    "experience": ["experience", "employment", "internship", "work history"],
    "projects": ["projects"],
    "certifications": ["certifications", "certificates", "achievements", "awards"],
}

EMAIL_RE = re.compile(r"[a-zA-Z0-9._%+\-]+@[a-zA-Z0-9.\-]+\.[a-zA-Z]{2,}")
PHONE_RE = re.compile(r"\+\d{1,3}[\s\-]?\d{6,14}\b|(?:\+?91[\s\-]?)?[6-9]\d{4}[\s\-]?\d{5}\b|\b\d{10}\b")
DOB_RE = re.compile(
    r"\b(?:\d{1,2}[/\-\.]\d{1,2}[/\-\.]\d{2,4}|\d{4}[/\-\.]\d{1,2}[/\-\.]\d{1,2}|"
    r"\d{1,2}\s+(?:Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|Oct|Nov|Dec)[a-z]*[\s,]+\d{4})\b",
    re.IGNORECASE,
)
PCT_RE = re.compile(r"\b(\d{2}(?:\.\d{1,2})?)\s*%")
CGPA_RE = re.compile(r"\b(\d\.\d{1,2})\s*(?:CGPA|GPA)\b", re.IGNORECASE)
LINKEDIN_RE = re.compile(r"(?:https?://)?(?:www\.)?linkedin\.com/in/[a-zA-Z0-9\-_]+/?", re.IGNORECASE)
GITHUB_RE = re.compile(r"(?:https?://)?(?:www\.)?github\.com/[a-zA-Z0-9\-_]+/?", re.IGNORECASE)
GENDER_RE = re.compile(r"\b(Male|Female|Other|Non-Binary)\b", re.IGNORECASE)
CATEGORY_RE = re.compile(r"\b(General|OBC|SC|ST|EWS|NT|VJNT)\b", re.IGNORECASE)
COURSE_RE = re.compile(
    r"\b(?:B\.?Tech|B\.?E\.?|M\.?Tech|BCA|MCA|B\.?Sc|M\.?Sc|MBA|BBA|Diploma)[^\n,|]{0,45}",
    re.IGNORECASE,
)
PRINT_NOISE_RE = re.compile(
    r"^(?:\d{1,2}/\d{1,2}/\d{2,4},\s*\d{1,2}:\d{2}\s*[AP]M|\d+/\d+|https?://\S+\.html)$",
    re.IGNORECASE,
)
BULLET_ONLY_RE = re.compile(r"^[●•▪◦\-–—*]+$")


def _classify_heading(line: str) -> Optional[str]:
    """Return canonical section group if `line` looks like a section header, else None."""
    clean = line.replace("**", "").lstrip("#-•● ").rstrip(":").strip()
    if not clean or len(clean) > 48 or "@" in clean:
        return None
    # Reject lines with ':' followed by values (e.g., 'Programming: Python, C++')
    if ":" in line and not line.strip().endswith(":"):
        return None
    low = clean.lower()
    for group, keywords in SECTION_GROUPS.items():
        if any(low == kw or low.endswith(" " + kw) or low.startswith(kw + " ") or f" {kw} " in f" {low} " for kw in keywords):
            # Must be short heading-like (<= 5 words)
            if len(low.split()) <= 5:
                return group
    return None


def _split_inline_heading(line: str) -> Tuple[Optional[str], str]:
    """Detect standalone OR inline ALL-CAPS/numbered sidebar headings like '01 PROFILE text...'."""
    group = _classify_heading(line)
    if group is not None:
        return group, ""

    # Match optional '01 ' prefix + ALL-CAPS heading keyword at start of line + trailing content
    m = re.match(
        r"^(?:\d{1,2}\s+)?(PROFILE|SUMMARY|PROFESSIONAL SUMMARY|EXPERIENCE|WORK EXPERIENCE|"
        r"EDUCATION|SKILLS|TECHNICAL SKILLS|PROJECTS|CERTIFICATIONS|ACHIEVEMENTS)\b[:\s\-]*(.+)$",
        line.strip(),
    )
    if m:
        kw = m.group(1).lower()
        rest = m.group(2).strip()
        for grp, keywords in SECTION_GROUPS.items():
            if any(k in kw for k in keywords):
                return grp, rest
    return None, line


def detect_form_type(text: str) -> str:
    """Automatically classify document as 'admission' or 'resume' based on structural cues."""
    low = text.lower()
    admission_score = sum(
        1
        for kw in [
            "admission", "guardian", "father name", "father's name", "date of birth", "dob",
            "10th", "ssc", "12th", "hsc", "category", "caste", "course applied", "applicant",
        ]
        if kw in low
    )
    resume_score = sum(
        1
        for kw in [
            "resume", "curriculum vitae", "professional summary", "technical skills",
            "work experience", "professional experience", "projects", "linkedin",
            "github", "certifications", "internship",
        ]
        if kw in low
    )
    return "resume" if resume_score > admission_score else "admission"


def _clean_val(val: str) -> str:
    val = re.sub(r"^[\s:\-|•●]+", "", val).strip()
    return re.sub(r"\s{2,}", " ", val)


def _match_label(raw_label: str, label_map: Dict[str, List[str]]) -> Optional[str]:
    clean = re.sub(r"[^a-z0-9\s%]", " ", raw_label.lower()).strip()
    if not clean or len(clean) > 40:
        return None
    best_field = None
    best_score = 0
    for field, synonyms in label_map.items():
        for syn in synonyms:
            if clean == syn:
                return field
            score = fuzz.ratio(clean, syn)
            if score > best_score:
                best_score = score
                best_field = field
    return best_field if best_score >= 78 else None


def _extract_kv_pairs(text: str, label_map: Dict[str, List[str]], skip_multiline_sections: bool = False) -> Dict[str, Tuple[str, str]]:
    """Extract key-value pairs from lines, including pipe-separated multi-KV bars."""
    found: Dict[str, Tuple[str, str]] = {}
    lines = [ln.strip() for ln in text.splitlines() if ln.strip()]

    for i, line in enumerate(lines):
        # Split pipe-separated header bars like 'GitHub: username | LinkedIn: slug'
        segments = [seg.strip() for seg in line.split("|")] if "|" in line else [line]
        matched_any_segment = False

        for seg in segments:
            cleaned_seg = seg.replace("**", "").lstrip("#-•● ").strip()
            m = re.match(r"^([^:|\-]{2,42}?)\s*[:\-]\s*(.+)$", cleaned_seg)
            if m:
                raw_k, raw_v = m.group(1).strip(), _clean_val(m.group(2))
                field = _match_label(raw_k, label_map)
                if field and raw_v and field not in found:
                    found[field] = (raw_v, "high")
                    matched_any_segment = True

        if matched_any_segment:
            continue

        cleaned_line = line.replace("**", "").lstrip("#-•● ").strip()
        bare = cleaned_line.rstrip(":").strip()
        if skip_multiline_sections and _classify_heading(cleaned_line) is not None:
            continue
        field = _match_label(bare, label_map)
        if field and field not in found and i + 1 < len(lines):
            next_line = lines[i + 1].replace("**", "").strip()
            if next_line and not _match_label(next_line.split(":")[0], label_map):
                found[field] = (_clean_val(next_line), "medium")

    return found


def _extract_section_blocks(text: str, target_group: str, max_lines: int = 30) -> str:
    """Capture all sections matching `target_group` (supports standalone and 2-col inline headers)."""
    raw_lines = [ln.strip() for ln in text.splitlines()]

    # In 2-column numbered sidebar layouts (e.g. '03 <content>' followed by 'EDUCATION'),
    # swap the standalone heading above its numbered content line so it owns its section.
    lines: List[str] = []
    i = 0
    while i < len(raw_lines):
        if (
            i + 1 < len(raw_lines)
            and re.match(r"^0[1-9]\s+\S+", raw_lines[i])
            and _split_inline_heading(raw_lines[i + 1])[0] is not None
        ):
            lines.append(raw_lines[i + 1])
            lines.append(re.sub(r"^0[1-9]\s+", "", raw_lines[i]))
            i += 2
        else:
            lines.append(raw_lines[i])
            i += 1

    capturing = False
    collected: List[str] = []
    pending_bullet = False

    for line in lines:
        if PRINT_NOISE_RE.match(line) or not line:
            continue
        if re.match(r"^\d{1,2}$", line):
            continue

        heading_group, remainder = _split_inline_heading(line)
        if heading_group is not None:
            if heading_group == target_group:
                capturing = True
                if collected and not remainder:
                    collected.append(f"\n[{line.strip()}]")
                if remainder:
                    collected.append(remainder.replace("**", "").strip())
            else:
                capturing = False
            pending_bullet = False
            continue

        if capturing:
            if BULLET_ONLY_RE.match(line):
                pending_bullet = True
                continue
            cleaned = line.replace("**", "").strip()
            if pending_bullet:
                cleaned = f"• {cleaned.lstrip('●• ')}"
                pending_bullet = False
            collected.append(cleaned)
            if len(collected) >= max_lines:
                break

    return "\n".join(c for c in collected if c).strip()


def _extract_top_name(text: str) -> str:
    for line in text.splitlines()[:6]:
        clean = line.replace("**", "").lstrip("# ").strip()
        if not clean or len(clean) < 3 or len(clean) > 45:
            continue
        if any(x in clean.lower() for x in ["resume", "curriculum vitae", "cv", "admission", "form", "@", "http", "phone", "mobile"]):
            continue
        if re.match(r"^[A-Za-z][A-Za-z\s\.]{2,40}$", clean):
            return clean
    return ""


def _extract_header_location(text: str) -> str:
    for line in text.splitlines()[:8]:
        sep = "|" if "|" in line else ("/" if "/" in line else None)
        if sep and "@" in line:
            for p in [seg.strip() for seg in line.split(sep)]:
                if p and "@" not in p and not PHONE_RE.search(p) and not any(k in p.lower() for k in ["linkedin", "github", "leetcode", "http"]):
                    if "," in p or len(p) > 8:
                        return p
    return ""


def _normalize_social(val: str, domain: str) -> str:
    val = val.strip()
    if not val:
        return ""
    if "http" in val.lower() or domain in val.lower():
        return val
    # Username/slug only -> normalize to full URL
    slug = val.lstrip("@/")
    return f"https://{domain}/{slug}"


TECH_WORDS_RE = re.compile(
    r"\b(FastAPI|PostgreSQL|JavaScript|TypeScript|GitHub|LinkedIn|LeetCode|CodeChef|"
    r"EduTech|VaultAI|EngiPlanner|TaskAgent|Next\.js|Chart\.js|Scikit-Learn|PyTorch|TensorFlow)\b"
)


def _fix_ocr_spacing(val: str) -> str:
    """Insert missing spaces in OCR-merged words while preserving known tech CamelCase."""
    placeholders: Dict[str, str] = {}

    def _stash(m: re.Match) -> str:
        key = f"__TECH{len(placeholders)}__"
        placeholders[key] = m.group(0)
        return key

    masked = TECH_WORDS_RE.sub(_stash, val)
    masked = re.sub(r"([a-z])([A-Z])", r"\1 \2", masked)
    masked = re.sub(r"(\d)([A-Za-z]{3,})", r"\1 \2", masked)
    masked = re.sub(r",([A-Za-z])", r", \1", masked)
    for k, orig in placeholders.items():
        masked = masked.replace(k, orig)
    return masked


def _try_local_ollama(text: str, form_type: str, fields: List[str]) -> Optional[Dict[str, str]]:
    model = os.getenv("OLLAMA_MODEL", "").strip()
    if not model:
        return None
    ollama_url = os.getenv("OLLAMA_URL", "http://localhost:11434/api/generate")
    prompt = (
        f"Extract the following fields for a {form_type} form from the text below. "
        f"Return ONLY valid JSON with keys {fields}. Use empty string if missing.\n\nText:\n{text[:3500]}"
    )
    try:
        resp = httpx.post(ollama_url, json={"model": model, "prompt": prompt, "stream": False, "format": "json"}, timeout=15.0)
        if resp.status_code == 200:
            raw = resp.json().get("response", "{}")
            parsed = json.loads(raw)
            if isinstance(parsed, dict):
                return {k: str(parsed.get(k, "")).strip() for k in fields}
    except Exception:
        return None
    return None


def _parse_admission(text: str) -> Tuple[Dict[str, str], Dict[str, str]]:
    fields = list(ADMISSION_LABELS.keys())
    data = {f: "" for f in fields}
    conf = {f: "low" for f in fields}

    kv = _extract_kv_pairs(text, ADMISSION_LABELS)
    for k, (val, c) in kv.items():
        data[k] = val
        conf[k] = c

    if not data["full_name"]:
        inferred = _extract_top_name(text)
        if inferred:
            data["full_name"], conf["full_name"] = inferred, "medium"

    if not data["email"]:
        m = EMAIL_RE.search(text)
        if m:
            data["email"], conf["email"] = m.group(0), "high"

    if not data["phone"]:
        m = PHONE_RE.search(text)
        if m:
            data["phone"], conf["phone"] = re.sub(r"\s+", "", m.group(0)), "high"

    if not data["address"]:
        loc = _extract_header_location(text)
        if loc:
            data["address"], conf["address"] = loc, "medium"

    if not data["course"]:
        m = COURSE_RE.search(text)
        if m:
            data["course"], conf["course"] = m.group(0).strip(), "medium"

    if not data["dob"]:
        for line in text.splitlines():
            if any(k in line.lower() for k in ["dob", "birth", "d.o.b"]):
                m = DOB_RE.search(line)
                if m:
                    data["dob"], conf["dob"] = m.group(0), "high"
                    break

    if not data["gender"]:
        m = GENDER_RE.search(text)
        if m:
            data["gender"], conf["gender"] = m.group(1).capitalize(), "medium"

    if not data["category"]:
        m = CATEGORY_RE.search(text)
        if m:
            data["category"], conf["category"] = m.group(1).upper(), "medium"

    lines = text.splitlines()
    for i, line in enumerate(lines):
        low = line.lower()
        window = line + " " + (lines[i + 1] if i + 1 < len(lines) else "") + " " + (lines[i + 2] if i + 2 < len(lines) else "")
        if not data["tenth_percentage"] and any(k in low for k in ["10th", "ssc", "matric", "class x "]):
            pm = PCT_RE.search(window) or CGPA_RE.search(window)
            if pm:
                data["tenth_percentage"], conf["tenth_percentage"] = pm.group(0), "high"
        if not data["twelfth_percentage"] and any(k in low for k in ["12th", "hsc", "intermediate", "class xii", "higher secondary"]):
            pm = PCT_RE.search(window) or CGPA_RE.search(window)
            if pm:
                data["twelfth_percentage"], conf["twelfth_percentage"] = pm.group(0), "high"

    for f in fields:
        if data[f] and f in {"full_name", "guardian_name", "course", "address"}:
            data[f] = re.sub(r"([a-z])([A-Z])", r"\1 \2", data[f])
        if not data[f]:
            conf[f] = "low"

    return data, conf


def _parse_resume(text: str) -> Tuple[Dict[str, str], Dict[str, str]]:
    fields = list(RESUME_LABELS.keys())
    data = {f: "" for f in fields}
    conf = {f: "low" for f in fields}

    kv = _extract_kv_pairs(text, RESUME_LABELS, skip_multiline_sections=True)
    for k, (val, c) in kv.items():
        data[k] = val
        conf[k] = c

    if data["linkedin"]:
        data["linkedin"] = _normalize_social(data["linkedin"], "linkedin.com/in")
    if data["github"]:
        data["github"] = _normalize_social(data["github"], "github.com")

    if not data["email"]:
        m = EMAIL_RE.search(text)
        if m:
            data["email"], conf["email"] = m.group(0), "high"

    if not data["phone"]:
        m = PHONE_RE.search(text)
        if m:
            data["phone"], conf["phone"] = re.sub(r"\s+", "", m.group(0)), "high"

    if not data["linkedin"]:
        m = LINKEDIN_RE.search(text)
        if m:
            data["linkedin"], conf["linkedin"] = m.group(0), "high"

    if not data["github"]:
        m = GITHUB_RE.search(text)
        if m:
            data["github"], conf["github"] = m.group(0), "high"

    if not data["location"]:
        loc = _extract_header_location(text)
        if loc:
            data["location"], conf["location"] = loc, "medium"

    if not data["full_name"]:
        inferred = _extract_top_name(text)
        if inferred:
            data["full_name"], conf["full_name"] = inferred, "medium"

    for group in ["skills", "education", "experience", "projects", "certifications", "summary"]:
        if not data[group]:
            sec = _extract_section_blocks(text, group)
            if sec:
                data[group], conf[group] = sec, "medium"

    for f in fields:
        if data[f] and f in {"full_name", "location", "education", "experience", "summary"}:
            data[f] = _fix_ocr_spacing(data[f])
        if not data[f]:
            conf[f] = "low"

    return data, conf


def parse_document(text: str, form_type: str) -> Tuple[Dict[str, str], Dict[str, str]]:
    """Parse extracted text into structured form_data and per-field confidence."""
    if form_type == "admission":
        data, conf = _parse_admission(text)
    elif form_type == "resume":
        data, conf = _parse_resume(text)
    else:
        raise ValueError(f"Unsupported form_type: {form_type}")

    missing = [k for k, v in data.items() if not v]
    if missing:
        ollama_data = _try_local_ollama(text, form_type, missing)
        if ollama_data:
            for k in missing:
                if ollama_data.get(k):
                    data[k] = ollama_data[k]
                    conf[k] = "medium"

    return data, conf
