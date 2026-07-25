"""Historial completo de mensajes por conversación (fuente oficial, no la memoria de Gemini)."""
from domain import tablas
from services import fechas_utils
from storage.base_repo import RepositorioBase


def guardar_mensaje(
    repo: RepositorioBase,
    id_conversacion: str,
    origen: str,
    contenido: str,
    tipo_contenido: str = "texto",
    archivo_url: str = None,
) -> dict:
    return repo.insertar(tablas.MENSAJES, "id_mensaje", {
        "id_conversacion": id_conversacion,
        "origen": origen,
        "contenido": contenido,
        "tipo_contenido": tipo_contenido,
        "archivo_url": archivo_url,
        "fecha_hora": fechas_utils.ahora_str(),
    })


def historial_completo(repo: RepositorioBase, id_conversacion: str) -> list[dict]:
    return repo.listar(tablas.MENSAJES, id_conversacion=id_conversacion)


def ultimos_mensajes_publicos(repo: RepositorioBase, id_conversacion: str, n: int) -> list[dict]:
    return historial_completo(repo, id_conversacion)[-n:]
