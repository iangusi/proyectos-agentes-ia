import httpx
import pytest

import config
from integrations import maps_client
from integrations.errores import ErrorMaps


class _RespuestaFalsa:
    def __init__(self, json_data, status_code=200):
        self._json_data = json_data
        self.status_code = status_code

    def raise_for_status(self):
        if self.status_code >= 400:
            raise httpx.HTTPStatusError("error", request=None, response=self)

    def json(self):
        return self._json_data


def test_sin_api_key_lanza_error_sin_llamar_red(monkeypatch):
    monkeypatch.setattr(config, "GOOGLE_MAPS_API_KEY", "")
    with pytest.raises(ErrorMaps):
        maps_client.calcular_distancia_tiempo("Origen", "Destino")


def test_respuesta_exitosa_calcula_km_y_minutos(monkeypatch):
    monkeypatch.setattr(config, "GOOGLE_MAPS_API_KEY", "fake-key")
    datos = {"routes": [{"distanceMeters": 7500, "duration": "900s"}]}
    monkeypatch.setattr(httpx, "post", lambda *a, **k: _RespuestaFalsa(datos))

    resultado = maps_client.calcular_distancia_tiempo("Tienda", "Casa del cliente")

    assert resultado["distancia_km"] == 7.5
    assert resultado["duracion_min"] == 15.0


def test_timeout_lanza_error_maps(monkeypatch):
    monkeypatch.setattr(config, "GOOGLE_MAPS_API_KEY", "fake-key")

    def _timeout(*a, **k):
        raise httpx.TimeoutException("timeout")

    monkeypatch.setattr(httpx, "post", _timeout)
    with pytest.raises(ErrorMaps):
        maps_client.calcular_distancia_tiempo("Tienda", "Casa del cliente")


def test_http_error_lanza_error_maps(monkeypatch):
    monkeypatch.setattr(config, "GOOGLE_MAPS_API_KEY", "fake-key")
    monkeypatch.setattr(httpx, "post", lambda *a, **k: _RespuestaFalsa({}, status_code=500))
    with pytest.raises(ErrorMaps):
        maps_client.calcular_distancia_tiempo("Tienda", "Casa del cliente")


def test_sin_rutas_en_la_respuesta_lanza_error_maps(monkeypatch):
    monkeypatch.setattr(config, "GOOGLE_MAPS_API_KEY", "fake-key")
    monkeypatch.setattr(httpx, "post", lambda *a, **k: _RespuestaFalsa({"routes": []}))
    with pytest.raises(ErrorMaps):
        maps_client.calcular_distancia_tiempo("Tienda", "Casa del cliente")
