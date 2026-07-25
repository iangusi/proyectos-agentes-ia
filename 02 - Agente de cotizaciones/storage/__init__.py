"""Fábrica del repositorio activo según config.REPO_BACKEND."""
from typing import Optional

import config
from storage.base_repo import RepositorioBase

_instancia: Optional[RepositorioBase] = None


def obtener_repositorio() -> RepositorioBase:
    """Singleton perezoso: crea el repositorio (fake o sheets) la primera vez que se pide."""
    global _instancia
    if _instancia is None:
        _instancia = _crear_repositorio()
    return _instancia


def establecer_repositorio(repo: RepositorioBase) -> None:
    """Permite a los tests (o al arranque de la app) inyectar una instancia concreta."""
    global _instancia
    _instancia = repo


def _crear_repositorio() -> RepositorioBase:
    if config.REPO_BACKEND == "sheets":
        from storage.sheets_repo import SheetsRepositorio
        return SheetsRepositorio(config.GOOGLE_SHEETS_ID, config.GOOGLE_SHEETS_CREDENTIALS_PATH)
    from storage.fake_repo import FakeRepositorio
    return FakeRepositorio(seed=True)
