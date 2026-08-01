"""Subida y consulta de libros. El procesamiento pesado corre en BackgroundTasks (mismo
razonamiento que el webhook del proyecto 02: no bloquear el único event loop de uvicorn durante
una ingesta de varios minutos)."""
import logging
from pathlib import Path
import tempfile
from typing import Optional

from fastapi import APIRouter, BackgroundTasks, Form, HTTPException, UploadFile

import config
from domain import tablas
from domain.enums import ProcessingStatus
from pipeline import runner
from services import libros_service
from storage import obtener_repositorio, obtener_repositorio_vectorial

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/libros", tags=["libros"])


@router.post("", status_code=202)
async def subir_libro(
    background_tasks: BackgroundTasks,
    archivo: UploadFile,
    title: str = Form(...),
    author: Optional[str] = Form(None),
    description: Optional[str] = Form(None),
    language_code: str = Form("es"),
    publication_year: Optional[int] = Form(None),
):
    repo = obtener_repositorio()
    vector_repo = obtener_repositorio_vectorial()

    suffix = Path(archivo.filename or "").suffix or ".txt"
    with tempfile.NamedTemporaryFile(delete=False, suffix=suffix) as tmp:
        tmp.write(await archivo.read())
        ruta_temporal = Path(tmp.name)

    try:
        resultado = libros_service.registrar_libro_nuevo(
            repo, ruta_temporal, archivo.filename,
            {
                "title": title, "author": author, "description": description,
                "language_code": language_code, "publication_year": publication_year,
            },
        )
    except libros_service.ErrorLibroInvalido as e:
        raise HTTPException(status_code=400, detail=str(e))
    except libros_service.ErrorLibroDuplicado as e:
        raise HTTPException(status_code=409, detail={"error": "Archivo ya cargado", "book_id": e.book_id})
    finally:
        ruta_temporal.unlink(missing_ok=True)

    background_tasks.add_task(runner.procesar_libro_nuevo, repo, vector_repo, resultado["book"]["id"], resultado["ruta_archivo"])
    return {"book_id": resultado["book"]["id"], "processing_status": resultado["book"]["processing_status"]}


@router.get("")
def listar_libros_endpoint():
    return libros_service.listar_libros(obtener_repositorio())


@router.get("/{book_id}")
def obtener_libro_endpoint(book_id: str):
    libro = libros_service.obtener_libro(obtener_repositorio(), book_id)
    if libro is None:
        raise HTTPException(status_code=404, detail="libro no encontrado")
    return libro


@router.get("/{book_id}/procesamiento")
def obtener_procesamiento_endpoint(book_id: str):
    return libros_service.obtener_estado_procesamiento(obtener_repositorio(), book_id)


@router.post("/{book_id}/capitulos", status_code=202)
async def agregar_capitulo_endpoint(book_id: str, background_tasks: BackgroundTasks, archivo: UploadFile):
    repo = obtener_repositorio()
    vector_repo = obtener_repositorio_vectorial()
    libro = libros_service.obtener_libro(repo, book_id)
    if libro is None:
        raise HTTPException(status_code=404, detail="libro no encontrado")

    destino = config.LIBROS_SUBIDOS_DIR / book_id / "capitulos_nuevos" / archivo.filename
    destino.parent.mkdir(parents=True, exist_ok=True)
    destino.write_bytes(await archivo.read())

    background_tasks.add_task(runner.agregar_capitulo, repo, vector_repo, book_id, destino)
    return {"book_id": book_id, "processing_status": "processing"}


@router.post("/{book_id}/reintentar", status_code=202)
def reintentar_procesamiento_endpoint(book_id: str, background_tasks: BackgroundTasks):
    repo = obtener_repositorio()
    vector_repo = obtener_repositorio_vectorial()
    libro = libros_service.obtener_libro(repo, book_id)
    if libro is None:
        raise HTTPException(status_code=404, detail="libro no encontrado")
    if libro["processing_status"] != ProcessingStatus.ERROR.value:
        raise HTTPException(status_code=409, detail="el libro no está en estado de error")

    repo.actualizar(tablas.BOOKS, "id", book_id, {"processing_status": ProcessingStatus.PROCESSING.value})
    background_tasks.add_task(runner.reintentar_procesamiento, repo, vector_repo, book_id)
    return {"book_id": book_id, "processing_status": ProcessingStatus.PROCESSING.value}


@router.delete("/{book_id}", status_code=204)
def eliminar_libro_endpoint(book_id: str):
    repo = obtener_repositorio()
    vector_repo = obtener_repositorio_vectorial()
    libro = libros_service.obtener_libro(repo, book_id)
    if libro is None:
        raise HTTPException(status_code=404, detail="libro no encontrado")
    if libro["processing_status"] not in libros_service.ESTADOS_BORRABLES:
        raise HTTPException(status_code=409, detail="el libro se está procesando; espera a que termine")

    libros_service.eliminar_libro(repo, vector_repo, book_id)
