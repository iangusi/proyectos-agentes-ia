"""Paso 11: sube los embeddings a Qdrant (payload inicial) y marca los chunks como embedded.

`reindexar_con_metadata_narrativa` la usa el paso 14 para re-subir los MISMOS puntos (idempotente
por chunk_id) una vez que personajes/lugar/punto de vista ya se extrajeron — así el filtro de
spoilers en Qdrant (chapter_number) está disponible desde el primer momento, sin esperar a que
termine el análisis narrativo.
"""
from dataclasses import dataclass
from typing import Optional

from domain import tablas
from domain.enums import EmbeddingStatus
from pipeline.paso_10_embedding_generation import EmbeddingGenerado
from storage.base_repo import RepositorioBase
from storage.vector_base_repo import PuntoVectorial, VectorRepositorioBase


@dataclass
class ResultadoPersistenciaVectorial:
    vectors_indexed: int


def _construir_puntos(
    book_id: str,
    chapter_id: str,
    chapter_number: int,
    scene_id: str,
    chunks: list[dict],
    embeddings: list[EmbeddingGenerado],
    characters: list[str],
    location: Optional[str],
    point_of_view: Optional[str],
) -> list[PuntoVectorial]:
    embeddings_por_id = {e.chunk_id: e.vector for e in embeddings}
    puntos = []
    for chunk in chunks:
        vector = embeddings_por_id.get(chunk["id"])
        if vector is None:
            continue
        puntos.append(
            PuntoVectorial(
                chunk_id=chunk["id"],
                vector=vector,
                payload={
                    "book_id": book_id,
                    "chapter_id": chapter_id,
                    "chapter_number": chapter_number,
                    "scene_id": scene_id,
                    "chunk_id": chunk["id"],
                    "content_text": chunk["content_text"],
                    "content_hash": chunk["content_hash"],
                    "characters": characters,
                    "location": location,
                    "point_of_view": point_of_view,
                },
            )
        )
    return puntos


def ejecutar(
    repo: RepositorioBase,
    vector_repo: VectorRepositorioBase,
    book_id: str,
    chapter_id: str,
    chapter_number: int,
    scene_id: str,
    chunks: list[dict],
    embeddings: list[EmbeddingGenerado],
) -> ResultadoPersistenciaVectorial:
    puntos = _construir_puntos(book_id, chapter_id, chapter_number, scene_id, chunks, embeddings, [], None, None)
    vector_repo.upsert_chunks(puntos)
    for chunk in chunks:
        repo.actualizar(
            tablas.CHUNKS, "id", chunk["id"],
            {"embedding_status": EmbeddingStatus.EMBEDDED.value, "qdrant_point_id": chunk["id"]},
        )
    return ResultadoPersistenciaVectorial(vectors_indexed=len(puntos))


def reindexar_con_metadata_narrativa(
    vector_repo: VectorRepositorioBase,
    book_id: str,
    chapter_id: str,
    chapter_number: int,
    scene_id: str,
    chunks: list[dict],
    embeddings: list[EmbeddingGenerado],
    characters: list[str],
    location: Optional[str],
    point_of_view: Optional[str],
) -> None:
    puntos = _construir_puntos(book_id, chapter_id, chapter_number, scene_id, chunks, embeddings, characters, location, point_of_view)
    vector_repo.upsert_chunks(puntos)
