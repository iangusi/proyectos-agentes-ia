"""Servicio de acceso y mutación de deadlines."""
from typing import Optional

import config
from storage import json_store as store


def listar(**filtros) -> list[dict]:
    return store.listar(config.DEADLINES_PATH, **filtros)


def obtener(id_deadline: int) -> Optional[dict]:
    return store.obtener_por_id(config.DEADLINES_PATH, "id_deadline", id_deadline)


def usuarios_de_deadline(id_deadline: int) -> list[int]:
    vinculos = store.listar(config.USUARIO_DEADLINE_PATH, id_deadline=id_deadline)
    return [v["id_usuario"] for v in vinculos]


def deadlines_de_usuario(id_usuario: int) -> list[int]:
    vinculos = store.listar(config.USUARIO_DEADLINE_PATH, id_usuario=id_usuario)
    return [v["id_deadline"] for v in vinculos]


def crear(titulo: str, usuarios: list[int], fecha: str, prioridad: int, descripcion: str, estado: str) -> dict:
    registro = store.insertar(config.DEADLINES_PATH, "id_deadline", {
        "titulo": titulo,
        "fecha_limite": fecha,
        "prioridad": prioridad,
        "descripcion": descripcion,
        "estado": estado,
    })
    for id_usuario in usuarios:
        store.agregar_vinculo(
            config.USUARIO_DEADLINE_PATH, {"id_usuario": id_usuario, "id_deadline": registro["id_deadline"]}
        )
    return registro


def actualizar(
    id_deadline: int,
    titulo: Optional[str] = None,
    usuarios: Optional[list[int]] = None,
    fecha: Optional[str] = None,
    prioridad: Optional[int] = None,
    descripcion: Optional[str] = None,
) -> Optional[dict]:
    actualizado = store.actualizar(config.DEADLINES_PATH, "id_deadline", id_deadline, {
        "titulo": titulo,
        "fecha_limite": fecha,
        "prioridad": prioridad,
        "descripcion": descripcion,
    })
    if actualizado is None:
        return None
    if usuarios is not None:
        store.eliminar_vinculos(config.USUARIO_DEADLINE_PATH, id_deadline=id_deadline)
        for id_usuario in usuarios:
            store.agregar_vinculo(config.USUARIO_DEADLINE_PATH, {"id_usuario": id_usuario, "id_deadline": id_deadline})
    return actualizado


def marcar_estado(id_deadline: int, estado: str) -> Optional[dict]:
    return store.actualizar(config.DEADLINES_PATH, "id_deadline", id_deadline, {"estado": estado})


def eliminar(id_deadline: int) -> bool:
    eliminado = store.eliminar(config.DEADLINES_PATH, "id_deadline", id_deadline)
    if eliminado:
        store.eliminar_vinculos(config.USUARIO_DEADLINE_PATH, id_deadline=id_deadline)
    return eliminado
