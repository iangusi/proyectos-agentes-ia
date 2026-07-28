"""Línea de tiempo global de un libro: el eje de eventos y los recaps de sus capítulos."""
from typing import Literal

from fastapi import APIRouter

from services import capitulos_service, progreso_service, timeline_service
from storage import obtener_repositorio

router = APIRouter(prefix="/libros/{book_id}/linea-tiempo", tags=["timeline"])


@router.get("")
def obtener_linea_tiempo(book_id: str, orden: Literal["narrativo", "historia"] = "narrativo"):
    repo = obtener_repositorio()
    ultimo = progreso_service.obtener_ultimo_capitulo_permitido(repo, book_id)
    return timeline_service.obtener_linea_global(repo, book_id, ultimo, orden=orden)


@router.get("/capitulos")
def obtener_resumenes_capitulo(book_id: str):
    """Qué pasa en cada capítulo, en prosa. Vive bajo este router (y no en uno propio) porque es
    la misma funcionalidad que el eje: el recap explica los eventos que el eje solo marca."""
    repo = obtener_repositorio()
    ultimo = progreso_service.obtener_ultimo_capitulo_permitido(repo, book_id)
    return capitulos_service.obtener_resumenes(repo, book_id, ultimo)
