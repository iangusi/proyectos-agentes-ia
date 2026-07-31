"""Botón "Reintentar": el pipeline puede fallar a mitad de camino y reanudarse sin reprocesar lo
ya persistido ni repetir llamadas LLM ya hechas (chunks/escenas/síntesis de capítulo)."""
import config
from domain import tablas
from integrations import gemini_client
from integrations.errores import ErrorGemini
from llm.schemas_extraccion import AnalisisEscena, AnalisisLimitesEscena, PersonajeMencionado
from llm.schemas_sintesis import SintesisCapitulo
from pipeline import runner

_TEXTO_LIBRO = """Capítulo I

Elena caminaba por la playa mirando el horizonte, donde el barco de Ismael apareció esa mañana.

Capítulo II

Doña Casilda recordó la tormenta de hace diez años, cuando el padre de Elena desapareció en el mar.
"""


class _ContadorLlamadas:
    def __init__(self, fallar_en_analisis_numero: int | None = None):
        self.fallar_en_analisis_numero = fallar_en_analisis_numero
        self.llamadas_analisis = 0
        self.llamadas_sintesis = 0

    def generar_structured(self, prompt, schema, **opciones):
        if schema is AnalisisEscena:
            self.llamadas_analisis += 1
            if self.llamadas_analisis == self.fallar_en_analisis_numero:
                raise ErrorGemini("fallo simulado de Gemini")
            return AnalisisEscena(
                resumen_escena=f"resumen de la escena {self.llamadas_analisis}",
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
            self.llamadas_sintesis += 1
            return SintesisCapitulo(resumen_breve="resumen breve", resumen_extenso="resumen extenso", resumen_acumulado_historia="acumulado")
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


def test_reintentar_reanuda_sin_reprocesar_lo_ya_hecho(tmp_path, monkeypatch, repo, vector_repo):
    monkeypatch.setattr(config, "LIBROS_SUBIDOS_DIR", tmp_path)
    monkeypatch.setattr(gemini_client, "generar_embedding", lambda texto, task_type="RETRIEVAL_DOCUMENT": [0.1, 0.2])

    book_id = _crear_libro(repo)
    # el archivo real vive donde libros_service.registrar_libro_nuevo lo hubiera copiado
    ruta_real = tmp_path / book_id / "source" / "faro.txt"
    ruta_real.parent.mkdir(parents=True)
    ruta_real.write_text(_TEXTO_LIBRO, encoding="utf-8")

    # Falla en la 2a llamada de análisis narrativo: la única escena del capítulo II (la del
    # capítulo I, primera llamada, se completa con éxito).
    contador_fallido = _ContadorLlamadas(fallar_en_analisis_numero=2)
    monkeypatch.setattr(gemini_client, "generar_structured", contador_fallido.generar_structured)

    try:
        runner.procesar_libro_nuevo(repo, vector_repo, book_id, ruta_real)
        assert False, "debía propagar el fallo simulado"
    except ErrorGemini:
        pass

    libro = repo.obtener_por_id(tablas.BOOKS, "id", book_id)
    assert libro["processing_status"] == "error"
    assert libro.get("pending_operation") in ("", None)  # el paso 5 ya había completado

    capitulos = sorted(repo.listar(tablas.CHAPTERS, book_id=book_id), key=lambda c: c["sequence_number"])
    assert len(capitulos) == 2
    capitulo_1_id, capitulo_2_id = capitulos[0]["id"], capitulos[1]["id"]

    escenas_cap1_antes = repo.listar(tablas.SCENES, chapter_id=capitulo_1_id)
    escenas_cap2_antes = repo.listar(tablas.SCENES, chapter_id=capitulo_2_id)
    assert len(escenas_cap1_antes) == 1
    assert len(escenas_cap2_antes) == 1  # persistidas (paso 6/7 corre antes del análisis)
    chunks_cap2_antes = repo.listar(tablas.CHUNKS, scene_id=escenas_cap2_antes[0]["id"])
    assert len(chunks_cap2_antes) >= 1  # persistidos antes de que fallara el análisis

    assert len(repo.listar(tablas.CHAPTER_SUMMARIES, chapter_id=capitulo_1_id)) == 1  # cap. I sí sintetizado
    assert len(repo.listar(tablas.CHAPTER_SUMMARIES, chapter_id=capitulo_2_id)) == 0  # cap. II no llegó
    assert contador_fallido.llamadas_sintesis == 1

    # "Arreglamos" el fallo y reintentamos.
    contador_arreglado = _ContadorLlamadas()
    monkeypatch.setattr(gemini_client, "generar_structured", contador_arreglado.generar_structured)

    runner.reintentar_procesamiento(repo, vector_repo, book_id)

    libro_final = repo.obtener_por_id(tablas.BOOKS, "id", book_id)
    assert libro_final["processing_status"] == "ready"

    # Sin duplicados: mismos capítulos/escenas/chunks que antes del fallo.
    capitulos_finales = repo.listar(tablas.CHAPTERS, book_id=book_id)
    assert len(capitulos_finales) == 2
    escenas_cap1_despues = repo.listar(tablas.SCENES, chapter_id=capitulo_1_id)
    escenas_cap2_despues = repo.listar(tablas.SCENES, chapter_id=capitulo_2_id)
    assert [e["id"] for e in escenas_cap1_despues] == [e["id"] for e in escenas_cap1_antes]
    assert [e["id"] for e in escenas_cap2_despues] == [e["id"] for e in escenas_cap2_antes]
    chunks_cap2_despues = repo.listar(tablas.CHUNKS, scene_id=escenas_cap2_antes[0]["id"])
    assert {c["id"] for c in chunks_cap2_despues} == {c["id"] for c in chunks_cap2_antes}

    # La escena del capítulo I (ya completada antes del fallo) NO se reanaliza.
    assert contador_arreglado.llamadas_analisis == 1  # solo la escena del capítulo II, pendiente
    # El capítulo I (ya sintetizado antes del fallo) NO se vuelve a sintetizar.
    assert contador_arreglado.llamadas_sintesis == 1  # solo el capítulo II, pendiente
    assert len(repo.listar(tablas.CHAPTER_SUMMARIES, chapter_id=capitulo_2_id)) == 1

    personajes = repo.listar(tablas.CHARACTERS, book_id=book_id)
    assert len(personajes) == 1  # el mismo personaje detectado en ambas escenas, sin duplicar


def test_reintentar_libro_sin_ningun_capitulo_persistido_repite_desde_el_principio(tmp_path, monkeypatch, repo, vector_repo):
    """Si el fallo ocurrió ANTES de que el paso de persistencia de capítulos completara (p. ej.
    durante la extracción de texto), no hay nada que reanudar a nivel de escena: reintentar debe
    volver a invocar procesar_libro_nuevo desde el archivo original."""
    monkeypatch.setattr(config, "LIBROS_SUBIDOS_DIR", tmp_path)
    monkeypatch.setattr(gemini_client, "generar_embedding", lambda texto, task_type="RETRIEVAL_DOCUMENT": [0.1, 0.2])
    monkeypatch.setattr(gemini_client, "generar_structured", _ContadorLlamadas().generar_structured)

    book_id = _crear_libro(repo)
    ruta_real = tmp_path / book_id / "source" / "faro.txt"
    ruta_real.parent.mkdir(parents=True)
    ruta_real.write_text(_TEXTO_LIBRO, encoding="utf-8")

    # Simulamos un fallo temprano (antes de paso 5): el archivo de origen aún no existía cuando
    # se llamó por primera vez, o hubo un simple problema de E/S — el efecto observable es el
    # mismo: pending_operation queda en 'initial' y no hay capítulos persistidos.
    repo.actualizar(tablas.BOOKS, "id", book_id, {
        "processing_status": "error",
        "pending_operation": "initial",
        "pending_source_path": "faro.txt",
    })

    runner.reintentar_procesamiento(repo, vector_repo, book_id)

    libro_final = repo.obtener_por_id(tablas.BOOKS, "id", book_id)
    assert libro_final["processing_status"] == "ready"
    assert len(repo.listar(tablas.CHAPTERS, book_id=book_id)) == 2


def test_reintentar_agregar_capitulo_sin_capitulo_nuevo_persistido_repite_agregar_capitulo(tmp_path, monkeypatch, repo, vector_repo):
    """Mismo caso que el anterior pero para agregar_capitulo: si su propio paso de persistencia de
    capítulos nunca completó, reintentar debe volver a invocar agregar_capitulo con el mismo
    archivo, no procesar_libro_nuevo."""
    monkeypatch.setattr(config, "LIBROS_SUBIDOS_DIR", tmp_path)
    monkeypatch.setattr(gemini_client, "generar_embedding", lambda texto, task_type="RETRIEVAL_DOCUMENT": [0.1, 0.2])
    monkeypatch.setattr(gemini_client, "generar_structured", _ContadorLlamadas().generar_structured)

    book_id = _crear_libro(repo)
    ruta_original = tmp_path / book_id / "source" / "faro.txt"
    ruta_original.parent.mkdir(parents=True)
    ruta_original.write_text("Capítulo I\n\nElena caminaba por la playa mirando el horizonte.\n", encoding="utf-8")
    runner.procesar_libro_nuevo(repo, vector_repo, book_id, ruta_original)
    assert repo.obtener_por_id(tablas.BOOKS, "id", book_id)["processing_status"] == "ready"

    ruta_capitulo_nuevo = tmp_path / book_id / "capitulos_nuevos" / "capitulo2.txt"
    ruta_capitulo_nuevo.parent.mkdir(parents=True)
    ruta_capitulo_nuevo.write_text("Capítulo II\n\nDoña Casilda recordó la tormenta de hace diez años.\n", encoding="utf-8")

    repo.actualizar(tablas.BOOKS, "id", book_id, {
        "processing_status": "error",
        "pending_operation": "add_chapter",
        "pending_source_path": "capitulo2.txt",
    })

    runner.reintentar_procesamiento(repo, vector_repo, book_id)

    libro_final = repo.obtener_por_id(tablas.BOOKS, "id", book_id)
    assert libro_final["processing_status"] == "ready"
    assert len(repo.listar(tablas.CHAPTERS, book_id=book_id)) == 2
