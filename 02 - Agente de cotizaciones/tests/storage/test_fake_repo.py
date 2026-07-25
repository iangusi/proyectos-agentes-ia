from domain import tablas
from storage.fake_repo import FakeRepositorio


def test_siembra_carga_productos_servicios_e_informacion():
    repo = FakeRepositorio(seed=True)
    assert len(repo.listar(tablas.PRODUCTOS)) == 4
    assert len(repo.listar(tablas.INFORMACION_NEGOCIO)) == 19
    servicios = repo.listar(tablas.SERVICIOS)
    assert len(servicios) == 4
    assert all(s["id_servicio"].startswith("SERV-") for s in servicios)


def test_sin_seed_arranca_vacio():
    repo = FakeRepositorio(seed=False)
    assert repo.listar(tablas.PRODUCTOS) == []
    assert repo.listar(tablas.CONVERSACIONES) == []


def test_listar_filtra_con_and_e_ignora_none():
    repo = FakeRepositorio(seed=False)
    repo.insertar(tablas.CLIENTES, "id_cliente", {"telefono": "111", "tipo": "prospecto"})
    repo.insertar(tablas.CLIENTES, "id_cliente", {"telefono": "222", "tipo": "cliente"})
    resultado = repo.listar(tablas.CLIENTES, tipo="cliente", telefono=None)
    assert len(resultado) == 1
    assert resultado[0]["telefono"] == "222"


def test_obtener_por_id_existente_y_no_existente():
    repo = FakeRepositorio(seed=False)
    creado = repo.insertar(tablas.CLIENTES, "id_cliente", {"telefono": "111"})
    encontrado = repo.obtener_por_id(tablas.CLIENTES, "id_cliente", creado["id_cliente"])
    assert encontrado["telefono"] == "111"
    assert repo.obtener_por_id(tablas.CLIENTES, "id_cliente", "NO-EXISTE") is None


def test_insertar_autogenera_id_secuencial():
    repo = FakeRepositorio(seed=False)
    r1 = repo.insertar(tablas.CASOS, "id_caso", {"tipo": "queja"})
    r2 = repo.insertar(tablas.CASOS, "id_caso", {"tipo": "otro"})
    assert r1["id_caso"] == "CASO-0001"
    assert r2["id_caso"] == "CASO-0002"


def test_insertar_respeta_id_explicito_de_semilla():
    repo = FakeRepositorio(seed=False)
    r = repo.insertar(tablas.PRODUCTOS, "id_producto", {"id_producto": "PROD-999", "nombre": "x"})
    assert r["id_producto"] == "PROD-999"


def test_actualizar_ignora_valores_none_y_no_pisa():
    repo = FakeRepositorio(seed=False)
    creado = repo.insertar(tablas.CLIENTES, "id_cliente", {"telefono": "111", "nombre": "Ana"})
    actualizado = repo.actualizar(tablas.CLIENTES, "id_cliente", creado["id_cliente"], {"nombre": None, "tipo": "cliente"})
    assert actualizado["nombre"] == "Ana"
    assert actualizado["tipo"] == "cliente"


def test_actualizar_con_cadena_vacia_limpia_el_campo():
    repo = FakeRepositorio(seed=False)
    creado = repo.insertar(tablas.CONVERSACIONES, "id_conversacion", {"previous_interaction_id": "abc123"})
    actualizado = repo.actualizar(
        tablas.CONVERSACIONES, "id_conversacion", creado["id_conversacion"], {"previous_interaction_id": ""}
    )
    assert actualizado["previous_interaction_id"] == ""


def test_actualizar_id_inexistente_devuelve_none():
    repo = FakeRepositorio(seed=False)
    assert repo.actualizar(tablas.CLIENTES, "id_cliente", "NO-EXISTE", {"nombre": "x"}) is None


def test_reset_limpia_y_puede_volver_a_sembrar():
    repo = FakeRepositorio(seed=True)
    repo.insertar(tablas.CLIENTES, "id_cliente", {"telefono": "111"})
    repo.reset(seed=False)
    assert repo.listar(tablas.CLIENTES) == []
    assert repo.listar(tablas.PRODUCTOS) == []
