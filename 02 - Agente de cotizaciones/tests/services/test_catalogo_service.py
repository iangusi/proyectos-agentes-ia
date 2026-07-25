from services import catalogo_service


def test_buscar_productos_filtra_por_categoria(repo):
    resultado = catalogo_service.buscar_productos(repo, categoria="router")
    assert len(resultado) == 1
    assert resultado[0]["id_producto"] == "PROD-103"


def test_buscar_productos_filtra_por_disponibilidad(repo):
    resultado = catalogo_service.buscar_productos(repo, disponibilidad="no disponible")
    assert len(resultado) == 1
    assert resultado[0]["id_producto"] == "PROD-104"


def test_buscar_productos_por_texto_en_nombre_o_descripcion(repo):
    resultado = catalogo_service.buscar_productos(repo, texto="videollamadas")
    assert len(resultado) == 1
    assert resultado[0]["id_producto"] == "PROD-102"


def test_obtener_producto_existente_e_inexistente(repo):
    assert catalogo_service.obtener_producto(repo, "PROD-101")["nombre"].startswith("Laptop")
    assert catalogo_service.obtener_producto(repo, "PROD-999") is None


def test_comparar_productos_marca_no_encontrados(repo):
    resultado = catalogo_service.comparar_productos(repo, ["PROD-101", "PROD-999"])
    assert len(resultado["productos"]) == 1
    assert resultado["no_encontrados"] == ["PROD-999"]


def test_consultar_servicios_y_obtener_servicio(repo):
    servicios = catalogo_service.consultar_servicios(repo)
    assert len(servicios) == 4
    primero = servicios[0]
    assert catalogo_service.obtener_servicio(repo, primero["id_servicio"])["nombre"] == primero["nombre"]


def test_consultar_servicios_por_texto(repo):
    resultado = catalogo_service.consultar_servicios(repo, texto="recuperación")
    assert len(resultado) == 1
    assert "Recuperación" in resultado[0]["nombre"]
