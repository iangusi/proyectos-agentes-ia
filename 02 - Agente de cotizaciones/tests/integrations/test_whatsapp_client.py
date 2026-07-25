import httpx
import pytest

import config
from integrations import whatsapp_client
from integrations.errores import ErrorWhatsApp


class _RespuestaFalsa:
    def __init__(self, json_data, status_code=200):
        self._json_data = json_data
        self.status_code = status_code
        self.text = str(json_data)

    def raise_for_status(self):
        if self.status_code >= 400:
            raise httpx.HTTPStatusError("error", request=None, response=self)

    def json(self):
        return self._json_data


def _configurar_credenciales(monkeypatch):
    monkeypatch.setattr(config, "WHATSAPP_TOKEN", "token-falso")
    monkeypatch.setattr(config, "WHATSAPP_PHONE_NUMBER_ID", "123456")


def test_sin_credenciales_lanza_error_sin_llamar_red(monkeypatch):
    monkeypatch.setattr(config, "WHATSAPP_TOKEN", "")
    monkeypatch.setattr(config, "WHATSAPP_PHONE_NUMBER_ID", "")
    with pytest.raises(ErrorWhatsApp):
        whatsapp_client.enviar_mensaje("5215500000000", "hola")


def test_enviar_mensaje_exitoso(monkeypatch):
    _configurar_credenciales(monkeypatch)
    monkeypatch.setattr(httpx, "post", lambda *a, **k: _RespuestaFalsa({"messages": [{"id": "wamid.1"}]}))
    resultado = whatsapp_client.enviar_mensaje("5215500000000", "hola")
    assert resultado["messages"][0]["id"] == "wamid.1"


def test_enviar_documento_exitoso(monkeypatch, tmp_path):
    """enviar_documento sube el archivo local en dos pasos (media -> mensaje), sin ningún link."""
    _configurar_credenciales(monkeypatch)
    archivo = tmp_path / "cot.pdf"
    archivo.write_bytes(b"%PDF-1.4 contenido de prueba")
    llamadas = []

    def _post_falso(url, **kwargs):
        llamadas.append(url)
        if url.endswith("/media"):
            assert "files" in kwargs
            return _RespuestaFalsa({"id": "media-123"})
        assert kwargs["json"]["document"] == {"id": "media-123", "filename": "cotizacion.pdf"}
        return _RespuestaFalsa({"messages": [{"id": "wamid.2"}]})

    monkeypatch.setattr(httpx, "post", _post_falso)
    resultado = whatsapp_client.enviar_documento("5215500000000", archivo, "cotizacion.pdf")

    assert resultado["messages"][0]["id"] == "wamid.2"
    assert len(llamadas) == 2


def test_enviar_documento_falla_en_subida_de_media(monkeypatch, tmp_path):
    _configurar_credenciales(monkeypatch)
    archivo = tmp_path / "cot.pdf"
    archivo.write_bytes(b"%PDF-1.4 contenido de prueba")
    monkeypatch.setattr(httpx, "post", lambda *a, **k: _RespuestaFalsa({}, status_code=401))

    with pytest.raises(ErrorWhatsApp):
        whatsapp_client.enviar_documento("5215500000000", archivo, "cotizacion.pdf")


def test_http_error_lanza_error_whatsapp(monkeypatch):
    _configurar_credenciales(monkeypatch)
    monkeypatch.setattr(httpx, "post", lambda *a, **k: _RespuestaFalsa({}, status_code=401))
    with pytest.raises(ErrorWhatsApp):
        whatsapp_client.enviar_mensaje("5215500000000", "hola")


def test_timeout_lanza_error_whatsapp(monkeypatch):
    _configurar_credenciales(monkeypatch)

    def _timeout(*a, **k):
        raise httpx.TimeoutException("timeout")

    monkeypatch.setattr(httpx, "post", _timeout)
    with pytest.raises(ErrorWhatsApp):
        whatsapp_client.enviar_mensaje("5215500000000", "hola")


def test_enviar_mensaje_quita_el_1_extra_de_numeros_mexicanos(monkeypatch):
    _configurar_credenciales(monkeypatch)
    payloads_capturados = []

    def _post_falso(url, json, headers, timeout):
        payloads_capturados.append(json)
        return _RespuestaFalsa({"messages": [{"id": "wamid.1"}]})

    monkeypatch.setattr(httpx, "post", _post_falso)
    whatsapp_client.enviar_mensaje("5215544835607", "hola")
    assert payloads_capturados[0]["to"] == "525544835607"


def test_enviar_mensaje_no_altera_numeros_que_no_matchean_el_patron(monkeypatch):
    _configurar_credenciales(monkeypatch)
    payloads_capturados = []

    def _post_falso(url, json, headers, timeout):
        payloads_capturados.append(json)
        return _RespuestaFalsa({"messages": [{"id": "wamid.1"}]})

    monkeypatch.setattr(httpx, "post", _post_falso)
    whatsapp_client.enviar_mensaje("14155552671", "hola")
    assert payloads_capturados[0]["to"] == "14155552671"
