"""Manejo de errores del runner + ingesta incremental (agregar_capitulo).

El flujo feliz completo (16 pasos) está cubierto en test_runner_completo.py; aquí se cubren los
casos que ese archivo no ejercita: propagación de errores y que agregar_capitulo no reprocese lo
ya persistido.
"""
import config
from domain import tablas
from integrations import gemini_client
from llm.schemas_extraccion import AnalisisEscena, AnalisisLimitesEscena, PersonajeMencionado
from llm.schemas_sintesis import SintesisCapitulo
from pipeline import runner
from pipeline.paso_06_scene_detection import EscenaDetectada

_TEXTO_LIBRO = """Capítulo I

Elena caminaba por la playa mirando el horizonte, donde el barco de Ismael apareció esa mañana.
"""

_TEXTO_CAPITULO_NUEVO = """Capítulo II

Doña Casilda recordó la tormenta de hace diez años, cuando el padre de Elena desapareció en el mar.
"""


def _fake_generar_structured(prompt, schema, **opciones):
    if schema is AnalisisEscena:
        return AnalisisEscena(
            resumen_escena="resumen de prueba",
            personajes=[
                PersonajeMencionado(
                    nombre_canonico="Elena Duarte", alias_detectado="Elena", tipo_mencion="directa",
                    que_hace_en_la_escena="Camina por la playa.",
                )
            ],
        )
    if schema is AnalisisLimitesEscena:
        return AnalisisLimitesEscena(limites=[])
    if schema is SintesisCapitulo:
        return SintesisCapitulo(
            resumen_breve="Elena ve llegar el barco.",
            resumen_extenso="El capítulo contado en prosa.",
            resumen_acumulado_historia="Lo que ha pasado hasta ahora.",
        )
    raise AssertionError(f"schema inesperado: {schema}")


def _crear_libro(repo) -> str:
    fila = repo.insertar(
        tablas.BOOKS, "id",
        {
            "title": "El Faro de Dos Mareas", "source_filename": "faro.txt", "source_mime_type": "text/plain",
            "source_file_size": len(_TEXTO_LIBRO), "source_hash": "hash-de-prueba",
            "source_storage_path": "faro.txt", "processing_status": "upload",
        },
    )
    return fila["id"]


def test_pipeline_marca_error_si_falla_un_paso(tmp_path, monkeypatch, repo, vector_repo):
    monkeypatch.setattr(config, "LIBROS_SUBIDOS_DIR", tmp_path)
    book_id = _crear_libro(repo)
    ruta_inexistente = tmp_path / "no_existe.txt"

    try:
        runner.procesar_libro_nuevo(repo, vector_repo, book_id, ruta_inexistente)
        assert False, "debía propagar la excepción"
    except FileNotFoundError:
        pass

    libro = repo.obtener_por_id(tablas.BOOKS, "id", book_id)
    assert libro["processing_status"] == "error"

    pasos = repo.listar(tablas.PROCESSING_STEPS, book_id=book_id, step_name="text_extraction")
    assert len(pasos) == 1
    assert pasos[0]["status"] == "failed"
    assert pasos[0]["error_message"]


def test_agregar_capitulo_no_reprocesa_lo_ya_persistido(tmp_path, monkeypatch, repo, vector_repo):
    monkeypatch.setattr(config, "LIBROS_SUBIDOS_DIR", tmp_path)
    monkeypatch.setattr(gemini_client, "generar_embedding", lambda texto, task_type="RETRIEVAL_DOCUMENT": [0.1, 0.2])
    monkeypatch.setattr(gemini_client, "generar_structured", _fake_generar_structured)

    book_id = _crear_libro(repo)
    ruta_archivo = tmp_path / "origen.txt"
    ruta_archivo.write_text(_TEXTO_LIBRO, encoding="utf-8")
    runner.procesar_libro_nuevo(repo, vector_repo, book_id, ruta_archivo)

    capitulos_previos = repo.listar(tablas.CHAPTERS, book_id=book_id)
    chunks_previos = {c["id"] for c in repo.listar(tablas.CHUNKS)}
    assert len(capitulos_previos) == 1
    assert capitulos_previos[0]["sequence_number"] == 0

    ruta_capitulo_nuevo = tmp_path / "capitulo_nuevo.txt"
    ruta_capitulo_nuevo.write_text(_TEXTO_CAPITULO_NUEVO, encoding="utf-8")
    runner.agregar_capitulo(repo, vector_repo, book_id, ruta_capitulo_nuevo)

    libro = repo.obtener_por_id(tablas.BOOKS, "id", book_id)
    assert libro["processing_status"] == "ready"
    assert libro["chapter_count"] == 2

    capitulos = sorted(repo.listar(tablas.CHAPTERS, book_id=book_id), key=lambda c: c["sequence_number"])
    assert len(capitulos) == 2
    assert capitulos[0]["id"] == capitulos_previos[0]["id"]  # el capítulo original no se tocó
    assert capitulos[1]["sequence_number"] == 1
    assert capitulos[1]["display_title"] == "Capítulo II"

    # los chunks originales siguen existiendo tal cual (no se re-generaron)
    chunks_finales = {c["id"] for c in repo.listar(tablas.CHUNKS)}
    assert chunks_previos.issubset(chunks_finales)
    assert len(chunks_finales) > len(chunks_previos)

    # el estado narrativo global se conserva (mismo personaje, no se reinicia)
    personajes = repo.listar(tablas.CHARACTERS, book_id=book_id)
    assert len(personajes) == 1

    texto_canonico_completo = (tmp_path / book_id / "extracted" / "canonical.txt").read_text(encoding="utf-8")
    assert "Capítulo I" in texto_canonico_completo
    assert "Capítulo II" in texto_canonico_completo


def test_detectar_y_persistir_escenas_subdivide_cada_escena_larga_por_separado(monkeypatch, repo):
    """Cada escena candidata se evalúa por separado para subdividirse (no solo cuando el capítulo
    entero es una única escena) y, tras aplanar, la numeración queda consecutiva."""
    book_id = "libro-1"
    capitulo = repo.insertar(tablas.CHAPTERS, "id", {
        "book_id": book_id, "sequence_number": 0, "display_title": "I", "chapter_type": "chapter",
        "content_text": "...", "start_offset": 0, "end_offset": 1,
    })

    escena_a = EscenaDetectada(sequence_number=0, title=None, content_text="A", start_offset=0, end_offset=1, detection_method="separator", boundary_confidence=1.0)
    escena_b = EscenaDetectada(sequence_number=1, title=None, content_text="B", start_offset=1, end_offset=2, detection_method="separator", boundary_confidence=1.0)

    monkeypatch.setattr(runner.paso_06_scene_detection, "ejecutar", lambda texto: [escena_a, escena_b])
    monkeypatch.setattr(runner.paso_06b_scene_detection_llm, "debe_subdividir", lambda escena: escena is escena_b)
    monkeypatch.setattr(runner.paso_06b_scene_detection_llm, "dividir_con_llm", lambda escena: [
        EscenaDetectada(sequence_number=0, title=None, content_text="B1", start_offset=1, end_offset=2, detection_method="llm", boundary_confidence=1.0),
        EscenaDetectada(sequence_number=0, title=None, content_text="B2", start_offset=2, end_offset=3, detection_method="llm", boundary_confidence=1.0),
    ])

    escenas = runner._detectar_y_persistir_escenas(repo, book_id, capitulo)

    assert [e["content_text"] for e in escenas] == ["A", "B1", "B2"]
    assert [e["sequence_number"] for e in escenas] == [0, 1, 2]
