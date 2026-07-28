"""Paso 5: persiste los capítulos detectados y actualiza books.chapter_count."""
from dataclasses import dataclass
from typing import Optional

from domain import tablas
from pipeline.paso_04_chapter_detection import CapituloDetectado
from storage.base_repo import RepositorioBase


@dataclass
class ResultadoPersistenciaCapitulos:
    book_id: str
    chapters_saved: int
    first_chapter_id: Optional[str]
    last_chapter_id: Optional[str]
    capitulos: list[dict]  # filas persistidas completas, para encadenar los pasos siguientes


def ejecutar(repo: RepositorioBase, book_id: str, canonical_text: str, capitulos: list[CapituloDetectado]) -> ResultadoPersistenciaCapitulos:
    filas_persistidas = []
    for capitulo in capitulos:
        fila = repo.insertar(
            tablas.CHAPTERS,
            "id",
            {
                "book_id": book_id,
                "sequence_number": capitulo.sequence_number,
                "display_title": capitulo.display_title,
                "chapter_type": capitulo.chapter_type,
                "content_text": canonical_text[capitulo.start_offset:capitulo.end_offset],
                "word_count": capitulo.word_count,
                "start_offset": capitulo.start_offset,
                "end_offset": capitulo.end_offset,
            },
        )
        filas_persistidas.append(fila)

    repo.actualizar(tablas.BOOKS, "id", book_id, {"chapter_count": len(filas_persistidas)})

    return ResultadoPersistenciaCapitulos(
        book_id=book_id,
        chapters_saved=len(filas_persistidas),
        first_chapter_id=filas_persistidas[0]["id"] if filas_persistidas else None,
        last_chapter_id=filas_persistidas[-1]["id"] if filas_persistidas else None,
        capitulos=filas_persistidas,
    )
