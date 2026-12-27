"""One-time script to extract, clean, chunk, embed, and store all FinBase PDFs in ChromaDB.

Usage:
    cd backend
    python ingest.py           # skips PDFs that haven't changed
    python ingest.py --force   # re-indexes every PDF from scratch
"""

import argparse
import sys
from pathlib import Path

# Make sure `app` imports work when running `python ingest.py` from backend/
BACKEND_DIR = Path(__file__).resolve().parent
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from app.config import DATA_DIR, CHUNK_SIZE, CHUNK_OVERLAP, EMBEDDING_MODEL
from app.services.document_loader import compute_file_hash, load_pdf
from app.services.preprocessing import preprocess_pages
from app.services.chunking import chunk_pages
from app.services.embeddings import embed_texts
from app.services.vector_store import VectorStore


def main():
    parser = argparse.ArgumentParser(description="Index FinBase policy PDFs into ChromaDB.")
    parser.add_argument(
        "--force",
        action="store_true",
        help="Re-index all PDFs even if their file hash has not changed.",
    )
    args = parser.parse_args()

    pdf_files = sorted(DATA_DIR.glob("*.pdf"))
    if not pdf_files:
        print(f"No PDF files found in: {DATA_DIR}")
        print("Place sample_1.pdf through sample_6.pdf inside backend/data/ and run again.")
        sys.exit(1)

    print(f"Found {len(pdf_files)} PDF file(s) in {DATA_DIR}")
    print(f"Embedding model: {EMBEDDING_MODEL} | Chunk size: {CHUNK_SIZE} | Overlap: {CHUNK_OVERLAP}")

    store = VectorStore()
    total_added = 0

    for pdf_path in pdf_files:
        file_hash = compute_file_hash(pdf_path)
        existing_hash = store.get_indexed_hash(pdf_path.name)

        if not args.force and existing_hash == file_hash:
            print(f"[SKIP] {pdf_path.name} (already indexed, unchanged)")
            continue

        print(f"[LOAD] {pdf_path.name}...")
        if existing_hash is not None or args.force:
            store.delete_document(pdf_path.name)

        pages = load_pdf(pdf_path)
        cleaned_pages = preprocess_pages(pages)
        chunks = chunk_pages(cleaned_pages)

        if not chunks:
            print(f"  -> No text extracted from {pdf_path.name}")
            continue

        print(f"  -> {len(pages)} pages -> {len(chunks)} chunks. Generating embeddings...")
        embeddings = embed_texts([c["text"] for c in chunks])
        store.add_chunks(chunks, embeddings)

        total_added += len(chunks)
        print(f"  -> Indexed {len(chunks)} chunks from {pdf_path.name}")

    print("-" * 50)
    print(f"Done! New chunks added: {total_added} | Total chunks in vector store: {store.count()}")


if __name__ == "__main__":
    main()
