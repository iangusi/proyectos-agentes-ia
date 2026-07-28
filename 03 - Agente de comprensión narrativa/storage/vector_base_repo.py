"""Interfaz de repositorio vectorial — deliberadamente distinta de RepositorioBase.

Qdrant no tiene "tablas" ni actualización parcial por igualdad de campos: trabaja con puntos
(id + vector + payload), búsqueda por similitud y borrado masivo por filtro. Forzarlo al contrato
listar/obtener_por_id/insertar/actualizar de un repositorio relacional sería una abstracción con
fugas (¿qué significaría "actualizar" un embedding parcialmente?).
"""
from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from typing import Optional


class ErrorRepositorioVectorial(Exception):
    """Fallo de conexión o de la API del almacenamiento vectorial."""


@dataclass
class PuntoVectorial:
    chunk_id: str
    vector: list[float]
    payload: dict = field(default_factory=dict)
    """Payload esperado (ver plan): book_id, chapter_id, chapter_number (int, clave para el
    filtro de spoilers), scene_id, chunk_id, content_text, content_hash, characters, location,
    point_of_view."""


@dataclass
class FiltroBusquedaVectorial:
    book_id: str
    chapter_number_max: int
    character_name: Optional[str] = None


@dataclass
class ResultadoBusquedaVectorial:
    chunk_id: str
    score: float
    payload: dict


class VectorRepositorioBase(ABC):
    @abstractmethod
    def upsert_chunks(self, puntos: list[PuntoVectorial]) -> None:
        """Inserta o reemplaza puntos por chunk_id (idempotente)."""

    @abstractmethod
    def buscar_similares(
        self,
        embedding_consulta: list[float],
        filtros: FiltroBusquedaVectorial,
        top_k: int = 5,
    ) -> list[ResultadoBusquedaVectorial]:
        """Top-k puntos más similares que además cumplen book_id exacto y
        chapter_number <= filtros.chapter_number_max (y character_name si se da)."""

    @abstractmethod
    def eliminar_por_libro(self, book_id: str) -> int:
        """Elimina todos los puntos de ese libro. Devuelve la cantidad eliminada."""
