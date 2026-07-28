"""Filtro de spoilers: única implementación de la regla `chapter_number <= last_read_chapter`.

Regla de uso obligatoria para todo el backend: la capa api/ resuelve
`obtener_ultimo_capitulo_permitido(...)` UNA VEZ por request y lo pasa explícito a cada función
de servicio que lo necesite. Ningún otro servicio vuelve a consultar `reader_progress` por su
cuenta ni reimplementa la comparación `<=` — así hay un solo lugar que puede tener el bug.

Hoy solo existe un progreso de lectura implícito por libro (sin login); `user_id` ya vive en el
esquema como nullable para no bloquear esa extensión futura, pero esta capa solo lee/escribe las
filas donde `user_id is None`.
"""
from typing import Optional

from domain import tablas
from storage.base_repo import RepositorioBase
from storage.vector_base_repo import FiltroBusquedaVectorial


def obtener_ultimo_capitulo_permitido(repo: RepositorioBase, book_id: str) -> int:
    filas = [f for f in repo.listar(tablas.READER_PROGRESS, book_id=book_id) if f.get("user_id") is None]
    return filas[0]["last_read_chapter"] if filas else 0


def fijar_progreso(repo: RepositorioBase, book_id: str, last_read_chapter: int) -> dict:
    libro = repo.obtener_por_id(tablas.BOOKS, "id", book_id)
    if libro is None:
        raise ValueError(f"el libro {book_id} no existe")
    if not (0 <= last_read_chapter <= libro["chapter_count"]):
        raise ValueError(f"last_read_chapter debe estar entre 0 y {libro['chapter_count']}")

    existentes = [f for f in repo.listar(tablas.READER_PROGRESS, book_id=book_id) if f.get("user_id") is None]
    if existentes:
        return repo.actualizar(tablas.READER_PROGRESS, "id", existentes[0]["id"], {"last_read_chapter": last_read_chapter})
    return repo.insertar(tablas.READER_PROGRESS, "id", {"book_id": book_id, "last_read_chapter": last_read_chapter})


def filtrar_por_capitulo(registros: list[dict], campo_capitulo: str, ultimo_capitulo_permitido: int) -> list[dict]:
    """registros[i][campo_capitulo] <= ultimo_capitulo_permitido. Un registro sin ese campo
    (None) se excluye por seguridad — nunca se asume visible ante la duda."""
    return [
        r for r in registros
        if r.get(campo_capitulo) is not None and r[campo_capitulo] <= ultimo_capitulo_permitido
    ]


def construir_filtro_vectorial(book_id: str, ultimo_capitulo_permitido: int, character_name: Optional[str] = None) -> FiltroBusquedaVectorial:
    return FiltroBusquedaVectorial(book_id=book_id, chapter_number_max=ultimo_capitulo_permitido, character_name=character_name)
