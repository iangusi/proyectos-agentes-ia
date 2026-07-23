"""Servicio de acceso a equipos y su membresía."""
from typing import Optional

import config
from storage import json_store as store
from services import usuarios_service


def listar(titulo: Optional[str] = None) -> list[dict]:
    """Devuelve equipos (opcionalmente filtrados por título) junto con sus usuarios."""
    equipos = store.load(config.EQUIPOS_PATH)
    if titulo:
        titulo_lower = titulo.strip().lower()
        equipos = [e for e in equipos if titulo_lower in e["titulo"].lower()]
    resultado = []
    for equipo in equipos:
        ids_usuarios = usuarios_de_equipo(equipo["id_equipo"])
        usuarios = [usuarios_service.obtener(i) for i in ids_usuarios]
        resultado.append({**equipo, "usuarios": [u for u in usuarios if u]})
    return resultado


def obtener(id_equipo: int) -> Optional[dict]:
    return store.obtener_por_id(config.EQUIPOS_PATH, "id_equipo", id_equipo)


def usuarios_de_equipo(id_equipo: int) -> list[int]:
    vinculos = store.listar(config.USUARIO_EQUIPO_PATH, id_equipo=id_equipo)
    return [v["id_usuario"] for v in vinculos]


def usuarios_de_equipos(ids_equipo: list[int]) -> list[int]:
    ids: set[int] = set()
    for id_equipo in ids_equipo:
        ids.update(usuarios_de_equipo(id_equipo))
    return list(ids)
