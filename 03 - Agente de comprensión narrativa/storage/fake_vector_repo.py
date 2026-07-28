"""Implementación en memoria de VectorRepositorioBase, usada en tests y en VECTOR_BACKEND=fake."""
import math
import threading

from storage.vector_base_repo import (
    FiltroBusquedaVectorial,
    PuntoVectorial,
    ResultadoBusquedaVectorial,
    VectorRepositorioBase,
)


def _similitud_coseno(a: list[float], b: list[float]) -> float:
    producto_punto = sum(x * y for x, y in zip(a, b))
    norma_a = math.sqrt(sum(x * x for x in a))
    norma_b = math.sqrt(sum(y * y for y in b))
    if norma_a == 0 or norma_b == 0:
        return 0.0
    return producto_punto / (norma_a * norma_b)


class FakeVectorRepositorio(VectorRepositorioBase):
    def __init__(self) -> None:
        self._puntos: dict[str, PuntoVectorial] = {}
        self._lock = threading.Lock()

    def reset(self) -> None:
        with self._lock:
            self._puntos = {}

    def upsert_chunks(self, puntos: list[PuntoVectorial]) -> None:
        with self._lock:
            for punto in puntos:
                self._puntos[punto.chunk_id] = punto

    def buscar_similares(
        self,
        embedding_consulta: list[float],
        filtros: FiltroBusquedaVectorial,
        top_k: int = 5,
    ) -> list[ResultadoBusquedaVectorial]:
        with self._lock:
            candidatos = []
            for punto in self._puntos.values():
                payload = punto.payload
                if payload.get("book_id") != filtros.book_id:
                    continue
                if payload.get("chapter_number", 0) > filtros.chapter_number_max:
                    continue
                if filtros.character_name and filtros.character_name not in payload.get("characters", []):
                    continue
                score = _similitud_coseno(embedding_consulta, punto.vector)
                candidatos.append(ResultadoBusquedaVectorial(chunk_id=punto.chunk_id, score=score, payload=dict(payload)))
        candidatos.sort(key=lambda r: r.score, reverse=True)
        return candidatos[:top_k]

    def eliminar_por_libro(self, book_id: str) -> int:
        with self._lock:
            a_eliminar = [cid for cid, p in self._puntos.items() if p.payload.get("book_id") == book_id]
            for cid in a_eliminar:
                del self._puntos[cid]
            return len(a_eliminar)
