"""Style-agnostic reference parser with optional LLM-assisted extraction.

The parser never fabricates bibliographic fields. Missing fields stay None and
are reported in ``parse_notes`` so the record can be queued for manual review.

Supported inputs include BibTeX, RIS, GB/T 7714, APA, MLA, Chicago, Vancouver,
IEEE, arXiv-style preprints, DOI-first citations and plain unstructured text.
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
TYPE_MARKER_RE = re.compile(r"\[(J|M|D|C|R|S|P|Z|N|G|EB/OL|DB/OL|CP/OL)\]", re.IGNORECASE)
ORG_AUTHOR_RE = re.compile(
    r"\b(Co\.?|Ltd\.?|Inc\.?|Corp\.?|Company|University|Institute|Group|Biotech)\b",
    re.IGNORECASE,
)
VOLUME_MARKER_RE = re.compile(r"\b(?:vol\.?|volume|v\.)\s*(\d+[A-Za-z]?)", re.IGNORECASE)
ISSUE_MARKER_RE = re.compile(r"\b(?:no\.?|number|iss\.?|issue)\s*(\d+[A-Za-z]?)", re.IGNORECASE)
PAGES_MARKER_RE = re.compile(r"\b(?:pp\.?|pages?)\s*(\d+\s*[-–—]\s*\d+)", re.IGNORECASE)
VOL_ISSUE_PAGES_RE = re.compile(
    r"(?P<volume>\d{1,4}[A-Za-z]?)\s*(?:\((?P<issue>\d{1,4}[A-Za-z]?)\))?\s*,\s*"
    r"(?P<pages>\d+\s*[-–—]\s*\d+)",
    re.IGNORECASE,
)
BARE_VOLUME_ISSUE_RE = re.compile(
    r"\b(?P<volume>\d{1,4}[A-Za-z]?)\s*,\s*(?:no\.?|number|iss\.?|issue)\s*(?P<issue>\d{1,4}[A-Za-z]?)",
    re.IGNORECASE,
)
QUOTED_TITLE_RE = re.compile(r'["“]([^"”]{5,300})["”]')
ARXIV_RE = re.compile(r"\barXiv:([0-9]{4}\.[0-9]{4,5}|[a-z-]+/[0-9]{7})", re.IGNORECASE)
BIBTEX_ENTRY_RE = re.compile(r"@(\w+)\s*\{", re.IGNORECASE)
BIBTEX_FIELD_RE = re.compile(
    r"(\w+)\s*=\s*(?:\{((?:[^{}]|\{[^{}]*\})*)\}|\"([^\"]*)\"|([^,]+))",
    re.IGNORECASE | re.DOTALL,
)
RIS_LINE_RE = re.compile(r"^([A-Z0-9]{2})\s*-\s*(.*)$")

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
BIBTEX_TYPE_MAP = {
    "article": "Article",
    "book": "Book",
    "inbook": "Book chapter",
    "incollection": "Book chapter",
    "conference": "Conference paper",
    "inproceedings": "Conference paper",
    "mastersthesis": "Thesis",
    "phdthesis": "Thesis",
    "techreport": "Report",
    "misc": "Web resource",
}
RIS_TYPE_MAP = {
    "JOUR": "Article",
    "BOOK": "Book",
    "CHAP": "Book chapter",
    "CONF": "Conference paper",
    "THES": "Thesis",
    "RPRT": "Report",
    "STAND": "Standard",
    "ELEC": "Web resource",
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


def _extract_year(text: str) -> tuple[str, int, int] | None:
    match = YEAR_RE.search(text)
    if match:
        return f"{match.group(1)}{match.group(2)}", match.start(), match.end()
    match = BARE_YEAR_RE.search(text)
    if match:
        return f"{match.group(1)}{match.group(2)}", match.start(), match.end()
    return None


def _looks_like_authors(text: str) -> bool:
    if not text or len(text) > 220:
        return False
    if ORG_AUTHOR_RE.search(text):
        return True
    if re.search(r"\b(?:and|&)\b", text):
        return True
    if text.count(",") >= 1:
        return True
    tokens = text.split()
    if 1 <= len(tokens) <= 4 and all(re.fullmatch(r"[A-ZÀ-ÖØ-Þ][a-zà-öø-þ'-]+", token) for token in tokens):
        return True
    initials = sum(1 for token in tokens if re.fullmatch(r"[A-ZÀ-ÖØ-Þ]\.?", token))
    return initials >= 1 and len(tokens) <= 12


def _sentence_parts(text: str) -> list[str]:
    # Do not split on initials such as "A. F."; only split before a real word.
    pattern = r"(?<=[.!?])\s+(?=[A-ZÀ-ÖØ-Þ][a-zà-öø-þ]{2,}|[A-ZÀ-ÖØ-Þ]\s+[A-ZÀ-ÖØ-Þ]?[a-zà-öø-þ]{2,}|[\"“(])"
    return [part.strip() for part in re.split(pattern, text.strip()) if part.strip()]


def _infer_publication_type(text: str, journal: str | None, style: str = "Generic") -> str:
    lowered = text.lower()
    if "phd thesis" in lowered or "ph.d. thesis" in lowered or "dissertation" in lowered:
        return "Thesis"
    if re.search(r"\b(university|press|publisher)\b.*\b(\d+\s*pp\.?|pages)\b", lowered):
        return "Book"
    if " in:" in lowered or "chapter" in lowered:
        return "Book chapter"
    if "preprint" in lowered or "arxiv" in lowered:
        return "Preprint"
    if "protocol" in lowered:
        return "Protocol"
    if style == "GB/T 7714" and journal:
        return "Article"
    return "Article" if journal else "Unknown"


def _detect_style(text: str) -> str:
    if TYPE_MARKER_RE.search(text):
        return "GB/T 7714"
    if ARXIV_RE.search(text):
        return "arXiv"
    if QUOTED_TITLE_RE.search(text) and VOLUME_MARKER_RE.search(text):
        return "IEEE/MLA"
    if ";" in text and VOL_PAGES_RE.search(text):
        return "Vancouver"
    if "(" in text and ")." in text:
        return "APA/Chicago"
    return "Generic"


def _split_bibtex_entries(text: str) -> list[str]:
    entries: list[str] = []
    start: int | None = None
    depth = 0
    for index, char in enumerate(text):
        if char == "@" and start is None:
            start = index
        if start is None:
            continue
        if char == "{":
            depth += 1
        elif char == "}":
            depth -= 1
            if depth == 0:
                entries.append(text[start:index + 1].strip())
                start = None
                depth = 0
    return entries


def _looks_like_ris(text: str) -> bool:
    lines = text.splitlines()
    tags = [line for line in lines if RIS_LINE_RE.match(line)]
    return len(tags) >= 3 and any(re.match(r"TY\s*-", line) for line in lines)


def _parse_bibtex(
    text: str, original: str, ref_number: str | None
) -> ParsedReference | None:
    entry = BIBTEX_ENTRY_RE.search(text)
    if not entry:
        return None
    entry_type = entry.group(1).lower()
    fields: dict[str, str] = {}
    for match in BIBTEX_FIELD_RE.finditer(text[entry.end():]):
        value = match.group(2) or match.group(3) or match.group(4) or ""
        fields[match.group(1).lower()] = value.strip()

    authors = [item.strip() for item in fields.get("author", "").split(" and ") if item.strip()]
    doi_match = DOI_RE.search(fields.get("doi", ""))
    year = _extract_year(fields.get("year", ""))
    pages = fields.get("pages")
    parsed = ParsedReference(
        reference_number=ref_number,
        original_citation=original,
        authors=authors,
        first_author=first_author_surname(authors),
        year=year[0] if year else None,
        title=_clean_title(fields.get("title", "")) or None,
        journal=_clean_title(fields.get("journal") or fields.get("booktitle") or "") or None,
        volume=fields.get("volume") or None,
        issue=fields.get("number") or fields.get("issue") or None,
        pages=re.sub(r"-{2,}", "-", pages) if pages else None,
        doi=doi_match.group(0) if doi_match else None,
        publication_type=BIBTEX_TYPE_MAP.get(entry_type, "Article"),
    )
    parsed.parse_notes.append(f"Detected style: BibTeX ({entry_type})")
    return parsed


def _parse_ris(text: str, original: str, ref_number: str | None) -> ParsedReference | None:
    if not _looks_like_ris(text):
        return None
    tags: dict[str, list[str]] = {}
    for line in text.splitlines():
        match = RIS_LINE_RE.match(line)
        if match:
            tags.setdefault(match.group(1), []).append(match.group(2).strip())

    authors: list[str] = []
    for value in tags.get("AU", []) + tags.get("A1", []):
        authors.extend(parse_author_list(value))
    year = _extract_year(" ".join(tags.get("PY", []) + tags.get("Y1", [])))
    start_pages = tags.get("SP", [""])[0]
    end_pages = tags.get("EP", [""])[0]
    pages = None
    if start_pages and end_pages:
        pages = f"{start_pages}-{end_pages}"
    elif start_pages:
        pages = start_pages
    doi_match = DOI_RE.search(" ".join(tags.get("DO", [])))

    parsed = ParsedReference(
        reference_number=ref_number,
        original_citation=original,
        authors=authors,
        first_author=first_author_surname(authors),
        year=year[0] if year else None,
        title=_clean_title(" ".join(tags.get("TI", []) + tags.get("T1", []))) or None,
        journal=_clean_title(" ".join(tags.get("JO", []) + tags.get("JF", []) + tags.get("JA", []) + tags.get("T2", []))) or None,
        volume=tags.get("VL", [None])[0],
        issue=tags.get("IS", [None])[0],
        pages=pages,
        doi=doi_match.group(0) if doi_match else None,
        publication_type=RIS_TYPE_MAP.get(tags.get("TY", [""])[0], "Unknown"),
    )
    parsed.parse_notes.append("Detected style: RIS")
    return parsed


def _parse_gbt_style(
    working: str, doi: str | None, original: str, ref_number: str | None
) -> ParsedReference | None:
    """Parse GB/T 7714 style: Author. Title[J]. Journal, Year, Volume(Issue): Pages."""
    marker = TYPE_MARKER_RE.search(working)
    if not marker:
        return None

    head = re.sub(r"\s+", " ", working[: marker.start()].strip())
    tail = re.sub(r"^\.\s*", "", working[marker.end():].strip())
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
        remainder = tail[year_match.end():].strip(" ,")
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
    parsed = ParsedReference(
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
    parsed.parse_notes.append("Detected style: GB/T 7714")
    return parsed


def _parse_generic_style(
    working: str, doi: str | None, original: str, ref_number: str | None
) -> ParsedReference:
    style = _detect_style(working)
    arxiv = ARXIV_RE.search(working)
    year_info = _extract_year(working)
    if arxiv and year_info and arxiv.start() <= year_info[1] <= arxiv.end():
        later = _extract_year(working[arxiv.end():])
        year_info = (later[0], later[1] + arxiv.end(), later[2] + arxiv.end()) if later else None
    year = year_info[0] if year_info else None

    title: str | None = None
    authors: list[str] = []
    journal_hint = ""
    locator_text = ""

    quoted = QUOTED_TITLE_RE.search(working)
    if quoted:
        title = _clean_title(quoted.group(1)) or None
        prefix = working[:quoted.start()].strip(" ,.;")
        suffix = working[quoted.end():].strip(" ,.;")
        authors = parse_author_list(prefix) if _looks_like_authors(prefix) else []
        locator_text = suffix
    elif year_info:
        before = working[:year_info[1]].strip(" ,.;")
        after = working[year_info[2]:].strip(" ,.;")
        pieces = _sentence_parts(before)
        if len(pieces) >= 2 and _looks_like_authors(pieces[0]):
            authors = parse_author_list(pieces[0])
            title = _clean_title(pieces[1]) or None
            journal_hint = ". ".join(pieces[2:])
        elif _looks_like_authors(before):
            authors = parse_author_list(before)
        locator_text = " ".join(part for part in (journal_hint, after) if part).strip()
    else:
        pieces = _sentence_parts(working)
        if pieces and _looks_like_authors(pieces[0]):
            authors = parse_author_list(pieces[0])
        if len(pieces) > 1:
            title = _clean_title(pieces[1]) or None
        locator_text = ". ".join(pieces[2:])

    if year and locator_text:
        locator_text = re.sub(re.escape(year), " ", locator_text)

    title_from_locator = False
    if not title and locator_text:
        parts = _sentence_parts(locator_text.lstrip(". "))
        if parts:
            title = _clean_title(parts[0]) or None
            title_from_locator = True
            locator_for_journal = ". ".join(parts[1:])
        else:
            locator_for_journal = locator_text
    else:
        locator_for_journal = locator_text

    if title and arxiv:
        title = _clean_title(title.replace(arxiv.group(0), " ").replace(year or "", " ")) or None

    volume = issue = pages = None
    vol_match = VOL_PAGES_RE.search(locator_text) or VOL_ISSUE_PAGES_RE.search(locator_text)
    if vol_match:
        volume = vol_match.group("volume")
        issue = vol_match.group("issue")
        pages = vol_match.group("pages")
    else:
        volume_match = VOLUME_MARKER_RE.search(locator_text)
        issue_match = ISSUE_MARKER_RE.search(locator_text)
        bare_volume_match = BARE_VOLUME_ISSUE_RE.search(locator_text)
        if bare_volume_match:
            volume = bare_volume_match.group("volume")
            issue = issue_match.group(1) if issue_match else bare_volume_match.group("issue")
        else:
            volume = volume_match.group(1) if volume_match else None
            issue = issue_match.group(1) if issue_match else None
        pages_match = PAGES_MARKER_RE.search(locator_text)
        if pages_match:
            pages = pages_match.group(1)
        else:
            range_match = PAGE_RANGE_RE.search(locator_text)
            if range_match:
                pages = f"{range_match.group(1)}-{range_match.group(2)}"

    journal_source = locator_for_journal
    cut_positions = [
        match.start()
        for pattern in (
            VOL_PAGES_RE,
            VOL_ISSUE_PAGES_RE,
            BARE_VOLUME_ISSUE_RE,
            VOLUME_MARKER_RE,
            ISSUE_MARKER_RE,
            PAGES_MARKER_RE,
        )
        if (match := pattern.search(journal_source))
    ]
    if cut_positions:
        journal_source = journal_source[:min(cut_positions)]
    journal_source = re.sub(r"\b(?:1[5-9]\d{2}|20\d{2}|21\d{2})[a-z]?\b", " ", journal_source)
    journal_source = journal_source.strip(" ,.;:")
    journal_source = re.sub(r"\s+\d{1,4}[A-Za-z]?\s*$", "", journal_source).strip(" ,.;:")
    journal = _clean_title(journal_source) if 2 < len(journal_source) < 200 else None
    if journal and journal.lower().startswith("in "):
        journal = journal[3:].strip()
    if journal and journal == title:
        journal = None

    parsed = ParsedReference(
        reference_number=ref_number,
        original_citation=original,
        authors=authors,
        first_author=first_author_surname(authors),
        year=year,
        title=title,
        journal=journal,
        volume=volume,
        issue=issue,
        pages=pages,
        doi=doi,
        publication_type=_infer_publication_type(original, journal, style),
    )
    parsed.parse_notes.append(f"Detected style: {style}")
    if arxiv:
        parsed.parse_notes.append("arXiv identifier present; not stored as DOI")
    if title_from_locator and not journal:
        parsed.parse_notes.append("Journal could not be separated from title")
    return parsed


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
        parsed.authors = [str(item) for item in data["authors"] if str(item).strip()]
        parsed.first_author = first_author_surname(parsed.authors)


def _finalize(parsed: ParsedReference, original: str) -> ParsedReference:
    _llm_fill_missing(original, parsed)
    if not parsed.first_author and parsed.authors:
        parsed.first_author = first_author_surname(parsed.authors)

    notes = [note for note in parsed.parse_notes if note]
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
        ref_number = next(group for group in match.groups() if group)
        working = original[match.end():].strip()

    bibtex = _parse_bibtex(working, original, ref_number)
    if bibtex:
        return _finalize(bibtex, original)

    ris = _parse_ris(working, original, ref_number)
    if ris:
        return _finalize(ris, original)

    doi_match = DOI_RE.search(working)
    doi = doi_match.group(0).rstrip(".,;") if doi_match else None

    gbt_parsed = _parse_gbt_style(working, doi, original, ref_number)
    if gbt_parsed:
        return _finalize(gbt_parsed, original)

    return _finalize(_parse_generic_style(working, doi, original, ref_number), original)


def parse_bibliography(text: str) -> list[ParsedReference]:
    if _looks_like_ris(text):
        return [parse_reference(text)]
    if BIBTEX_ENTRY_RE.search(text):
        return [parse_reference(entry) for entry in _split_bibtex_entries(text)]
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
