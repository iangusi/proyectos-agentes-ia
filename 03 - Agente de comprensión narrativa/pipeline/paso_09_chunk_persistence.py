"""Paso 9: persiste los chunks generados de una escena."""
from dataclasses import dataclass
import hashlib

from domain import tablas
from domain.enums import EmbeddingStatus
from pipeline.paso_08_chunk_generation import ChunkGenerado
from storage.base_repo import RepositorioBase


@dataclass
class ResultadoPersistenciaChunks:
    scene_id: str
    chunks_saved: int
    chunks: list[dict]


def ejecutar(repo: RepositorioBase, scene_id: str, chunks: list[ChunkGenerado]) -> ResultadoPersistenciaChunks:
    filas_persistidas = []
    for chunk in chunks:
        fila = repo.insertar(
            tablas.CHUNKS,
            "id",
            {
                "scene_id": scene_id,
                "sequence_number": chunk.sequence_number,
                "content_text": chunk.content_text,
                "start_offset": chunk.start_offset,
                "end_offset": chunk.end_offset,
                "token_count": chunk.token_count,
                "word_count": chunk.word_count,
                "overlap_before": chunk.overlap_before,
                "content_hash": hashlib.sha256(chunk.content_text.encode("utf-8")).hexdigest(),
                "embedding_status": EmbeddingStatus.PENDING.value,
            },
        )
        filas_persistidas.append(fila)

    return ResultadoPersistenciaChunks(
        scene_id=scene_id,
        chunks_saved=len(filas_persistidas),
        chunks=filas_persistidas,
    )
