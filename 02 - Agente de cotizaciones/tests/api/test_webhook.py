import pytest
from fastapi.testclient import TestClient

import config
import storage
from api.main import app
from integrations.errores import ErrorWhatsApp
from tests.conftest import respuesta_final

client = TestClient(app)


@pytest.fixture(autouse=True)
def _repo_de_pruebas(repo):
    storage.establecer_repositorio(repo)
    yield
    storage.establecer_repositorio(None)


def _payload_texto(telefono: str, texto: str) -> dict:
    return {
        "object": "whatsapp_business_account",
        "entry": [{"changes": [{"field": "messages", "value": {"messages": [
            {"from": telefono, "type": "text", "text": {"body": texto}}
        ]}}]}],
    }


def test_get_verify_con_token_correcto_devuelve_challenge(monkeypatch):
    monkeypatch.setattr(config, "WHATSAPP_VERIFY_TOKEN", "mi-token-secreto")
    resp = client.get("/webhook", params={"hub.mode": "subscribe", "hub.verify_token": "mi-token-secreto", "hub.challenge": "12345"})
    assert resp.status_code == 200
    assert resp.text == "12345"


def test_get_verify_con_token_incorrecto_devuelve_403(monkeypatch):
    monkeypatch.setattr(config, "WHATSAPP_VERIFY_TOKEN", "mi-token-secreto")
    resp = client.get("/webhook", params={"hub.mode": "subscribe", "hub.verify_token": "otro-token", "hub.challenge": "12345"})
    assert resp.status_code == 403


def test_post_payload_malformado_no_crashea():
    resp = client.post("/webhook", content=b"esto no es json en absoluto", headers={"Content-Type": "application/json"})
    assert resp.status_code == 200


def test_post_sin_mensajes_responde_ok(monkeypatch):
    resp = client.post("/webhook", json={"entry": []})
    assert resp.status_code == 200
    assert resp.json() == {"status": "ok"}


def test_post_mensaje_valido_invoca_orquestador_y_envia_respuesta(mock_gemini, monkeypatch):
    mock_gemini.programar(respuesta_final("int-1", "¡Hola! ¿En qué puedo ayudarte?"))
    enviados = []
    monkeypatch.setattr("api.webhook.whatsapp_client.enviar_mensaje", lambda tel, texto: enviados.append((tel, texto)))

    resp = client.post("/webhook", json=_payload_texto("5215500000300", "hola"))

    assert resp.status_code == 200
    assert resp.json() == {"status": "ok"}
    assert enviados == [("5215500000300", "¡Hola! ¿En qué puedo ayudarte?")]


def test_post_fallo_al_enviar_whatsapp_no_produce_500(mock_gemini, monkeypatch):
    mock_gemini.programar(respuesta_final("int-1", "hola"))

    def _falla(tel, texto):
        raise ErrorWhatsApp("fallo de red")

    monkeypatch.setattr("api.webhook.whatsapp_client.enviar_mensaje", _falla)

    resp = client.post("/webhook", json=_payload_texto("5215500000301", "hola"))

    assert resp.status_code == 200


def test_post_error_inesperado_procesando_no_produce_500(monkeypatch):
    def _explota(*args, **kwargs):
        raise RuntimeError("fallo interno inesperado")

    monkeypatch.setattr("api.webhook.orchestrator.procesar_mensaje_entrante", _explota)

    resp = client.post("/webhook", json=_payload_texto("5215500000302", "hola"))

    assert resp.status_code == 200
    assert resp.json() == {"status": "ok"}
