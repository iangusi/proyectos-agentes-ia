"""Valida y registra libros nuevos ANTES de lanzar el pipeline de ingesta.

Un archivo inválido o duplicado nunca debe llegar a crear una fila en `books` ni a tocar el
pipeline — por eso este servicio corre el paso 1 (file_validation) y el chequeo de duplicados por
hash antes de insertar nada.
"""
from pathlib import Path
import shutil
from typing import Optional

import config
from domain import tablas
from domain.enums import ProcessingStatus
from pipeline import paso_01_file_validation
from storage import borrado_libro
from storage.base_repo import RepositorioBase
from storage.vector_base_repo import VectorRepositorioBase

ESTADOS_NO_TERMINALES = (ProcessingStatus.UPLOAD.value, ProcessingStatus.EXTRACTING.value, ProcessingStatus.PROCESSING.value)
ESTADOS_BORRABLES = {ProcessingStatus.READY.value, ProcessingStatus.ERROR.value}


class ErrorLibroInvalido(Exception):
    pass


class ErrorLibroDuplicado(Exception):
    def __init__(self, book_id: str):
        super().__init__(f"ya existe un libro con este mismo contenido: {book_id}")
        self.book_id = book_id


def registrar_libro_nuevo(repo: RepositorioBase, ruta_temporal: Path, filename_original: str, metadatos: dict) -> dict:
    """Valida, rechaza duplicados, crea la fila en `books` y copia el archivo a su ubicación
    definitiva. Devuelve {"book": <fila>, "ruta_archivo": Path} listo para pasarle al runner."""
    resultado_validacion = paso_01_file_validation.ejecutar(ruta_temporal, filename_original)
    if not resultado_validacion.valid:
        raise ErrorLibroInvalido("; ".join(resultado_validacion.errores))

    duplicados = repo.listar(tablas.BOOKS, source_hash=resultado_validacion.sha256)
    if duplicados:
        raise ErrorLibroDuplicado(duplicados[0]["id"])

    fila = repo.insertar(
        tablas.BOOKS, "id",
        {
            "title": metadatos["title"],
            "author": metadatos.get("author"),
            "description": metadatos.get("description"),
            "language_code": metadatos.get("language_code") or "es",
            "publication_year": metadatos.get("publication_year"),
            "source_filename": filename_original,
            "source_mime_type": resultado_validacion.detected_type,
            "source_file_size": resultado_validacion.byte_size,
            "source_hash": resultado_validacion.sha256,
            "source_storage_path": filename_original,
            "processing_status": ProcessingStatus.UPLOAD.value,
        },
    )

    destino = config.LIBROS_SUBIDOS_DIR / fila["id"] / "source" / filename_original
    destino.parent.mkdir(parents=True, exist_ok=True)
    shutil.copy(ruta_temporal, destino)

    return {"book": fila, "ruta_archivo": destino}


def listar_libros(repo: RepositorioBase) -> list[dict]:
    return repo.listar(tablas.BOOKS)


def obtener_libro(repo: RepositorioBase, book_id: str) -> Optional[dict]:
    return repo.obtener_por_id(tablas.BOOKS, "id", book_id)


def obtener_estado_procesamiento(repo: RepositorioBase, book_id: str) -> list[dict]:
    return repo.listar(tablas.PROCESSING_STEPS, book_id=book_id)


def marcar_libros_huerfanos_como_error(repo: RepositorioBase) -> list[str]:
    """Al arrancar el backend, cualquier libro en un estado no-terminal quedó ahí porque el
    BackgroundTask que lo procesaba murió con el proceso anterior (nada puede seguir corriendo en
    background de un proceso ya terminado) — se marca error para que el botón "Reintentar" lo
    recupere. Devuelve los ids marcados."""
    huerfanos = [l for l in repo.listar(tablas.BOOKS) if l.get("processing_status") in ESTADOS_NO_TERMINALES]
    for libro in huerfanos:
        repo.actualizar(tablas.BOOKS, "id", libro["id"], {"processing_status": ProcessingStatus.ERROR.value})
    return [l["id"] for l in huerfanos]


def eliminar_libro(repo: RepositorioBase, vector_repo: VectorRepositorioBase, book_id: str) -> dict[str, int]:
    """Borra un libro completo y todo lo derivado. Asume que el llamador ya verificó existencia y
    que `processing_status` está en ESTADOS_BORRABLES."""
    borrados = borrado_libro.eliminar_libro_completo(repo, vector_repo, book_id)
    directorio = config.LIBROS_SUBIDOS_DIR / book_id
    if directorio.exists():
        shutil.rmtree(directorio, ignore_errors=True)
    return borrados
