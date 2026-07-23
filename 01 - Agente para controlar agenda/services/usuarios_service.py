"""Servicio de acceso a usuarios."""
from typing import Iterable, Optional

import config
from storage import json_store as store


def listar(nombre: Optional[str] = None) -> list[dict]:
    registros = store.load(config.USUARIOS_PATH)
    if not nombre:
        return registros
    nombre_lower = nombre.strip().lower()
    return [u for u in registros if nombre_lower in u["nombre"].lower()]


def obtener(id_usuario: int) -> Optional[dict]:
    return store.obtener_por_id(config.USUARIOS_PATH, "id_usuario", id_usuario)


def obtener_nombres(ids: Iterable[int]) -> list[str]:
    usuarios = store.load(config.USUARIOS_PATH)
    por_id = {u["id_usuario"]: u["nombre"] for u in usuarios}
    return [por_id[i] for i in ids if i in por_id]
