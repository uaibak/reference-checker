"""Text extraction for supported bibliography upload formats."""

from __future__ import annotations

import io
from pathlib import Path

SUPPORTED_EXTENSIONS = {".txt", ".csv", ".xlsx", ".docx", ".pdf"}
CITATION_HEADERS = ("reference", "citation", "bibliography", "bib", "original", "full_text")


class UnsupportedFileError(ValueError):
    pass


def extract_text(filename: str, content: bytes) -> str:
    extension = Path(filename).suffix.lower()
    if extension not in SUPPORTED_EXTENSIONS:
        raise UnsupportedFileError(f"Unsupported file type: {extension or '(none)'}")

    if extension == ".txt":
        for encoding in ("utf-8-sig", "utf-8", "latin-1"):
            try:
                return content.decode(encoding)
            except UnicodeDecodeError:
                continue
        return content.decode("utf-8", errors="replace")

    if extension == ".docx":
        from docx import Document

        document = Document(io.BytesIO(content))
        paragraphs = [p.text.strip() for p in document.paragraphs if p.text.strip()]
        for table in document.tables:
            for row in table.rows:
                for cell in row.cells:
                    if cell.text.strip():
                        paragraphs.append(cell.text.strip())
        return "\n".join(paragraphs)

    if extension == ".pdf":
        from pypdf import PdfReader

        reader = PdfReader(io.BytesIO(content))
        return "\n\n".join(page.extract_text() or "" for page in reader.pages)

    import pandas as pd

    buffer = io.BytesIO(content)
    frame = pd.read_excel(buffer) if extension == ".xlsx" else pd.read_csv(buffer)
    frame = frame.dropna(how="all")
    if frame.empty:
        return ""

    chosen = None
    for column in frame.columns:
        name = str(column).lower()
        if any(header in name for header in CITATION_HEADERS):
            chosen = column
            break
    if chosen is None:
        scored = []
        for column in frame.columns:
            values = frame[column].dropna().astype(str)
            if values.empty:
                continue
            score = values.str.len().median()
            scored.append((score, column))
        if not scored:
            return ""
        chosen = max(scored, key=lambda item: item[0])[1]

    return "\n\n".join(
        str(value).strip() for value in frame[chosen].dropna().astype(str) if value.strip()
    )
