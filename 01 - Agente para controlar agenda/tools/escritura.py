"""Herramientas de escritura: crear, modificar, marcar y eliminar eventos y deadlines.

Todas requieren confirmación del usuario antes de ejecutarse de verdad; esa lógica vive en
el orquestador (orchestrator/confirmacion.py), no aquí — estas funciones ejecutan directo.
"""
from typing import Optional

from services import deadlines_service, eventos_service


def crear_deadline(
    titulo: str, usuarios: list[int], fecha: str, prioridad: int, descripcion: str, estado: str
) -> dict:
    registro = deadlines_service.crear(titulo, usuarios, fecha, prioridad, descripcion, estado)
    return {"resultado": "OK", "id_deadline": registro["id_deadline"]}


def crear_evento(
    titulo: str,
    usuarios: list[int],
    fecha: str,
    hora: str,
    duracion_minutos: int,
    ubicacion: str,
    descripcion: str,
) -> dict:
    resultado = eventos_service.crear(titulo, usuarios, fecha, hora, duracion_minutos, ubicacion, descripcion)
    if "error" in resultado:
        return resultado
    return {"resultado": "OK", "id_evento": resultado["id_evento"]}


def marcar_deadline(id_deadline: int, estado: str) -> dict:
    actualizado = deadlines_service.marcar_estado(id_deadline, estado)
    if actualizado is None:
        return {"error": f"No se encontró la deadline con id {id_deadline}."}
    return {"resultado": "OK"}


def modificar_deadline(
    id_deadline: int,
    titulo: Optional[str] = None,
    usuarios: Optional[list[int]] = None,
    fecha: Optional[str] = None,
    prioridad: Optional[int] = None,
    descripcion: Optional[str] = None,
) -> dict:
    actualizado = deadlines_service.actualizar(id_deadline, titulo, usuarios, fecha, prioridad, descripcion)
    if actualizado is None:
        return {"error": f"No se encontró la deadline con id {id_deadline}."}
    return {"resultado": "OK"}


def modificar_evento(
    id_evento: int,
    titulo: Optional[str] = None,
    usuarios: Optional[list[int]] = None,
    fecha: Optional[str] = None,
    hora: Optional[str] = None,
    duracion_minutos: Optional[int] = None,
    ubicacion: Optional[str] = None,
    descripcion: Optional[str] = None,
) -> dict:
    resultado = eventos_service.actualizar(
        id_evento, titulo, usuarios, fecha, hora, duracion_minutos, ubicacion, descripcion
    )
    if "error" in resultado:
        return resultado
    return {"resultado": "OK"}


def eliminar_deadline(id_deadline: int) -> dict:
    if deadlines_service.eliminar(id_deadline):
        return {"resultado": "OK"}
    return {"error": f"No se encontró la deadline con id {id_deadline}."}


def eliminar_evento(id_evento: int) -> dict:
    if eventos_service.eliminar(id_evento):
        return {"resultado": "OK"}
    return {"error": f"No se encontró el evento con id {id_evento}."}
