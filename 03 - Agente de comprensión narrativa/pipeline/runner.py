"""Orquestador del pipeline de ingesta (pasos 2-16).

Asume que el libro ya fue validado (paso 1) y su fila en `books` ya existe — eso lo hace
services/libros_service.py antes de invocar este runner, porque un archivo inválido o duplicado
nunca debe llegar a crear una fila. Este módulo registra cada paso en `processing_steps`
(running -> completed/failed): los pasos en sí solo calculan, nunca escriben su propio estado.

`procesar_libro_nuevo` corre el pipeline completo desde cero. `agregar_capitulo` es la variante
incremental: NO reprocesa capítulos ya persistidos (el canonical.txt se extiende por
concatenación, la numeración de capítulos continúa desde el máximo existente, el análisis
secuencial retoma desde narrative_state.last_processed_scene_id) — el costo caro (LLM +
embeddings) queda acotado al texto nuevo; solo timeline_generation recalcula sobre todos los
eventos del libro, y es barato (un ORDER BY + UPDATE sobre, como mucho, unos cientos de filas).

`reintentar_procesamiento` (botón "Reintentar" del front) reanuda un libro en 'error' sin
reprocesar lo ya persistido: reutiliza el mismo `last_processed_scene_id` que ya usa
`agregar_capitulo`, así que _procesar_capitulos es resumible por construcción sin importar cuál de
las dos funciones haya fallado a mitad de camino.
"""
from contextlib import contextmanager
from dataclasses import asdict
from datetime import datetime, timezone
import logging
from pathlib import Path
from typing import Optional

import config
from domain import tablas
from domain.enums import ProcessingStatus, StepName, StepStatus
from pipeline import (
    paso_02_text_extraction,
    paso_03_text_normalization,
    paso_04_chapter_detection,
    paso_04b_chapter_detection_llm,
    paso_05_chapter_persistence,
    paso_06_scene_detection,
    paso_06b_scene_detection_llm,
    paso_07_scene_persistence,
    paso_08_chunk_generation,
    paso_09_chunk_persistence,
    paso_10_embedding_generation,
    paso_11_vector_persistence,
    paso_12_narrative_context_initialization,
    paso_13_sequential_scene_analysis,
    paso_14_narrative_state_update,
    paso_14b_chapter_synthesis,
    paso_15_timeline_generation,
    paso_16_graph_generation,
)
from storage.base_repo import RepositorioBase
from storage.vector_base_repo import VectorRepositorioBase

logger = logging.getLogger(__name__)


def _ahora() -> str:
    return datetime.now(timezone.utc).isoformat()


@contextmanager
def _paso(repo: RepositorioBase, book_id: str, step_name: str):
    """Registra running->completed/failed en processing_steps alrededor de un paso."""
    fila = repo.insertar(
        tablas.PROCESSING_STEPS,
        "id",
        {"book_id": book_id, "step_name": step_name, "status": StepStatus.RUNNING.value, "started_at": _ahora()},
    )
    metrics: dict = {}
    try:
        logger.info("Libro %s: iniciando paso '%s'", book_id, step_name)
        yield metrics
        repo.actualizar(
            tablas.PROCESSING_STEPS, "id", fila["id"],
            {"status": StepStatus.COMPLETED.value, "finished_at": _ahora(), "metrics": metrics},
        )
        logger.info("Libro %s: paso '%s' completado", book_id, step_name)
    except Exception as e:
        repo.actualizar(
            tablas.PROCESSING_STEPS, "id", fila["id"],
            {"status": StepStatus.FAILED.value, "finished_at": _ahora(), "error_message": str(e)},
        )
        logger.exception("Libro %s: paso '%s' falló", book_id, step_name)
        raise


def _detectar_y_persistir_escenas(repo: RepositorioBase, book_id: str, capitulo: dict) -> list[dict]:
    """Idempotente: si el capítulo ya tiene escenas persistidas (reanudación tras un fallo
    posterior), las reutiliza en vez de volver a detectarlas/insertarlas — evita duplicar contra
    UNIQUE(chapter_id, sequence_number)."""
    existentes = sorted(repo.listar(tablas.SCENES, chapter_id=capitulo["id"]), key=lambda e: e["sequence_number"])
    if existentes:
        return existentes

    with _paso(repo, book_id, StepName.SCENE_DETECTION.value) as metrics:
        escenas_detectadas = paso_06_scene_detection.ejecutar(capitulo["content_text"])
        # Cada escena candidata se evalúa por separado (no solo cuando el capítulo entero es una
        # única escena): una escena entre separadores explícitos puede ser igual de larga y
        # también necesita subdividirse antes de pasar por el análisis narrativo (paso 13).
        expandidas = []
        for escena in escenas_detectadas:
            if paso_06b_scene_detection_llm.debe_subdividir(escena):
                expandidas.extend(paso_06b_scene_detection_llm.dividir_con_llm(escena))
            else:
                expandidas.append(escena)
        for indice, escena in enumerate(expandidas):
            escena.sequence_number = indice
        escenas_detectadas = expandidas
        metrics["scenes_detected"] = len(escenas_detectadas)

    with _paso(repo, book_id, StepName.SCENE_PERSISTENCE.value) as metrics:
        resultado_escenas = paso_07_scene_persistence.ejecutar(repo, capitulo["id"], escenas_detectadas)
        metrics["scenes_saved"] = resultado_escenas.scenes_saved

    return resultado_escenas.escenas


def _generar_y_persistir_chunks(repo: RepositorioBase, book_id: str, escena: dict) -> list[dict]:
    """Idempotente por el mismo motivo que _detectar_y_persistir_escenas: relevante cuando la
    reanudación cae justo en la escena que estaba a medias al fallar (chunks ya persistidos pero
    el análisis narrativo de la escena todavía no)."""
    existentes = sorted(repo.listar(tablas.CHUNKS, scene_id=escena["id"]), key=lambda c: c["sequence_number"])
    if existentes:
        return existentes

    with _paso(repo, book_id, StepName.CHUNK_GENERATION.value) as metrics:
        chunks_generados = paso_08_chunk_generation.ejecutar(escena["content_text"])
        metrics["chunks_generated"] = len(chunks_generados)

    with _paso(repo, book_id, StepName.CHUNK_PERSISTENCE.value) as metrics:
        resultado_chunks = paso_09_chunk_persistence.ejecutar(repo, escena["id"], chunks_generados)
        metrics["chunks_saved"] = resultado_chunks.chunks_saved

    return resultado_chunks.chunks


def _embeber_y_vectorizar(
    repo: RepositorioBase, vector_repo: VectorRepositorioBase, book_id: str, capitulo: dict, escena: dict, chunks: list[dict]
) -> list[paso_10_embedding_generation.EmbeddingGenerado]:
    with _paso(repo, book_id, StepName.EMBEDDING_GENERATION.value) as metrics:
        embeddings = paso_10_embedding_generation.ejecutar(chunks)
        metrics["embeddings_generated"] = len(embeddings)

    with _paso(repo, book_id, StepName.VECTOR_PERSISTENCE.value) as metrics:
        resultado_vectores = paso_11_vector_persistence.ejecutar(
            repo, vector_repo, book_id, capitulo["id"], capitulo["sequence_number"], escena["id"], chunks, embeddings,
        )
        metrics["vectors_indexed"] = resultado_vectores.vectors_indexed

    return embeddings


def _analizar_y_actualizar_estado(
    repo: RepositorioBase, vector_repo: VectorRepositorioBase, book_id: str, capitulo: dict, escena: dict,
    chunks: list[dict], embeddings: list[paso_10_embedding_generation.EmbeddingGenerado],
) -> None:
    estado = repo.listar(tablas.NARRATIVE_STATE, book_id=book_id)[0]

    with _paso(repo, book_id, StepName.SEQUENTIAL_SCENE_ANALYSIS.value) as metrics:
        analisis = paso_13_sequential_scene_analysis.ejecutar(
            estado_global=estado["global_state"],
            resumen_capitulo_actual=estado["chapter_state"].get("summary") or "",
            estado_capitulo_actual=estado["chapter_state"],
            resumen_escena_anterior=estado["scene_memory"].get("previous_scene_summary"),
            texto_escena_actual=escena["content_text"],
        )
        metrics["characters_detected"] = len(analisis.personajes)
        metrics["events_detected"] = len(analisis.eventos)
        metrics["relationships_detected"] = len(analisis.relaciones)

    with _paso(repo, book_id, StepName.NARRATIVE_STATE_UPDATE.value) as metrics:
        resultado_estado = paso_14_narrative_state_update.ejecutar(repo, book_id, capitulo, escena, analisis)
        metrics["events_created"] = resultado_estado.events_created
        metrics["entities_updated"] = resultado_estado.entities_updated

    paso_11_vector_persistence.reindexar_con_metadata_narrativa(
        vector_repo, book_id, capitulo["id"], capitulo["sequence_number"], escena["id"], chunks, embeddings,
        resultado_estado.characters_mencionados, resultado_estado.location_dominante, resultado_estado.point_of_view,
    )


def _procesar_capitulos(
    repo: RepositorioBase, vector_repo: VectorRepositorioBase, book_id: str, capitulos: list[dict],
) -> None:
    """Corre escena-por-escena, en orden estricto, los pasos 6-14 sobre `capitulos` (ya
    persistidos). Asume narrative_state ya inicializado (paso 12).

    Resumible por construcción: `narrative_state.last_processed_scene_id` (actualizado al final de
    paso_14_narrative_state_update.py junto con last_processed_chapter_id) marca hasta dónde llegó
    la última corrida. Si el capítulo "en curso" no está siquiera en `capitulos` (el caso normal de
    agregar_capitulo, que solo trae capítulos NUEVOS), no hay nada que saltar y se procesa todo
    como siempre — cero cambio de comportamiento para una ingesta nunca interrumpida.
    """
    estado = repo.listar(tablas.NARRATIVE_STATE, book_id=book_id)[0]
    last_processed_scene_id = estado.get("last_processed_scene_id")
    capitulo_en_progreso_id = estado.get("last_processed_chapter_id")
    ids_capitulos = {c["id"] for c in capitulos}
    saltar = bool(last_processed_scene_id) and capitulo_en_progreso_id in ids_capitulos

    for capitulo in sorted(capitulos, key=lambda c: c["sequence_number"]):
        if capitulo["id"] != capitulo_en_progreso_id:
            repo.actualizar(
                tablas.NARRATIVE_STATE, "id", estado["id"],
                {"chapter_state": dict(paso_12_narrative_context_initialization.ESTADO_CAPITULO_INICIAL)},
            )
        escenas = _detectar_y_persistir_escenas(repo, book_id, capitulo)
        for escena in escenas:
            if saltar:
                if escena["id"] == last_processed_scene_id:
                    saltar = False
                continue
            chunks = _generar_y_persistir_chunks(repo, book_id, escena)
            embeddings = _embeber_y_vectorizar(repo, vector_repo, book_id, capitulo, escena, chunks)
            _analizar_y_actualizar_estado(repo, vector_repo, book_id, capitulo, escena, chunks, embeddings)
        _sintetizar_capitulo(repo, book_id, capitulo)


def _sintetizar_capitulo(repo: RepositorioBase, book_id: str, capitulo: dict) -> None:
    """Paso 14b, una vez por capítulo y solo cuando TODAS sus escenas ya pasaron por el análisis
    secuencial: redacta el recap y los dossiers que lee el usuario. Va detrás del bucle de escenas
    porque necesita el capítulo completo, no un estado a medias."""
    if not config.SINTESIS_CAPITULO_ACTIVA:
        return
    if repo.listar(tablas.CHAPTER_SUMMARIES, chapter_id=capitulo["id"]):
        return  # ya sintetizado en una corrida anterior (reanudación): no repetir la llamada LLM
    with _paso(repo, book_id, StepName.CHAPTER_SYNTHESIS.value) as metrics:
        resultado_sintesis = paso_14b_chapter_synthesis.ejecutar(repo, book_id, capitulo)
        metrics.update(asdict(resultado_sintesis))


def _finalizar_libro(repo: RepositorioBase, book_id: str) -> None:
    with _paso(repo, book_id, StepName.TIMELINE_GENERATION.value) as metrics:
        resultado_timeline = paso_15_timeline_generation.ejecutar(repo, book_id)
        metrics.update(asdict(resultado_timeline))

    with _paso(repo, book_id, StepName.GRAPH_GENERATION.value) as metrics:
        resultado_grafo = paso_16_graph_generation.ejecutar(repo, book_id)
        metrics.update(asdict(resultado_grafo))

    repo.actualizar(
        tablas.BOOKS, "id", book_id,
        {"processing_status": ProcessingStatus.READY.value, "processed_at": _ahora()},
    )


def procesar_libro_nuevo(repo: RepositorioBase, vector_repo: VectorRepositorioBase, book_id: str, ruta_archivo: Path) -> None:
    """Corre el pipeline completo (pasos 2-16) para un libro recién creado."""
    try:
        repo.actualizar(tablas.BOOKS, "id", book_id, {
            "processing_status": ProcessingStatus.EXTRACTING.value,
            "pending_operation": "initial",
            "pending_source_path": ruta_archivo.name,
        })

        with _paso(repo, book_id, StepName.TEXT_EXTRACTION.value) as metrics:
            resultado_extraccion = paso_02_text_extraction.ejecutar(ruta_archivo, book_id)
            metrics.update(asdict(resultado_extraccion))
            repo.actualizar(tablas.BOOKS, "id", book_id, {"raw_text_path": resultado_extraccion.raw_text_path})

        with _paso(repo, book_id, StepName.TEXT_NORMALIZATION.value) as metrics:
            texto_raw = (config.LIBROS_SUBIDOS_DIR / resultado_extraccion.raw_text_path).read_text(encoding="utf-8")
            resultado_normalizacion = paso_03_text_normalization.ejecutar(texto_raw, book_id)
            metrics.update({k: v for k, v in asdict(resultado_normalizacion).items() if k != "metricas"})
            metrics.update(resultado_normalizacion.metricas)
            repo.actualizar(tablas.BOOKS, "id", book_id, {"canonical_text_path": resultado_normalizacion.canonical_text_path})

        texto_canonico = (config.LIBROS_SUBIDOS_DIR / resultado_normalizacion.canonical_text_path).read_text(encoding="utf-8")

        repo.actualizar(tablas.BOOKS, "id", book_id, {"processing_status": ProcessingStatus.PROCESSING.value})

        with _paso(repo, book_id, StepName.CHAPTER_DETECTION.value) as metrics:
            capitulos_detectados = paso_04_chapter_detection.ejecutar(texto_canonico)
            if paso_04b_chapter_detection_llm.debe_reintentar(capitulos_detectados, texto_canonico):
                capitulos_detectados = paso_04b_chapter_detection_llm.detectar_con_llm(texto_canonico)
            metrics["chapters_detected"] = len(capitulos_detectados)

        with _paso(repo, book_id, StepName.CHAPTER_PERSISTENCE.value) as metrics:
            resultado_capitulos = paso_05_chapter_persistence.ejecutar(repo, book_id, texto_canonico, capitulos_detectados)
            metrics["chapters_saved"] = resultado_capitulos.chapters_saved

        repo.actualizar(tablas.BOOKS, "id", book_id, {"pending_operation": "", "pending_source_path": ""})

        with _paso(repo, book_id, StepName.NARRATIVE_CONTEXT_INITIALIZATION.value) as metrics:
            contexto = paso_12_narrative_context_initialization.ejecutar(repo, book_id)
            metrics["global_state_created"] = True

        _procesar_capitulos(repo, vector_repo, book_id, resultado_capitulos.capitulos)
        _finalizar_libro(repo, book_id)

        logger.info("Libro %s: pipeline completo (16 pasos) — %d capítulos", book_id, resultado_capitulos.chapters_saved)
    except Exception:
        repo.actualizar(tablas.BOOKS, "id", book_id, {"processing_status": ProcessingStatus.ERROR.value})
        raise


def agregar_capitulo(repo: RepositorioBase, vector_repo: VectorRepositorioBase, book_id: str, ruta_archivo_capitulo: Path) -> None:
    """Ingesta incremental: agrega el texto de `ruta_archivo_capitulo` como capítulo(s) nuevos
    al final de un libro ya existente, sin reprocesar lo ya persistido."""
    try:
        libro = repo.obtener_por_id(tablas.BOOKS, "id", book_id)
        if libro is None:
            raise ValueError(f"libro {book_id} no existe")

        repo.actualizar(tablas.BOOKS, "id", book_id, {
            "processing_status": ProcessingStatus.EXTRACTING.value,
            "pending_operation": "add_chapter",
            "pending_source_path": ruta_archivo_capitulo.name,
        })

        with _paso(repo, book_id, StepName.TEXT_EXTRACTION.value) as metrics:
            resultado_extraccion = paso_02_text_extraction.ejecutar(ruta_archivo_capitulo, book_id)
            metrics.update(asdict(resultado_extraccion))

        with _paso(repo, book_id, StepName.TEXT_NORMALIZATION.value) as metrics:
            texto_raw_nuevo = (config.LIBROS_SUBIDOS_DIR / resultado_extraccion.raw_text_path).read_text(encoding="utf-8")
            resultado_normalizacion = paso_03_text_normalization.ejecutar(texto_raw_nuevo, book_id)
            metrics.update({k: v for k, v in asdict(resultado_normalizacion).items() if k != "metricas"})

        texto_canonico_previo = (config.LIBROS_SUBIDOS_DIR / libro["canonical_text_path"]).read_text(encoding="utf-8") if libro.get("canonical_text_path") else ""
        texto_capitulo_nuevo = (config.LIBROS_SUBIDOS_DIR / resultado_normalizacion.canonical_text_path).read_text(encoding="utf-8")
        offset_base = len(texto_canonico_previo) + (2 if texto_canonico_previo else 0)  # separador "\n\n"
        texto_canonico_completo = f"{texto_canonico_previo}\n\n{texto_capitulo_nuevo}" if texto_canonico_previo else texto_capitulo_nuevo

        ruta_canonico_completo = config.LIBROS_SUBIDOS_DIR / book_id / "extracted" / "canonical.txt"
        ruta_canonico_completo.write_text(texto_canonico_completo, encoding="utf-8")
        repo.actualizar(tablas.BOOKS, "id", book_id, {"canonical_text_path": f"{book_id}/extracted/canonical.txt", "processing_status": ProcessingStatus.PROCESSING.value})

        with _paso(repo, book_id, StepName.CHAPTER_DETECTION.value) as metrics:
            capitulos_detectados_relativos = paso_04_chapter_detection.ejecutar(texto_capitulo_nuevo)
            if paso_04b_chapter_detection_llm.debe_reintentar(capitulos_detectados_relativos, texto_capitulo_nuevo):
                capitulos_detectados_relativos = paso_04b_chapter_detection_llm.detectar_con_llm(texto_capitulo_nuevo)
            metrics["chapters_detected"] = len(capitulos_detectados_relativos)

        capitulos_existentes = repo.listar(tablas.CHAPTERS, book_id=book_id)
        siguiente_sequence = (max((c["sequence_number"] for c in capitulos_existentes), default=-1)) + 1
        for capitulo in capitulos_detectados_relativos:
            capitulo.sequence_number += siguiente_sequence
            capitulo.start_offset += offset_base
            capitulo.end_offset += offset_base

        with _paso(repo, book_id, StepName.CHAPTER_PERSISTENCE.value) as metrics:
            resultado_capitulos = paso_05_chapter_persistence.ejecutar(repo, book_id, texto_canonico_completo, capitulos_detectados_relativos)
            metrics["chapters_saved"] = resultado_capitulos.chapters_saved
            repo.actualizar(tablas.BOOKS, "id", book_id, {"chapter_count": len(capitulos_existentes) + resultado_capitulos.chapters_saved})

        repo.actualizar(tablas.BOOKS, "id", book_id, {"pending_operation": "", "pending_source_path": ""})

        _procesar_capitulos(repo, vector_repo, book_id, resultado_capitulos.capitulos)
        _finalizar_libro(repo, book_id)

        logger.info("Libro %s: capítulo(s) nuevo(s) agregados incrementalmente (+%d)", book_id, resultado_capitulos.chapters_saved)
    except Exception:
        repo.actualizar(tablas.BOOKS, "id", book_id, {"processing_status": ProcessingStatus.ERROR.value})
        raise


def reintentar_procesamiento(repo: RepositorioBase, vector_repo: VectorRepositorioBase, book_id: str) -> None:
    """Botón "Reintentar": reanuda un libro en 'error' desde donde se quedó, sin reprocesar lo ya
    persistido.

    Tres casos, según `books.pending_operation` (fijado al principio de procesar_libro_nuevo/
    agregar_capitulo y limpiado justo después de que SU paso de persistencia de capítulos
    complete con éxito):
    - "add_chapter": esa invocación nunca llegó a persistir sus capítulos nuevos — se re-invoca
      agregar_capitulo con el mismo archivo (siguiente_sequence se recalcula igual que la vez
      anterior, así que no hay riesgo de duplicar).
    - "initial" (o sin pending_operation pero SIN ningún capítulo persistido — libro de antes de
      esta migración, o fallo tan temprano que ni siquiera hay pending_operation grabado): la
      única fuente fiable es el archivo original ya guardado por libros_service.registrar_libro_nuevo.
    - Cualquier otro caso: los capítulos ya están completos (paso 5 ya corrió con éxito) — solo
      falta reanudar el bucle de escenas + finalizar, exactamente el mismo camino sin importar si
      el origen fue una ingesta inicial o un agregar_capitulo.
    """
    libro = repo.obtener_por_id(tablas.BOOKS, "id", book_id)
    if libro is None:
        raise ValueError(f"libro {book_id} no existe")

    pendiente = libro.get("pending_operation")
    if pendiente == "add_chapter":
        nombre = libro.get("pending_source_path") or ""
        ruta = config.LIBROS_SUBIDOS_DIR / book_id / "capitulos_nuevos" / nombre
        agregar_capitulo(repo, vector_repo, book_id, ruta)
        return

    if pendiente == "initial" or not repo.listar(tablas.CHAPTERS, book_id=book_id):
        nombre = libro.get("pending_source_path") or libro.get("source_storage_path") or ""
        ruta = config.LIBROS_SUBIDOS_DIR / book_id / "source" / nombre
        procesar_libro_nuevo(repo, vector_repo, book_id, ruta)
        return

    try:
        repo.actualizar(tablas.BOOKS, "id", book_id, {"processing_status": ProcessingStatus.PROCESSING.value})
        capitulos = sorted(repo.listar(tablas.CHAPTERS, book_id=book_id), key=lambda c: c["sequence_number"])
        _procesar_capitulos(repo, vector_repo, book_id, capitulos)
        _finalizar_libro(repo, book_id)
    except Exception:
        repo.actualizar(tablas.BOOKS, "id", book_id, {"processing_status": ProcessingStatus.ERROR.value})
        raise
