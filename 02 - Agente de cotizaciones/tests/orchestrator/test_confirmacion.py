import pytest

from orchestrator import confirmacion


@pytest.mark.parametrize("texto", ["si", "Sí, confirmo", "OK", "dale, adelante", "Por supuesto", "  Correcto  "])
def test_es_afirmativo_reconoce_variantes(texto):
    assert confirmacion.es_afirmativo(texto) is True


@pytest.mark.parametrize("texto", ["no", "mejor cambia la cantidad a 2", "", "   ", "quiero cancelar"])
def test_es_afirmativo_rechaza_lo_ambiguo_o_negativo(texto):
    assert confirmacion.es_afirmativo(texto) is False


def test_construir_mensaje_confirmacion_usa_formateador_conocido():
    mensaje = confirmacion.construir_mensaje_confirmacion("confirmar_cotizacion", {"id_cotizacion": "COT-0001"})
    assert "COT-0001" in mensaje
    assert mensaje.startswith("¿Confirmar la siguiente operación?")


def test_construir_mensaje_confirmacion_generico_para_herramienta_desconocida():
    mensaje = confirmacion.construir_mensaje_confirmacion("otra_herramienta", {"x": 1})
    assert "otra_herramienta" in mensaje.lower()
