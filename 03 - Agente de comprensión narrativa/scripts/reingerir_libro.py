"""Vuelve a procesar un libro YA ingerido con los prompts y schemas actuales.

Cuando cambian los prompts de extracción, los libros ya ingeridos se quedan con el análisis viejo
y no hay forma de mejorarlo: el pipeline solo sabe crear, no rehacer. Este script cierra ese hueco.
Conserva el `book_id` (así siguen valiendo las URLs del frontend), el archivo fuente y el progreso
de lectura; descarta y regenera todo lo derivado.

ATENCIÓN — rompe a propósito el invariante "ningún DELETE" de storage/schema.sql. Ese invariante
vale para el runtime (todo es append-only o transición de estado), pero reprocesar exige descartar
lo derivado: es preferible un script de administración explícito a no poder aplicar prompts nuevos.
El borrado va en UNA transacción de psycopg2, en orden de claves foráneas, para no dejar nunca el
libro a medio borrar. Se usa psycopg2 y no el repositorio por el mismo motivo que
scripts/aplicar_schema.py: PostgREST no es la herramienta para esto.

Uso:
    python scripts/reingerir_libro.py <book_id> [--si]
"""
import argparse
import logging
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import psycopg2  # noqa: E402

import config  # noqa: E402
from domain import tablas  # noqa: E402
from domain.enums import ProcessingStatus  # noqa: E402
from pipeline import runner  # noqa: E402
from storage import obtener_repositorio, obtener_repositorio_vectorial  # noqa: E402

logging.basicConfig(level=config.LOG_LEVEL, format="%(levelname)s %(name)s: %(message)s")

# Orden de borrado: de las tablas que apuntan a otras hacia las apuntadas. `books` y
# `reader_progress` NO se tocan (el libro y el progreso del lector sobreviven al reproceso).
_BORRADOS_EN_ORDEN = (
    ("processing_steps", "book_id = %(book_id)s"),
    ("narrative_state_checkpoints", "book_id = %(book_id)s"),
    ("narrative_state", "book_id = %(book_id)s"),
    ("relationship_snapshots", "chapter_id IN (SELECT id FROM chapters WHERE book_id = %(book_id)s)"),
    ("character_personality_snapshots", "chapter_id IN (SELECT id FROM chapters WHERE book_id = %(book_id)s)"),
    ("chapter_summaries", "book_id = %(book_id)s"),
    ("event_participants", "event_id IN (SELECT id FROM events WHERE book_id = %(book_id)s)"),
    ("relationships", "book_id = %(book_id)s"),
    # events se referencia a sí misma (related_event_id) y desde relationships.origin_event_id:
    # ambas se limpian antes, así que a estas alturas el DELETE ya no tiene referencias vivas.
    ("events", "book_id = %(book_id)s"),
    ("chunks", "scene_id IN (SELECT s.id FROM scenes s JOIN chapters c ON c.id = s.chapter_id WHERE c.book_id = %(book_id)s)"),
    ("scenes", "chapter_id IN (SELECT id FROM chapters WHERE book_id = %(book_id)s)"),
    ("entity_aliases", "book_id = %(book_id)s"),
    ("characters", "book_id = %(book_id)s"),
    ("locations", "book_id = %(book_id)s"),
    ("organizations", "book_id = %(book_id)s"),
    ("objects", "book_id = %(book_id)s"),
    ("chapters", "book_id = %(book_id)s"),
)


def _borrar_datos_derivados(book_id: str) -> dict[str, int]:
    if not config.SUPABASE_DB_URL:
        raise SystemExit("SUPABASE_DB_URL no está configurado en el .env (hace falta para el borrado)")

    borrados: dict[str, int] = {}
    conn = psycopg2.connect(config.SUPABASE_DB_URL, connect_timeout=15)
    try:
        with conn.cursor() as cur:
            for tabla, condicion in _BORRADOS_EN_ORDEN:
                cur.execute(f"DELETE FROM {tabla} WHERE {condicion}", {"book_id": book_id})
                if cur.rowcount:
                    borrados[tabla] = cur.rowcount
        conn.commit()
    finally:
        conn.close()
    return borrados


def _ruta_del_archivo(libro: dict, book_id: str) -> Path:
    """El .txt original; si no está, el canónico ya normalizado (paso 3 es idempotente)."""
    origen = config.LIBROS_SUBIDOS_DIR / book_id / "source" / (libro.get("source_storage_path") or "")
    if origen.is_file():
        return origen
    canonico = config.LIBROS_SUBIDOS_DIR / (libro.get("canonical_text_path") or "")
    if canonico.is_file():
        return canonico
    raise SystemExit(f"No encuentro el texto del libro {book_id} en disco (ni source/ ni extracted/canonical.txt)")


def reingerir(book_id: str, sin_confirmar: bool = False) -> None:
    repo = obtener_repositorio()
    vector_repo = obtener_repositorio_vectorial()

    libro = repo.obtener_por_id(tablas.BOOKS, "id", book_id)
    if libro is None:
        raise SystemExit(f"El libro {book_id} no existe.")

    ruta = _ruta_del_archivo(libro, book_id)
    capitulos = len(repo.listar(tablas.CHAPTERS, book_id=book_id))
    eventos = len(repo.listar(tablas.EVENTS, book_id=book_id))

    print(f"Libro: {libro.get('title')} ({book_id})")
    print(f"Texto: {ruta}")
    print(f"Se DESCARTARÁN {capitulos} capítulo(s), {eventos} evento(s) y todo lo derivado de ellos.")
    print("Se conservan: la ficha del libro, el archivo y tu progreso de lectura.\n")

    if not sin_confirmar:
        if input("¿Continuar? (escribe 'si'): ").strip().lower() != "si":
            raise SystemExit("Cancelado.")

    print("Borrando datos derivados…")
    borrados = _borrar_datos_derivados(book_id)
    for tabla, n in borrados.items():
        print(f"  {tabla}: {n}")

    puntos = vector_repo.eliminar_por_libro(book_id)
    print(f"  qdrant: {puntos} punto(s)")

    repo.actualizar(
        tablas.BOOKS, "id", book_id,
        {"processing_status": ProcessingStatus.UPLOAD.value, "chapter_count": 0},
    )

    print("\nReprocesando con los prompts actuales…")
    runner.procesar_libro_nuevo(repo, vector_repo, book_id, ruta)

    libro_final = repo.obtener_por_id(tablas.BOOKS, "id", book_id)
    print(f"\nHecho. Estado: {libro_final.get('processing_status')}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Reprocesa un libro ya ingerido con los prompts actuales.")
    parser.add_argument("book_id")
    parser.add_argument("--si", action="store_true", help="no pedir confirmación")
    args = parser.parse_args()
    reingerir(args.book_id, args.si)
