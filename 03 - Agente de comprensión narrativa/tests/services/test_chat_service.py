import pytest

import config
from domain import tablas
from integrations import gemini_client
from llm.schemas_chat import AnalisisConsulta, RespuestaChat
from services import chat_service
from storage.vector_base_repo import PuntoVectorial


class _RegistradorLLM:
    """Captura cada llamada (prompt, schema) y devuelve una respuesta programable por schema."""

    def __init__(self, analisis: AnalisisConsulta, respuesta: RespuestaChat):
        self.analisis = analisis
        self.respuesta = respuesta
        self.llamadas: list[tuple[str, type]] = []
        self.opciones: list[dict] = []

    def __call__(self, prompt: str, schema, **opciones):
        self.llamadas.append((prompt, schema))
        self.opciones.append(opciones)
        if schema is AnalisisConsulta:
            return self.analisis
        if schema is RespuestaChat:
            return self.respuesta
        raise AssertionError(f"schema inesperado: {schema}")


def _preparar_personaje_con_evento(repo, book_id="libro-1"):
    cap = repo.insertar(tablas.CHAPTERS, "id", {"book_id": book_id, "sequence_number": 1, "display_title": "Cap 1", "chapter_type": "chapter", "content_text": "x", "start_offset": 0, "end_offset": 1})
    elena = repo.insertar(tablas.CHARACTERS, "id", {"book_id": book_id, "canonical_name": "Elena Duarte"})
    repo.insertar(tablas.ENTITY_ALIASES, "id", {"book_id": book_id, "entity_type": "character", "entity_id": elena["id"], "alias": "Elena Duarte", "is_canonical": True})
    ismael = repo.insertar(tablas.CHARACTERS, "id", {"book_id": book_id, "canonical_name": "Ismael Roca"})
    evento = repo.insertar(tablas.EVENTS, "id", {"book_id": book_id, "chapter_id": cap["id"], "title": "Elena conoce a Ismael", "evidence_text": "ev", "importance": 3, "time_relation_type": "desconocido", "orden_narrativo": 1})
    repo.insertar(tablas.EVENT_PARTICIPANTS, "id", {"event_id": evento["id"], "character_id": elena["id"], "role": "protagonista"})
    repo.insertar(tablas.RELATIONSHIPS, "id", {"book_id": book_id, "source_character_id": elena["id"], "target_character_id": ismael["id"], "relationship_type": "conoce", "valid_from_chapter": 1})
    return book_id, elena, ismael


def test_intent_motivacion_personaje_usa_eventos_pero_no_relaciones(monkeypatch, repo, vector_repo):
    book_id, elena, _ = _preparar_personaje_con_evento(repo)
    registrador = _RegistradorLLM(
        analisis=AnalisisConsulta(intent="character_motivation", entities=["Elena Duarte"]),
        respuesta=RespuestaChat(respuesta="porque sí", es_interpretacion=True),
    )
    monkeypatch.setattr(gemini_client, "generar_structured", registrador)
    monkeypatch.setattr(gemini_client, "generar_embedding", lambda texto, task_type="RETRIEVAL_DOCUMENT": [0.1, 0.2])

    chat_service.responder(repo, vector_repo, book_id, "¿Por qué Elena confía en Ismael?", ultimo_capitulo_permitido=1)

    prompt_respuesta = next(p for p, s in registrador.llamadas if s is RespuestaChat)
    assert "Eventos relevantes" in prompt_respuesta
    assert "Relaciones relevantes" not in prompt_respuesta


def test_intent_relationship_query_usa_relaciones_y_tambien_eventos(monkeypatch, repo, vector_repo):
    """Una relación no se explica con su etiqueta ("conoce"), sino con los eventos que la
    formaron. Por eso esta estrategia recupera ambas cosas, a diferencia de la primera versión."""
    book_id, elena, _ = _preparar_personaje_con_evento(repo)
    registrador = _RegistradorLLM(
        analisis=AnalisisConsulta(intent="relationship_query", entities=["Elena Duarte"]),
        respuesta=RespuestaChat(respuesta="se conocen", es_interpretacion=False),
    )
    monkeypatch.setattr(gemini_client, "generar_structured", registrador)
    monkeypatch.setattr(gemini_client, "generar_embedding", lambda texto, task_type="RETRIEVAL_DOCUMENT": [0.1, 0.2])

    chat_service.responder(repo, vector_repo, book_id, "¿Qué relación tiene Elena con Ismael?", ultimo_capitulo_permitido=1)

    prompt_respuesta = next(p for p, s in registrador.llamadas if s is RespuestaChat)
    assert "Relaciones relevantes" in prompt_respuesta
    assert "Eventos relevantes" in prompt_respuesta


def test_intent_abierta_usa_eventos_y_relaciones(monkeypatch, repo, vector_repo):
    book_id, elena, _ = _preparar_personaje_con_evento(repo)
    registrador = _RegistradorLLM(
        analisis=AnalisisConsulta(intent="open_question", entities=["Elena Duarte"]),
        respuesta=RespuestaChat(respuesta="resumen", es_interpretacion=False),
    )
    monkeypatch.setattr(gemini_client, "generar_structured", registrador)
    monkeypatch.setattr(gemini_client, "generar_embedding", lambda texto, task_type="RETRIEVAL_DOCUMENT": [0.1, 0.2])

    chat_service.responder(repo, vector_repo, book_id, "Cuéntame la historia", ultimo_capitulo_permitido=1)

    prompt_respuesta = next(p for p, s in registrador.llamadas if s is RespuestaChat)
    assert "Eventos relevantes" in prompt_respuesta
    assert "Relaciones relevantes" in prompt_respuesta


def test_recuperacion_vectorial_respeta_el_progreso_del_lector(monkeypatch, repo, vector_repo):
    book_id = "libro-1"
    vector_repo.upsert_chunks([
        PuntoVectorial(chunk_id="c1", vector=[1.0, 0.0], payload={"book_id": book_id, "chapter_number": 1, "content_text": "visible", "characters": []}),
        PuntoVectorial(chunk_id="c2", vector=[1.0, 0.0], payload={"book_id": book_id, "chapter_number": 5, "content_text": "spoiler", "characters": []}),
    ])
    registrador = _RegistradorLLM(
        analisis=AnalisisConsulta(intent="open_question", entities=[]),
        respuesta=RespuestaChat(respuesta="resumen", es_interpretacion=False),
    )
    monkeypatch.setattr(gemini_client, "generar_structured", registrador)
    monkeypatch.setattr(gemini_client, "generar_embedding", lambda texto, task_type="RETRIEVAL_DOCUMENT": [1.0, 0.0])

    chat_service.responder(repo, vector_repo, book_id, "¿Qué ha pasado hasta ahora?", ultimo_capitulo_permitido=1)

    prompt_respuesta = next(p for p, s in registrador.llamadas if s is RespuestaChat)
    assert "visible" in prompt_respuesta
    assert "spoiler" not in prompt_respuesta


def test_responder_devuelve_la_instancia_de_respuestachat(monkeypatch, repo, vector_repo):
    book_id = "libro-1"
    registrador = _RegistradorLLM(
        analisis=AnalisisConsulta(intent="open_question", entities=[]),
        respuesta=RespuestaChat(respuesta="texto final", es_interpretacion=False),
    )
    monkeypatch.setattr(gemini_client, "generar_structured", registrador)
    monkeypatch.setattr(gemini_client, "generar_embedding", lambda texto, task_type="RETRIEVAL_DOCUMENT": [0.1, 0.2])

    resultado = chat_service.responder(repo, vector_repo, book_id, "pregunta", ultimo_capitulo_permitido=0)
    assert isinstance(resultado, RespuestaChat)
    assert resultado.respuesta == "texto final"


def _registrar(monkeypatch, intent="open_question", entities=None):
    registrador = _RegistradorLLM(
        analisis=AnalisisConsulta(intent=intent, entities=entities or []),
        respuesta=RespuestaChat(respuesta="r", es_interpretacion=False),
    )
    monkeypatch.setattr(gemini_client, "generar_structured", registrador)
    monkeypatch.setattr(gemini_client, "generar_embedding", lambda texto, task_type="RETRIEVAL_DOCUMENT": [0.1, 0.2])
    return registrador


def test_los_resumenes_de_capitulo_entran_en_el_contexto_sin_pasarse_del_progreso(monkeypatch, repo, vector_repo):
    book_id = "libro-1"
    for seq, resumen in ((1, "Elena sube al faro."), (5, "SE REVELA EL ASESINO")):
        capitulo = repo.insertar(tablas.CHAPTERS, "id", {"book_id": book_id, "sequence_number": seq, "display_title": f"Cap {seq}", "chapter_type": "chapter", "content_text": "x", "start_offset": 0, "end_offset": 1})
        repo.insertar(tablas.CHAPTER_SUMMARIES, "id", {"book_id": book_id, "chapter_id": capitulo["id"], "resumen_extenso": resumen, "resumen_breve": "b"})
    registrador = _registrar(monkeypatch)

    chat_service.responder(repo, vector_repo, book_id, "¿Qué ha pasado?", ultimo_capitulo_permitido=1)

    prompt = next(p for p, s in registrador.llamadas if s is RespuestaChat)
    assert "Elena sube al faro." in prompt
    assert "SE REVELA EL ASESINO" not in prompt


def test_el_historial_llega_al_prompt_pero_no_cuenta_como_contexto_del_libro(monkeypatch, repo, vector_repo):
    """Una conversación previa ayuda a interpretar la pregunta, pero no es material del libro: si
    es lo único que hay, el modelo debe seguir viendo que no tiene con qué responder."""
    registrador = _registrar(monkeypatch)
    historial = [
        {"autor": "usuario", "texto": "¿Quién es Elena?"},
        {"autor": "agente", "texto": "Es la hija del farero."},
    ]

    chat_service.responder(repo, vector_repo, "libro-1", "¿Y por qué hizo eso?", 0, historial)

    prompt = next(p for p, s in registrador.llamadas if s is RespuestaChat)
    assert "¿Quién es Elena?" in prompt
    assert "Es la hija del farero." in prompt
    assert "No se encontró contexto estructurado" in prompt


def test_el_historial_se_recorta_a_los_ultimos_turnos(monkeypatch, repo, vector_repo):
    registrador = _registrar(monkeypatch)
    historial = [{"autor": "usuario", "texto": f"turno {i}"} for i in range(20)]

    chat_service.responder(repo, vector_repo, "libro-1", "última", 0, historial)

    prompt = next(p for p, s in registrador.llamadas if s is RespuestaChat)
    assert "turno 19" in prompt
    assert "turno 0" not in prompt


def test_la_respuesta_se_genera_con_temperatura_y_tope_de_tokens(monkeypatch, repo, vector_repo):
    """Sin estos parámetros el modelo se queda en los defaults del SDK y devuelve el mínimo que
    satisface el schema, que es justo el problema que este servicio intenta evitar."""
    registrador = _registrar(monkeypatch)

    chat_service.responder(repo, vector_repo, "libro-1", "pregunta", 0)

    indice = next(i for i, (_, s) in enumerate(registrador.llamadas) if s is RespuestaChat)
    opciones = registrador.opciones[indice]
    assert opciones["temperature"] == config.TEMPERATURA_CHAT
    assert opciones["max_output_tokens"] == config.MAX_OUTPUT_TOKENS


def test_la_ficha_del_personaje_entra_completa_no_solo_su_descripcion(monkeypatch, repo, vector_repo):
    book_id, elena, _ = _preparar_personaje_con_evento(repo)
    capitulo = repo.listar(tablas.CHAPTERS, book_id=book_id)[0]
    repo.actualizar(tablas.CHARACTERS, "id", elena["id"], {"first_appearance_chapter_id": capitulo["id"]})
    repo.insertar(tablas.CHARACTER_PERSONALITY_SNAPSHOTS, "id", {
        "character_id": elena["id"], "chapter_id": capitulo["id"], "summary": "s", "traits": [],
        "retrato": "La hija del farero desaparecido.", "motivacion": "Saber qué pasó con su padre.",
        "arco": "Deja de esperar y empieza a buscar.", "rol": "Protagonista.",
    })
    registrador = _registrar(monkeypatch, intent="character_motivation", entities=["Elena Duarte"])

    chat_service.responder(repo, vector_repo, book_id, "¿Qué quiere Elena?", ultimo_capitulo_permitido=1)

    prompt = next(p for p, s in registrador.llamadas if s is RespuestaChat)
    assert "La hija del farero desaparecido." in prompt
    assert "Saber qué pasó con su padre." in prompt
    assert "Deja de esperar y empieza a buscar." in prompt
