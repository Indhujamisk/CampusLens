import re
from dataclasses import dataclass, field
from pathlib import Path
from typing import Optional

import fitz  # PyMuPDF


@dataclass
class PageData:
    page_number: int  # 1-indexed original PDF page number
    text: str
    headings: list[str] = field(default_factory=list)
    blocks: list[dict] = field(default_factory=list)


_HEADING_PATTERNS = re.compile(
    r"^(UNIT\s+[IVX\d]+|MODULE\s+[IVX\d]+|SEMESTER\s+[IVX\d]+|CHAPTER\s+\d+|"
    r"COURSE\s+OBJECTIVES|COURSE\s+OUTCOMES|TEXT\s*BOOKS|REFERENCES|"
    r"PREREQUISITES|SYLLABUS|CURRICULUM|LIST\s+OF\s+COURSES|[A-Z]{2,4}\d{3,4}\s+[A-Z])",
    re.IGNORECASE,
)


def _clean_text(text: str) -> str:
    # Normalize unicode spaces and soft hyphens without destroying paragraph structure
    text = text.replace("\xa0", " ").replace("\u00ad", "")
    text = re.sub(r"[ \t]+", " ", text)
    text = re.sub(r"\n{3,}", "\n\n", text)
    return text.strip()


def extract_pdf_pages(pdf_path: Path) -> list[PageData]:
    """Extract text, headings, and block metadata per page using PyMuPDF."""
    doc = fitz.open(str(pdf_path))
    pages: list[PageData] = []
    try:
        for idx in range(len(doc)):
            page = doc[idx]
            page_num = idx + 1
            raw_dict = page.get_text("dict", sort=True)
            lines_out: list[str] = []
            headings: list[str] = []
            blocks_out: list[dict] = []

            # Compute median font size for heading heuristic
            font_sizes: list[float] = []
            for block in raw_dict.get("blocks", []):
                if block.get("type") != 0:
                    continue
                for line in block.get("lines", []):
                    for span in line.get("spans", []):
                        txt = span.get("text", "").strip()
                        if txt:
                            font_sizes.append(float(span.get("size", 10.0)))
            font_sizes.sort()
            median_size = font_sizes[len(font_sizes) // 2] if font_sizes else 10.0

            cursor = 0
            for block in raw_dict.get("blocks", []):
                if block.get("type") != 0:
                    continue
                block_lines: list[str] = []
                max_size = 0.0
                is_bold = False
                for line in block.get("lines", []):
                    parts = []
                    for span in line.get("spans", []):
                        t = span.get("text", "")
                        if t:
                            parts.append(t)
                            if t.strip():
                                sz = float(span.get("size", 10.0))
                                if sz > max_size:
                                    max_size = sz
                                flags = int(span.get("flags", 0))
                                if flags & 16:  # bold flag
                                    is_bold = True
                    line_txt = "".join(parts).strip()
                    if line_txt:
                        block_lines.append(line_txt)
                if not block_lines:
                    continue
                block_text = _clean_text("\n".join(block_lines))
                if not block_text:
                    continue

                first_line = block_lines[0].strip()
                looks_heading = (
                    (len(first_line) <= 120)
                    and (
                        bool(_HEADING_PATTERNS.match(first_line))
                        or (max_size >= median_size + 1.5 and is_bold)
                        or (
                            is_bold
                            and first_line.isupper()
                            and len(first_line.split()) <= 12
                            and any(ch.isalpha() for ch in first_line)
                        )
                    )
                )
                if looks_heading:
                    headings.append(re.sub(r"\s+", " ", first_line)[:120])

                blocks_out.append(
                    {
                        "text": block_text,
                        "bbox": [round(float(x), 1) for x in block.get("bbox", [0, 0, 0, 0])],
                        "is_heading": looks_heading,
                        "char_start": cursor,
                    }
                )
                lines_out.append(block_text)
                cursor += len(block_text) + 2

            full_text = _clean_text("\n\n".join(lines_out))
            # Fallback if dict extraction missed text (rare PDF encodings)
            if len(full_text) < 20:
                fallback = _clean_text(page.get_text("text"))
                if len(fallback) > len(full_text):
                    full_text = fallback

            pages.append(
                PageData(
                    page_number=page_num,
                    text=full_text,
                    headings=headings,
                    blocks=blocks_out,
                )
            )
    finally:
        doc.close()
    return pages


def find_exact_term_pages(pdf_path: Path, phrase: str, max_hits: int = 12) -> list[dict]:
    """Search PDF directly for exact phrase occurrences and return page numbers + snippets."""
    doc = fitz.open(str(pdf_path))
    hits: list[dict] = []
    phrase_clean = phrase.strip()
    if not phrase_clean:
        doc.close()
        return hits
    try:
        pattern = re.compile(re.escape(phrase_clean), re.IGNORECASE)
        for idx in range(len(doc)):
            page_text = doc[idx].get_text("text")
            matches = list(pattern.finditer(page_text))
            if matches:
                m = matches[0]
                start = max(0, m.start() - 110)
                end = min(len(page_text), m.end() + 140)
                snippet = re.sub(r"\s+", " ", page_text[start:end]).strip()
                hits.append(
                    {
                        "page_number": idx + 1,
                        "count": len(matches),
                        "snippet": snippet,
                        "match_text": m.group(0),
                    }
                )
                if len(hits) >= max_hits:
                    break
    finally:
        doc.close()
    return hits


def get_pdf_page_count(pdf_path: Path) -> int:
    doc = fitz.open(str(pdf_path))
    try:
        return len(doc)
    finally:
        doc.close()
