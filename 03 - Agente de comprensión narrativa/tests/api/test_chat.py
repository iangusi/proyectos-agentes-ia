from domain import tablas
from integrations import gemini_client
from integrations.errores import ErrorGemini
from llm.schemas_chat import AnalisisConsulta, RespuestaChat


def test_chat_devuelve_respuesta_estructurada(client, repo, vector_repo, monkeypatch):
    book_id = "libro-1"
    repo.insertar(tablas.BOOKS, "id", {"id": book_id, "title": "X", "source_filename": "x.txt", "source_mime_type": "text/plain", "source_file_size": 1, "source_hash": "h", "source_storage_path": "x"})

    def _fake_generar_structured(prompt, schema, **opciones):
        if schema is AnalisisConsulta:
            return AnalisisConsulta(intent="open_question", entities=[])
        return RespuestaChat(respuesta="No hay suficiente información todavía.", es_interpretacion=False, citas=[])

    monkeypatch.setattr(gemini_client, "generar_structured", _fake_generar_structured)
    monkeypatch.setattr(gemini_client, "generar_embedding", lambda texto, task_type="RETRIEVAL_DOCUMENT": [0.1, 0.2])

    respuesta = client.post(f"/libros/{book_id}/chat", json={"pregunta": "¿Qué ha pasado?"})
    assert respuesta.status_code == 200
    cuerpo = respuesta.json()
    assert cuerpo["respuesta"] == "No hay suficiente información todavía."
    assert cuerpo["es_interpretacion"] is False
    assert cuerpo["citas"] == []


def test_chat_devuelve_503_cuando_gemini_falla_transitoriamente(client, repo, vector_repo, monkeypatch):
    book_id = "libro-1"
    repo.insertar(tablas.BOOKS, "id", {"id": book_id, "title": "X", "source_filename": "x.txt", "source_mime_type": "text/plain", "source_file_size": 1, "source_hash": "h", "source_storage_path": "x"})

    def _generar_structured_falla(prompt, schema, **opciones):
        raise ErrorGemini("503 UNAVAILABLE: alta demanda")

    monkeypatch.setattr(gemini_client, "generar_structured", _generar_structured_falla)

    respuesta = client.post(f"/libros/{book_id}/chat", json={"pregunta": "¿Qué ha pasado?"})

    assert respuesta.status_code == 503
    cuerpo = respuesta.json()
    assert cuerpo["error"] == "servicio_no_disponible"
    assert "alta demanda" in cuerpo["detail"]
