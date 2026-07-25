import pytest

from domain import tablas
from integrations.errores import ErrorMaps
from services import entrega_service


def _mock_distancia(monkeypatch, km, minutos=10.0):
    monkeypatch.setattr(
        "services.entrega_service.maps_client.calcular_distancia_tiempo",
        lambda origen, destino: {"distancia_km": km, "duracion_min": minutos},
    )


@pytest.mark.parametrize("km,costo_esperado", [(0, 80.0), (5, 80.0), (5.1, 130.0), (10, 130.0), (15, 220.0), (20, 220.0)])
def test_tarifas_por_frontera_exacta(repo, monkeypatch, km, costo_esperado):
    _mock_distancia(monkeypatch, km)
    resultado = entrega_service.calcular_costo_entrega(repo, None, "Calle 123")
    assert resultado["costo_entrega"] == costo_esperado
    assert resultado["requiere_escalamiento"] is False


def test_mas_de_20km_requiere_escalamiento(repo, monkeypatch):
    _mock_distancia(monkeypatch, 25.0)
    resultado = entrega_service.calcular_costo_entrega(repo, None, "Calle lejana")
    assert resultado["requiere_escalamiento"] is True
    assert "costo_entrega" not in resultado


def test_error_de_maps_no_se_propaga_y_registra_auditoria(repo, monkeypatch):
    def _falla(origen, destino):
        raise ErrorMaps("timeout de red")

    monkeypatch.setattr("services.entrega_service.maps_client.calcular_distancia_tiempo", _falla)

    resultado = entrega_service.calcular_costo_entrega(repo, "CONV-0001", "Calle 123")

    assert resultado["requiere_escalamiento"] is True
    assert "error" in resultado
    auditoria = repo.listar(tablas.AUDITORIA, id_conversacion="CONV-0001")
    assert len(auditoria) == 1
    assert auditoria[0]["tipo_evento"] == "error"
