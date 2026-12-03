"""
Re-index every file in data/raw into the configured vector collection.

Needed after changing chunking or the vector collection/space, because
existing chunks were embedded under the old settings.
"""
import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[1]
sys.path.append(str(PROJECT_ROOT))

from app.core.config import settings
from app.core.pdf_parser import parse_pdf
from app.core.markdown_parser import parse_markdown
from app.core.latex_parser import parse_latex
from app.core.chunking import chunk_pages
from app.core.vector_store import (
    add_chunks_to_vector_store,
    delete_document_from_vector_store,
)
from app.core.bm25_store import invalidate_bm25_cache
from app.core.acronym_extractor import (
    extract_acronyms_from_pages,
    save_document_acronyms,
)


def parse(path: Path):
    name = path.name.lower()
    if name.endswith(".pdf"):
        return parse_pdf(str(path))
    if name.endswith((".md", ".markdown")):
        return parse_markdown(str(path))
    if name.endswith(".tex"):
        return parse_latex(str(path))
    return None


def main():
    raw_dir = PROJECT_ROOT / settings.raw_data_dir
    print(
        f"Collection: {settings.vector_collection} "
        f"({settings.vector_space}) | chunk_size={settings.chunk_size} "
        f"overlap={settings.chunk_overlap}"
    )

    for path in sorted(raw_dir.iterdir()):
        units = parse(path)
        if units is None:
            print(f"Skipped: {path.name}")
            continue

        save_document_acronyms(path.name, extract_acronyms_from_pages(units))
        chunks = chunk_pages(units)
        if not chunks:
            print(f"No text: {path.name}")
            continue

        delete_document_from_vector_store(path.name)
        added = add_chunks_to_vector_store(chunks)
        print(f"Indexed {path.name}: {added} chunks")

    invalidate_bm25_cache()


if __name__ == "__main__":
    main()
