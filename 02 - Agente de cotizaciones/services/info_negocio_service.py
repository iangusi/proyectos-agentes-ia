"""Consulta de información oficial del negocio (políticas, pagos, entregas, garantías, etc.)."""
from domain import tablas
from storage.base_repo import RepositorioBase


def consultar(repo: RepositorioBase, categoria: str = None) -> list[dict]:
    """Devuelve la información activa, opcionalmente filtrada por categoría."""
    return repo.listar(tablas.INFORMACION_NEGOCIO, categoria=categoria, activo=True)
