"""Paso 10: genera embeddings para chunks recién persistidos.

No incluye metadata narrativa (personajes/lugar/punto de vista) porque esa aún no se ha
extraído — llega en el paso 14 y se re-indexa entonces (ver pipeline/paso_11_vector_persistence).
"""
from dataclasses import dataclass

from integrations import gemini_client


@dataclass
class EmbeddingGenerado:
    chunk_id: str
    vector: list[float]


def ejecutar(chunks: list[dict], task_type: str = "RETRIEVAL_DOCUMENT") -> list[EmbeddingGenerado]:
    return [
        EmbeddingGenerado(chunk_id=chunk["id"], vector=gemini_client.generar_embedding(chunk["content_text"], task_type=task_type))
        for chunk in chunks
    ]
