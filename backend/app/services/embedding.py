import logging
from typing import List
import numpy as np
from sentence_transformers import SentenceTransformer

logger = logging.getLogger(__name__)

# Load model once at module level (singleton pattern)
MODEL_NAME = "all-MiniLM-L6-v2"
_model: SentenceTransformer | None = None


def get_embedding_model() -> SentenceTransformer:
    global _model
    if _model is None:
        logger.info(f"Loading local embedding model: {MODEL_NAME}...")
        _model = SentenceTransformer(MODEL_NAME)
        logger.info("Embedding model loaded successfully.")
    return _model


def generate_embedding(text: str) -> List[float]:
    """Converts text into a normalized 384-dimensional float list for MySQL JSON storage."""
    cleaned_text = text.strip()
    if not cleaned_text:
        return [0.0] * 384

    model = get_embedding_model()
    # normalize_embeddings=True ensures vector length is 1.0,
    # which means cosine similarity simplifies to a fast dot product!
    vector = model.encode(cleaned_text, normalize_embeddings=True)
    return vector.tolist()


def cosine_similarity(vec_a: List[float], vec_b: List[float]) -> float:
    """Computes cosine similarity between two embedding vectors in range [-1.0, 1.0]."""
    if not vec_a or not vec_b:
        return 0.0

    a = np.array(vec_a, dtype=np.float32)
    b = np.array(vec_b, dtype=np.float32)

    norm_a = np.linalg.norm(a)
    norm_b = np.linalg.norm(b)
    if norm_a == 0.0 or norm_b == 0.0:
        return 0.0

    score = float(np.dot(a, b) / (norm_a * norm_b))
    return round(max(0.0, min(1.0, score)), 4)