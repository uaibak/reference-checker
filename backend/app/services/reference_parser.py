"""Regex-first reference parser with optional LLM-assisted extraction.

The parser never fabricates bibliographic fields. Missing fields stay None and
are reported in ``parse_notes`` so the record can be queued for manual review.
"""

from __future__ import annotations

import re
import unicodedata
from dataclasses import dataclass, field

from app.config import get_settings

NUMBERED_RE = re.compile(r"^\s*(?:\[(\d{1,5})\]|\((\d{1,5})\)|(\d{1,5})[.)])\s+")
YEAR_RE = re.compile(r"\((1[5-9]\d{2}|20\d{2}|21\d{2})([a-z]?)\)")
BARE_YEAR_RE = re.compile(r"\b(1[5-9]\d{2}|20\d{2}|21\d{2})([a-z]?)\b")
DOI_RE = re.compile(r"\b10\.\d{4,9}/[^\s<>\"'()\[\]]+", re.IGNORECASE)
VOL_PAGES_RE = re.compile(
    r"(?P<volume>\d{1,4}[A-Za-z]?)\s*(?:\((?P<issue>\d{1,4}[A-Za-z]?)\))?\s*[:：]\s*"
    r"(?P<pages>\d+\s*[-–—]\s*\d+|[A-Za-z][A-Za-z0-9]*\d+|[eE]\d+|\d+)"
)
PAGE_RANGE_RE = re.compile(r"\b(\d+)\s*[-–—]\s*(\d+)\b")
ARTICLE_ID_RE = re.compile(r"\b[A-Za-z][A-Za-z0-9]*\d+\b")
INITIALS_RE = re.compile(r"^(?:[A-ZÀ-ÖØ-Þ]\.\s*){1,4}$")
BULLET_RE = re.compile(r"^\s*[-•*]\s+")
# GB/T 7714 document-type markers: [J] journal, [M] book, [D] thesis,
# [Z] report/standard, [C] conference, etc.
TYPE_MARKER_RE = re.compile(r"\[(J|M|D|C|R|S|P|Z|N|G|EB/OL|DB/OL|CP/OL)\]", re.IGNORECASE)
ORG_AUTHOR_RE = re.compile(
    r"\b(Co\.?|Ltd\.?|Inc\.?|Corp\.?|Company|University|Institute|Group|Biotech)\b",
    re.IGNORECASE,
)
TYPE_MARKER_MAP = {
    "J": "Article",
    "M": "Book",
    "D": "Thesis",
    "C": "Conference paper",
    "R": "Report",
    "S": "Standard",
    "P": "Patent",
    "Z": "Report",
    "N": "Newspaper article",
    "G": "Book",
    "EB/OL": "Web resource",
    "DB/OL": "Web resource",
    "CP/OL": "Web resource",
}


@dataclass
class ParsedReference:
    reference_number: str | None
    original_citation: str
    authors: list[str] = field(default_factory=list)
    first_author: str | None = None
    year: str | None = None
    title: str | None = None
    journal: str | None = None
    volume: str | None = None
    issue: str | None = None
    pages: str | None = None
    doi: str | None = None
    publication_type: str | None = None
    parsing_confidence: float = 0.0
    needs_review: bool = False
    parse_notes: list[str] = field(default_factory=list)

    def as_dict(self) -> dict:
        return {
            "reference_number": self.reference_number,
            "original_citation": self.original_citation,
            "authors": self.authors,
            "first_author": self.first_author,
            "year": self.year,
            "title": self.title,
            "journal": self.journal,
            "volume": self.volume,
            "issue": self.issue,
            "pages": self.pages,
            "doi": self.doi,
            "publication_type": self.publication_type,
            "parsing_confidence": self.parsing_confidence,
            "needs_review": self.needs_review,
            "parse_notes": self.parse_notes,
        }


def _is_reference_start(line: str) -> bool:
    stripped = line.strip()
    if not stripped:
        return False
    if NUMBERED_RE.match(stripped) or BULLET_RE.match(stripped):
        return True
    if not stripped[0].isupper():
        return False
    head = stripped[:180]
    return bool(YEAR_RE.search(head)) and len(head) > 25


def split_references(text: str) -> list[str]:
    """Split pasted/imported bibliography text while preserving line breaks."""
    normalized = text.replace("\r\n", "\n").replace("\r", "\n").lstrip("\ufeff")
    lines = normalized.split("\n")
    starts = [i for i, line in enumerate(lines) if _is_reference_start(line)]

    if starts:
        if starts[0] > 0 and any(lines[i].strip() for i in range(starts[0])):
            starts.insert(0, 0)
        blocks: list[str] = []
        for pos, start in enumerate(starts):
            end = starts[pos + 1] if pos + 1 < len(starts) else len(lines)
            block = "\n".join(lines[start:end]).strip()
            if block:
                blocks.append(block)
        return blocks

    # No recognisable author-year starts: fall back to blank-line paragraphs.
    paragraphs = re.split(r"\n\s*\n", normalized)
    blocks = [p.strip() for p in paragraphs if p.strip()]
    if len(blocks) == 1:
        blocks = [line.strip() for line in lines if line.strip()]
    return blocks


def parse_author_list(text: str) -> list[str]:
    """Split an author segment into individual author strings."""
    cleaned = re.sub(r"\s+and\s+", " & ", text, flags=re.IGNORECASE)
    cleaned = re.sub(r"\s+et\s+al\.?", "", cleaned, flags=re.IGNORECASE)
    cleaned = re.sub(r"^\s*(?:by|edited by)\s+", "", cleaned, flags=re.IGNORECASE)
    raw_parts = [p.strip(" ,;&") for p in re.split(r"\s*(?:&|,)\s*", cleaned) if p.strip()]

    authors: list[str] = []
    for part in raw_parts:
        if INITIALS_RE.match(part) and authors:
            authors[-1] = f"{authors[-1]}, {part}"
        elif part and not INITIALS_RE.match(part):
            authors.append(part)
        elif part and not authors:
            authors.append(part)
    return authors


def first_author_surname(authors: list[str]) -> str | None:
    if not authors:
        return None
    first = authors[0].strip()
    if "," in first:
        return first.split(",", 1)[0].strip() or None
    tokens = first.split()
    if not tokens:
        return None
    if len(tokens) == 1:
        return tokens[0]
    tail = tokens[1:]
    if all(len(t.strip(".")) == 1 for t in tail):
        return tokens[0]
    return tokens[-1]


def _clean_title(value: str) -> str:
    value = re.sub(r"\s+", " ", value)
    return value.strip(" .,;:")


def _infer_publication_type(text: str, journal: str | None) -> str:
    lowered = text.lower()
    if "phd thesis" in lowered or "ph.d. thesis" in lowered or "dissertation" in lowered:
        return "Thesis"
    if re.search(r"\b(university|press|publisher)\b.*\b(\d+\s*pp\.?|pages)\b", lowered):
        return "Book"
    if " in:" in lowered.lower() or "chapter" in lowered:
        return "Book chapter"
    if "preprint" in lowered or "arxiv" in lowered:
        return "Preprint"
    if "protocol" in lowered:
        return "Protocol"
    return "Article" if journal else "Unknown"


def _llm_fill_missing(text: str, parsed: ParsedReference) -> None:
    """Fill only missing fields from an optional OpenAI-compatible endpoint."""
    settings = get_settings()
    if not settings.llm_api_url:
        return
    import httpx

    prompt = (
        "Extract bibliographic fields from the reference below. Return a JSON object with "
        "keys: authors (list), year, title, journal, volume, issue, pages, doi. "
        "Use null for fields that are not present. Do not guess.\n\n" + text
    )
    try:
        response = httpx.post(
            settings.llm_api_url,
            headers={"Authorization": f"Bearer {settings.llm_api_key or ''}"},
            json={
                "model": settings.llm_model,
                "messages": [{"role": "user", "content": prompt}],
                "response_format": {"type": "json_object"},
            },
            timeout=min(settings.request_timeout_seconds, 20.0),
        )
        response.raise_for_status()
        content = response.json()["choices"][0]["message"]["content"]
        import json

        data = json.loads(content)
    except Exception:
        return

    for key in ("title", "journal", "volume", "issue", "pages", "doi", "year"):
        if getattr(parsed, key) is None and isinstance(data.get(key), str) and data[key].strip():
            setattr(parsed, key, data[key].strip())
    if not parsed.authors and isinstance(data.get("authors"), list):
        parsed.authors = [str(a) for a in data["authors"] if str(a).strip()]
        parsed.first_author = first_author_surname(parsed.authors)


def _parse_gbt_style(
    working: str, doi: str | None, original: str, ref_number: str | None
) -> ParsedReference | None:
    """Parse GB/T 7714 style: Author. Title[J]. Journal, Year, Volume(Issue): Pages."""
    marker = TYPE_MARKER_RE.search(working)
    if not marker:
        return None

    head = re.sub(r"\s+", " ", working[: marker.start()].strip())
    tail = re.sub(r"^\.\s*", "", working[marker.end() :].strip())
    if doi:
        tail = re.sub(re.escape(doi), " ", tail, flags=re.IGNORECASE).strip()

    authors_text, title_text = head, ""
    if ". " in head:
        authors_text, title_text = head.rsplit(". ", 1)
        authors_text = authors_text.rstrip() + "."

    if ORG_AUTHOR_RE.search(authors_text):
        authors = [authors_text.strip(" .,;")]
    else:
        authors = parse_author_list(authors_text)

    year_match = BARE_YEAR_RE.search(tail)
    if year_match:
        year = f"{year_match.group(1)}{year_match.group(2)}"
        journal = _clean_title(tail[: year_match.start()])
        remainder = tail[year_match.end() :].strip(" ,")
    else:
        year = None
        journal = _clean_title(tail)
        remainder = ""

    volume = issue = pages = None
    vol_match = VOL_PAGES_RE.search(remainder)
    if vol_match:
        volume = vol_match.group("volume")
        issue = vol_match.group("issue")
        pages = vol_match.group("pages")
    else:
        page_match = PAGE_RANGE_RE.search(remainder) or ARTICLE_ID_RE.search(remainder)
        if page_match:
            pages = page_match.group(0) if page_match.lastindex is None else (
                f"{page_match.group(1)}-{page_match.group(2)}"
            )

    marker_code = marker.group(1).upper()
    return ParsedReference(
        reference_number=ref_number,
        original_citation=original,
        authors=authors,
        first_author=first_author_surname(authors),
        year=year,
        title=_clean_title(title_text) or None,
        journal=journal or None,
        volume=volume,
        issue=issue,
        pages=pages,
        doi=doi,
        publication_type=TYPE_MARKER_MAP.get(marker_code, "Article"),
    )


def _finalize(parsed: ParsedReference, original: str) -> ParsedReference:
    _llm_fill_missing(original, parsed)
    if not parsed.first_author and parsed.authors:
        parsed.first_author = first_author_surname(parsed.authors)

    notes: list[str] = []
    score = 0.0
    for key, weight in (
        ("title", 0.25),
        ("year", 0.20),
        ("authors", 0.20),
        ("journal", 0.15),
        ("doi", 0.10),
        ("volume", 0.10),
    ):
        if getattr(parsed, key):
            score += weight
        else:
            notes.append(f"Missing {key}")
    if not parsed.first_author:
        notes.append("Missing first author")
    parsed.parse_notes = notes
    parsed.parsing_confidence = round(min(score, 1.0), 2)
    parsed.needs_review = parsed.parsing_confidence < 0.7 or not parsed.title or not parsed.year
    return parsed


def parse_reference(block: str, position: int = 0) -> ParsedReference:
    original = block.strip()
    match = NUMBERED_RE.match(original)
    ref_number = None
    working = original
    if match:
        ref_number = next(g for g in match.groups() if g)
        working = original[match.end():].strip()

    doi_match = DOI_RE.search(working)
    doi = doi_match.group(0).rstrip(".,;") if doi_match else None

    gbt_parsed = _parse_gbt_style(working, doi, original, ref_number)
    if gbt_parsed:
        return _finalize(gbt_parsed, original)

    year_match = YEAR_RE.search(working)
    if year_match:
        year = f"{year_match.group(1)}{year_match.group(2)}"
        year_start, year_end = year_match.span()
    else:
        bare = BARE_YEAR_RE.search(working)
        year = f"{bare.group(1)}{bare.group(2)}" if bare else None
        year_start, year_end = bare.span() if bare else (0, 0)

    authors_text = working[:year_start] if year else working
    authors = parse_author_list(authors_text) if year else []
    first_author = first_author_surname(authors)

    remainder = working[year_end:].strip() if year else ""
    if doi:
        doi_pos = remainder.find(doi)
        if doi_pos >= 0:
            remainder = remainder[:doi_pos].strip()

    volume = issue = pages = None
    vol_match = VOL_PAGES_RE.search(remainder)
    journal = None
    if vol_match:
        volume = vol_match.group("volume")
        issue = vol_match.group("issue")
        pages = vol_match.group("pages")
        before_volume = remainder[: vol_match.start()].rstrip(" ,;:")
        journal_candidate = re.split(r"\.\s+", before_volume)[-1].strip()
        if 2 < len(journal_candidate) < 200:
            journal = journal_candidate
        title_source = remainder[: vol_match.start()]
        if "." in title_source:
            title_source = title_source.rsplit(".", 1)[0]
    else:
        page_match = PAGE_RANGE_RE.search(remainder)
        if page_match:
            pages = f"{page_match.group(1)}-{page_match.group(2)}"
            title_source = remainder[: page_match.start()]
        else:
            title_source = remainder

    title = _clean_title(title_source) if title_source.strip() else None
    parsed = ParsedReference(
        reference_number=ref_number,
        original_citation=original,
        authors=authors,
        first_author=first_author,
        year=year,
        title=title,
        journal=journal,
        volume=volume,
        issue=issue,
        pages=pages,
        doi=doi,
        publication_type=_infer_publication_type(original, journal),
    )
    return _finalize(parsed, original)


def parse_bibliography(text: str) -> list[ParsedReference]:
    return [parse_reference(block, i) for i, block in enumerate(split_references(text))]


def normalize_text(value: str | None) -> str:
    """Lowercase, strip accents/punctuation and collapse whitespace."""
    if not value:
        return ""
    decomposed = unicodedata.normalize("NFKD", value)
    ascii_text = "".join(ch for ch in decomposed if not unicodedata.combining(ch))
    ascii_text = ascii_text.replace("–", "-").replace("—", "-")
    ascii_text = re.sub(r"[^a-z0-9]+", " ", ascii_text.lower())
    return re.sub(r"\s+", " ", ascii_text).strip()


def normalize_doi(value: str | None) -> str:
    if not value:
        return ""
    cleaned = value.strip().lower()
    cleaned = re.sub(r"^https?://(?:dx\.)?doi\.org/", "", cleaned)
    return cleaned.rstrip(".,;")
