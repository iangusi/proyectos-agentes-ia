"""Pipeline completo (17 pasos, contando el 14b de síntesis) contra fakes + un Gemini falso."""
import config
from domain import tablas
from integrations import gemini_client
from llm.schemas_extraccion import (
    AnalisisEscena,
    AnalisisLimitesEscena,
    EventoExtraido,
    LugarMencionado,
    ParticipanteEvento,
    PersonajeMencionado,
)
from llm.schemas_sintesis import DossierPersonajeCapitulo, SintesisCapitulo
from pipeline import runner
from storage.vector_base_repo import FiltroBusquedaVectorial

_TEXTO_LIBRO = """Capítulo I

Elena caminaba por la playa mirando el horizonte, donde el barco de Ismael apareció esa mañana.

***

Mateo la esperaba en el muelle, algo preocupado por la llegada del forastero.

Capítulo II

Doña Casilda recordó la tormenta de hace diez años, cuando el padre de Elena desapareció en el mar.
"""


def _fake_generar_structured(prompt, schema, **opciones):
    if schema is AnalisisEscena:
        return AnalisisEscena(
            resumen_escena="Un evento relevante ocurre en la escena.",
            personajes=[
                PersonajeMencionado(
                    nombre_canonico="Elena Duarte", alias_detectado="Elena", tipo_mencion="directa",
                    que_hace_en_la_escena="Camina por la playa y ve llegar el barco.",
                )
            ],
            lugares=[LugarMencionado(nombre_canonico="Punta Salina", alias_detectado="el pueblo")],
            eventos=[
                EventoExtraido(
                    titulo="Algo sucede en Punta Salina",
                    relato=(
                        "El barco aparece en el horizonte y Elena, desde la orilla, lo ve atracar. "
                        "Decide bajar al muelle: es la primera señal de que el forastero ha llegado."
                    ),
                    importancia=2,
                    evidencia_textual="evidencia textual de la escena",
                    lugar_nombre_canonico="Punta Salina",
                    participantes=[ParticipanteEvento(nombre_canonico_personaje="Elena Duarte", rol="protagonista")],
                    tipo_relacion_temporal="desconocido",
                )
            ],
        )
    if schema is AnalisisLimitesEscena:
        return AnalisisLimitesEscena(limites=[])
    if schema is SintesisCapitulo:
        return SintesisCapitulo(
            resumen_breve="Elena ve llegar el barco de Ismael a Punta Salina.",
            resumen_extenso="Elena baja a la playa y ve llegar el barco de Ismael. " * 5,
            dossiers=[
                DossierPersonajeCapitulo(
                    nombre_canonico="Elena Duarte",
                    retrato="Elena Duarte es la hija del farero desaparecido.",
                    estado_actual="En la playa, inquieta.",
                    motivacion="Saber qué le pasó a su padre.",
                    arco_hasta_aqui="Pasa de la espera pasiva a la curiosidad.",
                    rol_en_la_historia="Protagonista: es quien empuja la investigación.",
                )
            ],
            resumen_acumulado_historia="Lo que ha pasado hasta ahora.",
        )
    raise AssertionError(f"schema inesperado: {schema}")


def _crear_libro(repo, book_id="libro-1") -> str:
    fila = repo.insertar(
        tablas.BOOKS, "id",
        {
            "id": book_id, "title": "El Faro de Dos Mareas", "source_filename": "faro.txt",
            "source_mime_type": "text/plain", "source_file_size": len(_TEXTO_LIBRO),
            "source_hash": "hash-de-prueba", "source_storage_path": "faro.txt", "processing_status": "upload",
        },
    )
    return fila["id"]


def test_pipeline_completo_16_pasos(tmp_path, monkeypatch, repo, vector_repo):
    monkeypatch.setattr(config, "LIBROS_SUBIDOS_DIR", tmp_path)
    monkeypatch.setattr(gemini_client, "generar_embedding", lambda texto, task_type="RETRIEVAL_DOCUMENT": [0.1, 0.2, 0.3])
    monkeypatch.setattr(gemini_client, "generar_structured", _fake_generar_structured)

    book_id = _crear_libro(repo)
    ruta_archivo = tmp_path / "origen.txt"
    ruta_archivo.write_text(_TEXTO_LIBRO, encoding="utf-8")

    runner.procesar_libro_nuevo(repo, vector_repo, book_id, ruta_archivo)

    libro = repo.obtener_por_id(tablas.BOOKS, "id", book_id)
    assert libro["processing_status"] == "ready"
    assert libro["processed_at"]

    # 3 escenas (2 en el capítulo I por el separador, 1 en el capítulo II) -> 3 llamadas de análisis
    eventos = repo.listar(tablas.EVENTS, book_id=book_id)
    assert len(eventos) == 3
    assert all(e["orden_narrativo"] for e in eventos)
    assert all(e["parallel_group_id"] for e in eventos)

    personajes = repo.listar(tablas.CHARACTERS, book_id=book_id)
    assert len(personajes) == 1
    assert personajes[0]["canonical_name"] == "Elena Duarte"

    lugares = repo.listar(tablas.LOCATIONS, book_id=book_id)
    assert len(lugares) == 1

    chunks = repo.listar(tablas.CHUNKS)
    assert len(chunks) >= 3
    assert all(c["embedding_status"] == "embedded" for c in chunks)
    assert all(c["qdrant_point_id"] for c in chunks)

    # El payload vectorial quedó enriquecido con la metadata narrativa (paso 14 re-indexa)
    resultados = vector_repo.buscar_similares([0.1, 0.2, 0.3], FiltroBusquedaVectorial(book_id=book_id, chapter_number_max=99), top_k=10)
    assert len(resultados) >= 3
    assert all(r.payload["characters"] == ["Elena Duarte"] for r in resultados)
    assert all(r.payload["location"] == "Punta Salina" for r in resultados)

    nombres_pasos = {p["step_name"] for p in repo.listar(tablas.PROCESSING_STEPS, book_id=book_id)}
    for paso_esperado in (
        "text_extraction", "text_normalization", "chapter_detection", "chapter_persistence",
        "narrative_context_initialization", "scene_detection", "scene_persistence",
        "chunk_generation", "chunk_persistence", "embedding_generation", "vector_persistence",
        "sequential_scene_analysis", "narrative_state_update", "chapter_synthesis",
        "timeline_generation", "graph_generation",
    ):
        assert paso_esperado in nombres_pasos

    assert all(p["status"] == "completed" for p in repo.listar(tablas.PROCESSING_STEPS, book_id=book_id))

    # El paso 14b corre una vez por capítulo (2 capítulos) y deja el material que lee el usuario.
    resumenes = repo.listar(tablas.CHAPTER_SUMMARIES, book_id=book_id)
    assert len(resumenes) == 2
    assert all(r["resumen_extenso"] for r in resumenes)

    # El dossier va al snapshot (personaje, capítulo), que es lo que la ficha filtra por progreso.
    snapshots = repo.listar(tablas.CHARACTER_PERSONALITY_SNAPSHOTS, character_id=personajes[0]["id"])
    assert snapshots and all(s["retrato"] and s["rol"] for s in snapshots)

    # El paso 14 guardó el resumen de cada escena, que es de donde el 14b saca el material.
    escenas = repo.listar(tablas.SCENES)
    assert all(e["resumen"] for e in escenas)
    assert all(e["notas_personajes"] for e in escenas)


def test_spoiler_filtro_vectorial_respeta_chapter_number_max(tmp_path, monkeypatch, repo, vector_repo):
    monkeypatch.setattr(config, "LIBROS_SUBIDOS_DIR", tmp_path)
    monkeypatch.setattr(gemini_client, "generar_embedding", lambda texto, task_type="RETRIEVAL_DOCUMENT": [0.1, 0.2, 0.3])
    monkeypatch.setattr(gemini_client, "generar_structured", _fake_generar_structured)

    book_id = _crear_libro(repo)
    ruta_archivo = tmp_path / "origen.txt"
    ruta_archivo.write_text(_TEXTO_LIBRO, encoding="utf-8")
    runner.procesar_libro_nuevo(repo, vector_repo, book_id, ruta_archivo)

    solo_capitulo_0 = vector_repo.buscar_similares([0.1, 0.2, 0.3], FiltroBusquedaVectorial(book_id=book_id, chapter_number_max=0), top_k=10)
    todos = vector_repo.buscar_similares([0.1, 0.2, 0.3], FiltroBusquedaVectorial(book_id=book_id, chapter_number_max=99), top_k=10)
    assert len(solo_capitulo_0) < len(todos)
    assert all(r.payload["chapter_number"] == 0 for r in solo_capitulo_0)
