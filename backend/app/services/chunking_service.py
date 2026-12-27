import re
from dataclasses import dataclass, field
from typing import Optional

from app.services.pdf_service import PageData


@dataclass
class Chunk:
    doc_id: str
    chunk_id: str
    page_number: int  # primary (starting) 1-indexed page number
    page_numbers: list[int] = field(default_factory=list)
    section_heading: Optional[str] = None
    text: str = ""
    char_start: int = 0
    char_end: int = 0
    word_count: int = 0

    def to_dict(self) -> dict:
        return {
            "doc_id": self.doc_id,
            "chunk_id": self.chunk_id,
            "page_number": self.page_number,
            "page_numbers": self.page_numbers or [self.page_number],
            "section_heading": self.section_heading,
            "text": self.text,
            "char_start": self.char_start,
            "char_end": self.char_end,
            "word_count": self.word_count,
        }


_SENTENCE_SPLIT = re.compile(r"(?<=[.!?])\s+(?=[A-Z0-9(\[])")


def _split_into_segments(text: str, max_words: int) -> list[str]:
    """Split text into paragraph-aware, sentence-aware segments."""
    paragraphs = [p.strip() for p in re.split(r"\n{2,}", text) if p.strip()]
    segments: list[str] = []
    for para in paragraphs:
        words = para.split()
        if len(words) <= max_words:
            segments.append(para)
            continue
        # Paragraph exceeds max_words: split on sentences first
        sentences = [s.strip() for s in _SENTENCE_SPLIT.split(para) if s.strip()]
        if len(sentences) <= 1:
            # Also try single newlines (common in syllabus tables/topics)
            lines = [ln.strip() for ln in para.splitlines() if ln.strip()]
            sentences = lines if len(lines) > 1 else [para]
        buf: list[str] = []
        buf_words = 0
        for sent in sentences:
            sw = len(sent.split())
            if sw > max_words:
                if buf:
                    segments.append(" ".join(buf))
                    buf = []
                    buf_words = 0
                raw_words = sent.split()
                for i in range(0, len(raw_words), max_words):
                    segments.append(" ".join(raw_words[i : i + max_words]))
            elif buf_words + sw > max_words and buf:
                segments.append(" ".join(buf))
                buf = [sent]
                buf_words = sw
            else:
                buf.append(sent)
                buf_words += sw
        if buf:
            segments.append(" ".join(buf))
    return segments


def _tail_overlap_words(text: str, overlap_words: int) -> str:
    if overlap_words <= 0:
        return ""
    words = text.split()
    if len(words) <= overlap_words:
        return text
    return " ".join(words[-overlap_words:])


def chunk_pages(
    doc_id: str,
    pages: list[PageData],
    chunk_size_words: int = 250,
    chunk_overlap_words: int = 40,
) -> list[Chunk]:
    """
    Paragraph- and sentence-aware page-preserving chunker.
    Each chunk preserves exact doc_id, page_number, page_numbers, section_heading,
    chunk_id, and character offsets within its primary page.
    """
    chunks: list[Chunk] = []
    chunk_idx = 0
    active_heading: Optional[str] = None

    # Build a flat list of (page_number, segment_text, heading_at_segment, char_offset)
    # Keep page boundaries strictly tracked so every word's page number is preserved.
    for page in pages:
        if not page.text or len(page.text.strip()) < 15:
            continue

        page_heading = page.headings[0] if page.headings else active_heading
        if page.headings:
            active_heading = page.headings[-1]

        segments = _split_into_segments(page.text, max_words=chunk_size_words)
        if not segments:
            continue

        current_parts: list[str] = []
        current_words = 0
        current_heading = page_heading
        search_pos = 0
        chunk_char_start = 0

        def _flush(parts: list[str], heading: Optional[str], c_start: int) -> str:
            nonlocal chunk_idx
            text = "\n\n".join(parts).strip()
            if not text:
                return ""
            wcount = len(text.split())
            if wcount < 8 and chunks:
                # Ignore tiny trailing fragment (e.g., lone page number)
                return ""
            # Compute accurate char offset on the page when possible
            probe = text[: min(60, len(text))]
            found_at = page.text.find(probe, max(0, c_start - 100))
            actual_start = found_at if found_at >= 0 else c_start
            actual_end = actual_start + len(text)
            cid = f"{doc_id}_p{page.page_number}_c{chunk_idx:04d}"
            chunk_idx += 1
            chunks.append(
                Chunk(
                    doc_id=doc_id,
                    chunk_id=cid,
                    page_number=page.page_number,
                    page_numbers=[page.page_number],
                    section_heading=heading,
                    text=text,
                    char_start=actual_start,
                    char_end=actual_end,
                    word_count=wcount,
                )
            )
            return text

        for seg in segments:
            seg_words = len(seg.split())
            # Update heading if segment starts with one of this page's headings
            for h in page.headings:
                if seg.strip().startswith(h[:30]):
                    current_heading = h
                    active_heading = h
                    break

            if not current_parts:
                found = page.text.find(seg[: min(40, len(seg))], search_pos)
                chunk_char_start = found if found >= 0 else search_pos

            if current_words + seg_words > chunk_size_words and current_parts:
                flushed = _flush(current_parts, current_heading, chunk_char_start)
                overlap = _tail_overlap_words(flushed, chunk_overlap_words)
                if overlap:
                    current_parts = [overlap, seg]
                    current_words = len(overlap.split()) + seg_words
                else:
                    current_parts = [seg]
                    current_words = seg_words
                found = page.text.find(seg[: min(40, len(seg))], search_pos)
                if found >= 0:
                    search_pos = found
                    chunk_char_start = found
            else:
                current_parts.append(seg)
                current_words += seg_words
                found = page.text.find(seg[: min(40, len(seg))], search_pos)
                if found >= 0:
                    search_pos = found

        if current_parts:
            _flush(current_parts, current_heading, chunk_char_start)

    return chunks
