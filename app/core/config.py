from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    app_name: str = "DocuGuard RAG"

    raw_data_dir: str = "data/raw"
    processed_data_dir: str = "data/processed"

    # Chunk sizes are measured in embedding-model word pieces (not tiktoken
    # tokens). all-MiniLM-L6-v2 truncates input at 256 word pieces, so chunks
    # must stay below that or the tail of each chunk is never embedded.
    chunk_size: int = 200
    chunk_overlap: int = 40

    embedding_model: str = "sentence-transformers/all-MiniLM-L6-v2"
    vector_db_dir: str = "data/chroma_db"
    # The original "documents" collection used Chroma's default squared-L2
    # space. The cosine collection is separate so the old one stays intact
    # as a baseline; re-index documents to populate it.
    vector_collection: str = "documents_cosine"
    vector_space: str = "cosine"  # cosine | l2 | ip

    # Hybrid fusion: weighted Reciprocal Rank Fusion, score = w / (k + rank).
    rrf_k: int = 60
    rrf_vector_weight: float = 1.0
    rrf_bm25_weight: float = 1.0

    gemini_api_key: str | None = None
    gemini_model: str = "gemini-2.0-flash-lite"

    model_config = SettingsConfigDict(
        env_file=".env",
        extra="ignore"
    )


settings = Settings()