from storage import ids


def test_siguiente_id_desde_vacio():
    assert ids.siguiente_id([], "id_producto", "PROD") == "PROD-0001"


def test_siguiente_id_toma_el_maximo_sin_reutilizar_huecos():
    registros = [{"id_producto": "PROD-0001"}, {"id_producto": "PROD-0005"}]
    assert ids.siguiente_id(registros, "id_producto", "PROD") == "PROD-0006"


def test_siguiente_id_ignora_prefijos_distintos():
    registros = [{"id_producto": "OTRO-0099"}]
    assert ids.siguiente_id(registros, "id_producto", "PROD") == "PROD-0001"


def test_generar_id_respeta_valor_explicito():
    resultado = ids.generar_id([], "id_producto", "Productos", valor_explicito="PROD-101")
    assert resultado == "PROD-101"


def test_generar_id_autogenera_si_no_hay_valor_explicito():
    resultado = ids.generar_id([{"id_producto": "PROD-0002"}], "id_producto", "Productos", valor_explicito=None)
    assert resultado == "PROD-0003"


def test_prefijo_de_tabla_desconocida_lanza_error():
    import pytest
    with pytest.raises(ValueError):
        ids.prefijo_de_tabla("Tabla inexistente")
