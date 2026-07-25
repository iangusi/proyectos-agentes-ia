"""Identificación y listado de administradores autorizados."""
from typing import Optional

from domain import tablas
from storage.base_repo import RepositorioBase


def es_administrador(repo: RepositorioBase, telefono: str) -> Optional[dict]:
    """Devuelve la fila del administrador activo con ese teléfono, o None si no es administrador."""
    admin = repo.obtener_por_id(tablas.ADMINISTRADORES, "telefono", telefono)
    if admin and admin.get("activo"):
        return admin
    return None


def listar_activos(repo: RepositorioBase) -> list[dict]:
    return repo.listar(tablas.ADMINISTRADORES, activo=True)
