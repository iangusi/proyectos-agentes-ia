"""Fábricas de los repositorios activos según config.REPO_BACKEND / config.VECTOR_BACKEND."""
from typing import Optional

import config
from storage.base_repo import RepositorioBase
from storage.vector_base_repo import VectorRepositorioBase

_instancia: Optional[RepositorioBase] = None
_instancia_vectorial: Optional[VectorRepositorioBase] = None


def obtener_repositorio() -> RepositorioBase:
    """Singleton perezoso: crea el repositorio estructurado (fake o supabase) la primera vez."""
    global _instancia
    if _instancia is None:
        _instancia = _crear_repositorio()
    return _instancia


def establecer_repositorio(repo: RepositorioBase) -> None:
    """Permite a los tests (o al arranque de la app) inyectar una instancia concreta."""
    global _instancia
    _instancia = repo


def _crear_repositorio() -> RepositorioBase:
    if config.REPO_BACKEND == "supabase":
        from storage.supabase_repo import SupabaseRepositorio

        return SupabaseRepositorio()
    from storage.fake_repo import FakeRepositorio

    return FakeRepositorio()


def obtener_repositorio_vectorial() -> VectorRepositorioBase:
    """Singleton perezoso: crea el repositorio vectorial (fake o qdrant) la primera vez."""
    global _instancia_vectorial
    if _instancia_vectorial is None:
        _instancia_vectorial = _crear_repositorio_vectorial()
    return _instancia_vectorial


def establecer_repositorio_vectorial(repo: VectorRepositorioBase) -> None:
    global _instancia_vectorial
    _instancia_vectorial = repo


def _crear_repositorio_vectorial() -> VectorRepositorioBase:
    if config.VECTOR_BACKEND == "qdrant":
        from storage.qdrant_repo import QdrantRepositorio

        return QdrantRepositorio()
    from storage.fake_vector_repo import FakeVectorRepositorio

    return FakeVectorRepositorio()
