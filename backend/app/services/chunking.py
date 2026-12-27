"""Split cleaned PDF pages into section-aware chunks with traceable metadata."""

import re
from typing import List, Dict, Any

from langchain_text_splitters import RecursiveCharacterTextSplitter

from app.config import CHUNK_SIZE, CHUNK_OVERLAP

SECTION_PATTERN = re.compile(
    r"^(section\s+\d+(?:\.\d+)?[:\-]\s+[^\n]*|section\s+[A-Z]+-\d+[:\-]?\s+[^\n]*|(\d+\.)+\d*\s+[A-Z][^\n]*|appendix[^\n]*)",
    re.IGNORECASE,
)

POLICY_CODE_PATTERN = re.compile(
    r"\b([A-Z]{2,5}[-_](?:POL|SOP|RULE|REG|STD|OPS|CCO|WLTH|PAY|SAV|SEC|EXT)[-_]?\d{1,4}|Q\d{3})\b"
)


def _split_into_sections(text: str, default_section: str) -> List[Dict[str, str]]:
    """Group paragraphs under their nearest section heading."""
    sections: List[Dict[str, str]] = []
    current_section = default_section
    current_parts: List[str] = []

    for paragraph in text.split("\n\n"):
        para = paragraph.strip()
        if not para:
            continue

        heading_match = SECTION_PATTERN.match(para)
        if heading_match and len(para) <= 120 and "[Reference" not in para and not para.endswith("."):
            if current_parts:
                sections.append(
                    {
                        "section": current_section,
                        "content": "\n\n".join(current_parts),
                    }
                )
                current_parts = []
            current_section = para
            continue

        current_parts.append(para)

    if current_parts:
        sections.append(
            {
                "section": current_section,
                "content": "\n\n".join(current_parts),
            }
        )

    return sections


def _extract_policy_ref(text: str) -> str:
    """Grab the first policy clause or FAQ identifier inside a chunk, if present."""
    match = POLICY_CODE_PATTERN.search(text)
    return match.group(1) if match else ""


def _make_dedup_fingerprint(text: str, collapse_templates: bool = True) -> str:
    """Build a fingerprint to skip exact duplicates and near-identical boilerplate templates."""
    fp = text.lower()
    if collapse_templates:
        # Remove variable IDs/counters from repeated FAQ items and template sections
        # so Top-K retrieval returns diverse policy rules instead of 4 copies of one FAQ.
        fp = re.sub(r"\bq\d{3}:\s*", "", fp)
        fp = re.sub(r"\([^)]*\b(query|case|inquiry)\s+\d+\)", "", fp)
        fp = re.sub(r"\[reference[^\]]*\]", "", fp)
        fp = re.sub(r"\b(?:guideline|protocol|rule|clause|standard)\s+\d+\.\d+\b", "item", fp)
        fp = re.sub(r"\b[a-z]{2,5}(?:-[a-z]{2,6}){1,2}-\d{1,4}\b", "code", fp)
        fp = re.sub(r"\b(node|tier|code|manager|level)\s+\d+\b", r"\1", fp)
        fp = re.sub(r"section\s+\d+:\s*", "", fp)
        fp = re.sub(r"\bstandards?\s+\d+\b", "standard", fp)
        fp = re.sub(r"\d{4}", "num", fp)
    return re.sub(r"\s+", " ", fp).strip()


def chunk_pages(
    pages: List[Dict[str, Any]],
    chunk_size: int = CHUNK_SIZE,
    chunk_overlap: int = CHUNK_OVERLAP,
    collapse_templates: bool = True,
) -> List[Dict[str, Any]]:
    """Convert cleaned pages into overlapping chunks with rich source metadata."""
    splitter = RecursiveCharacterTextSplitter(
        chunk_size=chunk_size,
        chunk_overlap=chunk_overlap,
        separators=["\n\n", "\n", ". ", " ", ""],
    )

    chunks: List[Dict[str, Any]] = []
    seen_texts_by_doc: Dict[str, set[str]] = {}
    last_section_by_doc: Dict[str, str] = {}

    for page in pages:
        meta = page["metadata"]
        source = meta["source"]
        default_section = last_section_by_doc.get(source, "General Policy")

        sections = _split_into_sections(page["text"], default_section=default_section)
        if sections:
            last_section_by_doc[source] = sections[-1]["section"]

        doc_seen = seen_texts_by_doc.setdefault(source, set())

        for sec in sections:
            section_title = sec["section"]
            raw_chunks = splitter.split_text(sec["content"])

            for piece in raw_chunks:
                piece = piece.strip()
                if not piece:
                    continue

                # Skip exact duplicate or repeated boilerplate template chunks inside the same PDF
                # while keeping the first occurrence (with its original policy code).
                fingerprint = _make_dedup_fingerprint(piece, collapse_templates=collapse_templates)
                if len(fingerprint) > 40 and fingerprint in doc_seen:
                    continue
                doc_seen.add(fingerprint)

                if section_title != "General Policy" and not piece.startswith(section_title):
                    chunk_text = f"{section_title}\n{piece}"
                else:
                    chunk_text = piece

                policy_ref = _extract_policy_ref(piece)
                chunk_id = f"{source}_p{meta['page']}_c{len(chunks) + 1}"

                chunk_meta = {
                    "source": source,
                    "category": meta["category"],
                    "category_label": meta.get("category_label", meta["category"]),
                    "page": meta["page"],
                    "section": section_title,
                    "policy_ref": policy_ref,
                    "effective_date": meta.get("effective_date", ""),
                    "file_hash": meta.get("file_hash", ""),
                }

                chunks.append(
                    {
                        "id": chunk_id,
                        "text": chunk_text,
                        "metadata": chunk_meta,
                    }
                )

    return chunks
