"""Fijar/consultar el capítulo hasta donde ha leído el lector — la base del control de spoilers."""
from fastapi import APIRouter, HTTPException
from pydantic import BaseModel

from services import progreso_service
from storage import obtener_repositorio

router = APIRouter(prefix="/libros/{book_id}/progreso", tags=["progreso"])


class ProgresoRequest(BaseModel):
    last_read_chapter: int


@router.get("")
def obtener_progreso(book_id: str):
    ultimo = progreso_service.obtener_ultimo_capitulo_permitido(obtener_repositorio(), book_id)
    return {"book_id": book_id, "last_read_chapter": ultimo}


@router.put("")
def fijar_progreso(book_id: str, body: ProgresoRequest):
    try:
        fila = progreso_service.fijar_progreso(obtener_repositorio(), book_id, body.last_read_chapter)
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    return {"book_id": book_id, "last_read_chapter": fila["last_read_chapter"]}
