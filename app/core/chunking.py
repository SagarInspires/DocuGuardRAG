from typing import List, Dict

from app.core.config import settings


def get_tokenizer():
    """
    Tokenizer of the embedding model itself, so chunk length is measured in
    the same units the embedder truncates at (word pieces, not tiktoken).
    """
    from app.core.embeddings import get_embedding_model

    return get_embedding_model().tokenizer


def make_safe_location(value: str) -> str:
    """
    Makes section/page text safe for chunk_id.
    """
    return (
        value.replace(" ", "_")
        .replace("/", "_")
        .replace("\\", "_")
        .replace(":", "_")
        .replace("\n", "_")
    )


def split_text_into_windows(
    text: str,
    tokenizer,
    chunk_size: int,
    chunk_overlap: int,
) -> List[str]:
    """
    Slides a token window over `text` and returns slices of the ORIGINAL
    text (via character offsets), so casing and spacing are preserved.
    """

    if chunk_overlap >= chunk_size:
        raise ValueError("chunk_overlap must be smaller than chunk_size")

    encoded = tokenizer(
        text,
        add_special_tokens=False,
        return_offsets_mapping=True,
        truncation=False,
    )

    offsets = encoded["offset_mapping"]

    if not offsets:
        return []

    windows = []
    start = 0
    step = chunk_size - chunk_overlap

    while start < len(offsets):
        end = min(start + chunk_size, len(offsets))

        char_start = offsets[start][0]
        char_end = offsets[end - 1][1]
        window_text = text[char_start:char_end].strip()

        if window_text:
            windows.append(window_text)

        # Last window reached: don't emit a redundant tail that is fully
        # contained in the previous chunk.
        if end >= len(offsets):
            break

        start += step

    return windows


def chunk_pages(pages: List[Dict]) -> List[Dict]:
    """
    Converts parsed PDF pages, Markdown sections, or LaTeX sections
    into smaller overlapping chunks.

    Supports input items like:

    PDF:
        {
            "source": "paper.pdf",
            "page": 1,
            "section": None,
            "text": "...",
            "extraction_method": "pymupdf"
        }

    Markdown / LaTeX:
        {
            "source": "README.md",
            "page": None,
            "section": "Installation",
            "text": "..."
        }
    """

    tokenizer = get_tokenizer()
    all_chunks = []

    chunk_size = settings.chunk_size
    chunk_overlap = settings.chunk_overlap

    for page in pages:
        source = page["source"]
        page_number = page.get("page")
        section = page.get("section")
        extraction_method = page.get("extraction_method", "")
        text = page["text"]

        if page_number is not None:
            location = f"p{page_number}"
        else:
            location = f"s{section or 'document'}"

        safe_location = make_safe_location(location)

        windows = split_text_into_windows(
            text=text,
            tokenizer=tokenizer,
            chunk_size=chunk_size,
            chunk_overlap=chunk_overlap,
        )

        for chunk_index, chunk_text in enumerate(windows):
            chunk_id = f"{source}_{safe_location}_c{chunk_index}"

            all_chunks.append(
                {
                    "chunk_id": chunk_id,
                    "source": source,
                    "page": page_number,
                    "section": section,
                    "extraction_method": extraction_method,
                    "chunk_index": chunk_index,
                    "text": chunk_text
                }
            )

    return all_chunks
