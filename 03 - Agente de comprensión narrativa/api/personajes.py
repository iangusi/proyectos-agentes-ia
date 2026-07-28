"""Listado, ficha, cronología de personajes, y el grafo de relaciones (vive aquí porque se
ensambla a partir de las mismas entidades de personajes/eventos, no es un módulo aparte)."""
from fastapi import APIRouter, HTTPException

from services import grafo_service, personajes_service, progreso_service
from storage import obtener_repositorio

router = APIRouter(prefix="/libros/{book_id}", tags=["personajes"])


@router.get("/personajes")
def listar_personajes_endpoint(book_id: str):
    repo = obtener_repositorio()
    ultimo = progreso_service.obtener_ultimo_capitulo_permitido(repo, book_id)
    return personajes_service.listar_personajes(repo, book_id, ultimo)


@router.get("/personajes/{character_id}")
def obtener_ficha_endpoint(book_id: str, character_id: str):
    repo = obtener_repositorio()
    ultimo = progreso_service.obtener_ultimo_capitulo_permitido(repo, book_id)
    try:
        return personajes_service.obtener_ficha(repo, book_id, character_id, ultimo)
    except ValueError as e:
        raise HTTPException(status_code=404, detail=str(e))


@router.get("/personajes/{character_id}/cronologia")
def obtener_cronologia_endpoint(book_id: str, character_id: str):
    repo = obtener_repositorio()
    ultimo = progreso_service.obtener_ultimo_capitulo_permitido(repo, book_id)
    return personajes_service.obtener_cronologia(repo, book_id, character_id, ultimo)


@router.get("/grafo")
def obtener_grafo_endpoint(book_id: str):
    repo = obtener_repositorio()
    ultimo = progreso_service.obtener_ultimo_capitulo_permitido(repo, book_id)
    return grafo_service.obtener_grafo(repo, book_id, ultimo)
