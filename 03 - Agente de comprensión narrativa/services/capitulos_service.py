"""Recaps de capítulo escritos para el lector (los redacta pipeline/paso_14b_chapter_synthesis).

Pertenecen a la funcionalidad de línea de tiempo: son el "qué pasó" en prosa que acompaña a los
marcadores de evento del eje. Como toda fila de chapter_summaries cuelga de un chapter_id, el
filtrado por progreso es el mismo `filtrar_por_capitulo` que usan el resto de vistas.
"""
from domain import tablas
from services import progreso_service
from storage.base_repo import RepositorioBase


def obtener_resumenes(repo: RepositorioBase, book_id: str, ultimo_capitulo_permitido: int) -> dict:
    capitulos = {c["id"]: c for c in repo.listar(tablas.CHAPTERS, book_id=book_id)}

    resumenes = []
    for fila in repo.listar(tablas.CHAPTER_SUMMARIES, book_id=book_id):
        capitulo = capitulos.get(fila.get("chapter_id"))
        if capitulo is None:
            continue
        resumenes.append(
            {
                "chapter_id": capitulo["id"],
                "chapter_number": capitulo.get("sequence_number"),
                "chapter_title": capitulo.get("display_title"),
                "resumen_breve": fila.get("resumen_breve"),
                "resumen_extenso": fila.get("resumen_extenso"),
            }
        )

    resumenes = progreso_service.filtrar_por_capitulo(resumenes, "chapter_number", ultimo_capitulo_permitido)
    resumenes.sort(key=lambda r: r["chapter_number"])
    return {
        "book_id": book_id,
        "ultimo_capitulo_permitido": ultimo_capitulo_permitido,
        "capitulos": resumenes,
    }
