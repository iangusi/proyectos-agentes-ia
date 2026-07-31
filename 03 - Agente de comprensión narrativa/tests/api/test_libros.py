import config
from integrations import gemini_client
from integrations.errores import ErrorGemini
from llm.schemas_extraccion import AnalisisEscena, AnalisisLimitesEscena
from llm.schemas_sintesis import SintesisCapitulo

_TEXTO_VALIDO = "Elena caminaba por la playa mirando el horizonte. " * 20


def _fake_generar_structured(prompt, schema, **opciones):
    if schema is AnalisisEscena:
        return AnalisisEscena(resumen_escena="resumen de prueba")
    if schema is AnalisisLimitesEscena:
        return AnalisisLimitesEscena(limites=[])
    if schema is SintesisCapitulo:
        return SintesisCapitulo(
            resumen_breve="Un par de frases sobre el capítulo.",
            resumen_extenso="El capítulo contado en prosa.",
            resumen_acumulado_historia="Lo que ha pasado hasta ahora.",
        )
    raise AssertionError(f"schema inesperado: {schema}")


def _mockear_gemini(monkeypatch):
    monkeypatch.setattr(gemini_client, "generar_embedding", lambda texto, task_type="RETRIEVAL_DOCUMENT": [0.1, 0.2])
    monkeypatch.setattr(gemini_client, "generar_structured", _fake_generar_structured)


def test_subir_libro_valido_devuelve_202_y_termina_ready(client, tmp_path, monkeypatch):
    monkeypatch.setattr(config, "LIBROS_SUBIDOS_DIR", tmp_path)
    _mockear_gemini(monkeypatch)

    respuesta = client.post(
        "/libros",
        files={"archivo": ("faro.txt", _TEXTO_VALIDO.encode("utf-8"), "text/plain")},
        data={"title": "El Faro de Dos Mareas"},
    )
    assert respuesta.status_code == 202
    book_id = respuesta.json()["book_id"]

    detalle = client.get(f"/libros/{book_id}")
    assert detalle.status_code == 200
    assert detalle.json()["processing_status"] == "ready"


def test_subir_libro_invalido_devuelve_400(client, tmp_path, monkeypatch):
    monkeypatch.setattr(config, "LIBROS_SUBIDOS_DIR", tmp_path)
    respuesta = client.post(
        "/libros", files={"archivo": ("corto.txt", b"hola", "text/plain")}, data={"title": "X"},
    )
    assert respuesta.status_code == 400


def test_subir_libro_duplicado_devuelve_409(client, tmp_path, monkeypatch):
    monkeypatch.setattr(config, "LIBROS_SUBIDOS_DIR", tmp_path)
    _mockear_gemini(monkeypatch)
    archivo = {"archivo": ("faro.txt", _TEXTO_VALIDO.encode("utf-8"), "text/plain")}
    client.post("/libros", files=archivo, data={"title": "El Faro"})

    respuesta = client.post("/libros", files=archivo, data={"title": "El Faro otra vez"})
    assert respuesta.status_code == 409


def test_listar_libros(client, tmp_path, monkeypatch):
    monkeypatch.setattr(config, "LIBROS_SUBIDOS_DIR", tmp_path)
    _mockear_gemini(monkeypatch)
    client.post("/libros", files={"archivo": ("faro.txt", _TEXTO_VALIDO.encode("utf-8"), "text/plain")}, data={"title": "El Faro"})

    respuesta = client.get("/libros")
    assert respuesta.status_code == 200
    assert len(respuesta.json()) == 1


def test_obtener_libro_inexistente_404(client):
    assert client.get("/libros/no-existe").status_code == 404


def test_obtener_procesamiento_devuelve_pasos(client, tmp_path, monkeypatch):
    monkeypatch.setattr(config, "LIBROS_SUBIDOS_DIR", tmp_path)
    _mockear_gemini(monkeypatch)
    respuesta = client.post("/libros", files={"archivo": ("faro.txt", _TEXTO_VALIDO.encode("utf-8"), "text/plain")}, data={"title": "El Faro"})
    book_id = respuesta.json()["book_id"]

    pasos = client.get(f"/libros/{book_id}/procesamiento")
    assert pasos.status_code == 200
    assert len(pasos.json()) > 0
    assert all(p["status"] == "completed" for p in pasos.json())


def test_agregar_capitulo_libro_inexistente_404(client, tmp_path):
    respuesta = client.post(
        "/libros/no-existe/capitulos",
        files={"archivo": ("capitulo.txt", b"Capitulo nuevo. " * 20, "text/plain")},
    )
    assert respuesta.status_code == 404


def test_reintentar_libro_inexistente_404(client):
    assert client.post("/libros/no-existe/reintentar").status_code == 404


def test_reintentar_libro_que_no_esta_en_error_409(client, tmp_path, monkeypatch):
    monkeypatch.setattr(config, "LIBROS_SUBIDOS_DIR", tmp_path)
    _mockear_gemini(monkeypatch)
    respuesta = client.post("/libros", files={"archivo": ("faro.txt", _TEXTO_VALIDO.encode("utf-8"), "text/plain")}, data={"title": "El Faro"})
    book_id = respuesta.json()["book_id"]

    assert client.post(f"/libros/{book_id}/reintentar").status_code == 409


def test_reintentar_libro_en_error_202_y_termina_ready(client, tmp_path, monkeypatch):
    """El fallo inicial se provoca con una llamada directa al runner (no vía HTTP): un
    BackgroundTask que lanza una excepción a través de TestClient produce un error de framework
    ajeno a lo que este test quiere probar ("response already started"), no una falla real de la
    petición. El reintento sí se ejercita por HTTP de punta a punta."""
    import storage
    from pipeline import runner
    from services import libros_service

    monkeypatch.setattr(config, "LIBROS_SUBIDOS_DIR", tmp_path)

    def _generar_embedding_falla(texto, task_type="RETRIEVAL_DOCUMENT"):
        raise ErrorGemini("fallo simulado")

    monkeypatch.setattr(gemini_client, "generar_embedding", _generar_embedding_falla)

    repo = storage.obtener_repositorio()
    vector_repo = storage.obtener_repositorio_vectorial()
    origen = tmp_path / "origen.txt"
    origen.write_text(_TEXTO_VALIDO, encoding="utf-8")
    resultado = libros_service.registrar_libro_nuevo(repo, origen, "faro.txt", {"title": "El Faro"})
    book_id = resultado["book"]["id"]

    try:
        runner.procesar_libro_nuevo(repo, vector_repo, book_id, resultado["ruta_archivo"])
        assert False, "debía propagar el fallo simulado"
    except ErrorGemini:
        pass
    assert client.get(f"/libros/{book_id}").json()["processing_status"] == "error"

    _mockear_gemini(monkeypatch)  # "arreglamos" el fallo
    respuesta_reintento = client.post(f"/libros/{book_id}/reintentar")
    assert respuesta_reintento.status_code == 202
    assert respuesta_reintento.json()["processing_status"] == "processing"

    assert client.get(f"/libros/{book_id}").json()["processing_status"] == "ready"


def test_eliminar_libro_inexistente_404(client):
    assert client.delete("/libros/no-existe").status_code == 404


def test_eliminar_libro_en_procesamiento_409(client, tmp_path, monkeypatch):
    import storage
    from domain import tablas

    monkeypatch.setattr(config, "LIBROS_SUBIDOS_DIR", tmp_path)
    _mockear_gemini(monkeypatch)
    respuesta = client.post("/libros", files={"archivo": ("faro.txt", _TEXTO_VALIDO.encode("utf-8"), "text/plain")}, data={"title": "El Faro"})
    book_id = respuesta.json()["book_id"]
    assert client.get(f"/libros/{book_id}").json()["processing_status"] == "ready"
    # forzamos un estado no-borrable para probar el guard, sin depender de que el pipeline
    # de verdad quede "en curso" en un test síncrono
    storage.obtener_repositorio().actualizar(tablas.BOOKS, "id", book_id, {"processing_status": "processing"})

    assert client.delete(f"/libros/{book_id}").status_code == 409


def test_eliminar_libro_ready_204_y_desaparece(client, tmp_path, monkeypatch):
    monkeypatch.setattr(config, "LIBROS_SUBIDOS_DIR", tmp_path)
    _mockear_gemini(monkeypatch)
    respuesta = client.post("/libros", files={"archivo": ("faro.txt", _TEXTO_VALIDO.encode("utf-8"), "text/plain")}, data={"title": "El Faro"})
    book_id = respuesta.json()["book_id"]
    assert client.get(f"/libros/{book_id}").json()["processing_status"] == "ready"

    assert client.delete(f"/libros/{book_id}").status_code == 204
    assert client.get(f"/libros/{book_id}").status_code == 404
