"""Añade la capa de síntesis (paso 14b) a un libro ya ingerido, sin reprocesar sus escenas.

Los libros ingeridos antes de que existiera el paso 14b tienen sus eventos, personajes y
relaciones en la base, pero no el recap de capítulo, ni los dossiers, ni las relaciones explicadas
— es decir, todo lo que el lector realmente lee. Reprocesar el libro entero costaría una llamada
al LLM por escena; esto cuesta UNA por capítulo.

Lo que este script NO puede recuperar: `description`/`immediate_cause`/`consequence`/
`por_que_importa` de los eventos y el `resumen` de las escenas, porque los produce el paso 13 al
leer el texto. Un libro ingerido con la versión anterior los tiene vacíos, y el paso 14b redactará
el capítulo con menos material del que tendría en una ingesta nueva. Para calidad máxima hay que
volver a subir el libro.

Uso:
    python scripts/resintetizar_libro.py <book_id> [--capitulo N] [--forzar]

    --capitulo N   sintetiza solo ese número de capítulo (para probar sin gastar cuota).
    --forzar       rehace también los capítulos que ya tienen resumen (por defecto se saltan).
"""
import argparse
import logging
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import config  # noqa: E402
from domain import tablas  # noqa: E402
from pipeline import paso_14b_chapter_synthesis  # noqa: E402
from storage import obtener_repositorio  # noqa: E402

logging.basicConfig(level=config.LOG_LEVEL, format="%(levelname)s %(name)s: %(message)s")


def resintetizar(book_id: str, solo_capitulo: int | None = None, forzar: bool = False) -> int:
    repo = obtener_repositorio()

    libro = repo.obtener_por_id(tablas.BOOKS, "id", book_id)
    if libro is None:
        raise SystemExit(f"El libro {book_id} no existe.")

    capitulos = sorted(repo.listar(tablas.CHAPTERS, book_id=book_id), key=lambda c: c.get("sequence_number") or 0)
    if solo_capitulo is not None:
        capitulos = [c for c in capitulos if c.get("sequence_number") == solo_capitulo]
        if not capitulos:
            raise SystemExit(f"El libro {book_id} no tiene un capítulo con sequence_number={solo_capitulo}.")

    print(f"Libro: {libro.get('title')} — {len(capitulos)} capítulo(s) a revisar.\n")

    sintetizados = 0
    for capitulo in capitulos:
        numero = capitulo.get("sequence_number")
        etiqueta = f"cap. {numero} ({capitulo.get('display_title')})"

        if not forzar and repo.listar(tablas.CHAPTER_SUMMARIES, chapter_id=capitulo["id"]):
            print(f"  {etiqueta}: ya tiene resumen, se salta (usa --forzar para rehacerlo).")
            continue

        # En orden ascendente a propósito: el paso 14b lee los resúmenes de los capítulos
        # anteriores para que el arco de cada personaje sea acumulativo.
        print(f"  {etiqueta}: sintetizando…")
        resultado = paso_14b_chapter_synthesis.ejecutar(repo, book_id, capitulo)
        if not resultado.resumen_generado:
            print(f"  {etiqueta}: sin escenas ni eventos analizados, nada que sintetizar.")
            continue
        print(
            f"  {etiqueta}: listo — {resultado.dossiers_guardados} dossier(s), "
            f"{resultado.relaciones_explicadas} relación(es) explicada(s)."
        )
        sintetizados += 1

    print(f"\nHecho: {sintetizados} capítulo(s) sintetizado(s).")
    return sintetizados


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Genera los recaps y dossiers de un libro ya ingerido.")
    parser.add_argument("book_id")
    parser.add_argument("--capitulo", type=int, default=None, help="sintetizar solo este número de capítulo")
    parser.add_argument("--forzar", action="store_true", help="rehacer capítulos que ya tienen resumen")
    args = parser.parse_args()
    resintetizar(args.book_id, args.capitulo, args.forzar)
