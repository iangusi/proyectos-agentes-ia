"""Borrado completo y permanente de un libro. Rompe deliberadamente el invariante "ningún DELETE"
de schema.sql — a diferencia de scripts/reingerir_libro.py (que preserva books/reader_progress
porque reingiere el MISMO libro), aquí se borra TODO, incluida la fila de books.

No es transaccional entre tablas (RepositorioBase no expone transacciones cruzadas); cada borrado
es idempotente (borrar filas que ya no existen no es error), así que un fallo a medio camino se
resuelve simplemente reintentando el mismo DELETE.
"""
from domain import tablas
from storage.base_repo import RepositorioBase
from storage.vector_base_repo import VectorRepositorioBase


def eliminar_libro_completo(repo: RepositorioBase, vector_repo: VectorRepositorioBase, book_id: str) -> dict[str, int]:
    """Borra en orden de claves foráneas (de lo que apunta hacia lo apuntado), igual que
    scripts/reingerir_libro.py::_BORRADOS_EN_ORDEN, pero extendido con reader_progress y books."""
    borrados: dict[str, int] = {}

    def _borrar(tabla: str, **filtros) -> None:
        n = repo.eliminar_por_filtro(tabla, **filtros)
        if n:
            borrados[tabla] = n

    chapter_ids = [c["id"] for c in repo.listar(tablas.CHAPTERS, book_id=book_id)]
    scene_ids = [s["id"] for cid in chapter_ids for s in repo.listar(tablas.SCENES, chapter_id=cid)]
    event_ids = [e["id"] for e in repo.listar(tablas.EVENTS, book_id=book_id)]

    _borrar(tablas.PROCESSING_STEPS, book_id=book_id)
    _borrar(tablas.NARRATIVE_STATE_CHECKPOINTS, book_id=book_id)
    _borrar(tablas.NARRATIVE_STATE, book_id=book_id)
    if chapter_ids:
        _borrar(tablas.RELATIONSHIP_SNAPSHOTS, chapter_id=chapter_ids)
        _borrar(tablas.CHARACTER_PERSONALITY_SNAPSHOTS, chapter_id=chapter_ids)
    _borrar(tablas.CHAPTER_SUMMARIES, book_id=book_id)
    if event_ids:
        _borrar(tablas.EVENT_PARTICIPANTS, event_id=event_ids)
    _borrar(tablas.RELATIONSHIPS, book_id=book_id)
    _borrar(tablas.EVENTS, book_id=book_id)
    if scene_ids:
        _borrar(tablas.CHUNKS, scene_id=scene_ids)
    if chapter_ids:
        _borrar(tablas.SCENES, chapter_id=chapter_ids)
    _borrar(tablas.ENTITY_ALIASES, book_id=book_id)
    _borrar(tablas.CHARACTERS, book_id=book_id)
    _borrar(tablas.LOCATIONS, book_id=book_id)
    _borrar(tablas.ORGANIZATIONS, book_id=book_id)
    _borrar(tablas.OBJECTS, book_id=book_id)
    _borrar(tablas.CHAPTERS, book_id=book_id)
    _borrar(tablas.READER_PROGRESS, book_id=book_id)
    _borrar(tablas.BOOKS, id=book_id)

    puntos = vector_repo.eliminar_por_libro(book_id)
    if puntos:
        borrados["qdrant"] = puntos
    return borrados
