from services import casos_service, conversaciones_service


def test_crear_caso_enlaza_id_caso_activo_en_conversacion(repo):
    conv = conversaciones_service.obtener_o_crear(repo, "5215500000010", "cliente", "CLI-0010")
    caso = casos_service.crear_caso(
        repo, "CLI-0010", conv["id_conversacion"], None, "queja", "El cliente reporta un problema", "resumen"
    )
    actualizada = conversaciones_service.obtener(repo, conv["id_conversacion"])
    assert actualizada["id_caso_activo"] == caso["id_caso"]
    assert caso["estado"] == "abierto"


def test_marcar_caso_resuelto_limpia_id_caso_activo(repo):
    conv = conversaciones_service.obtener_o_crear(repo, "5215500000011", "cliente", "CLI-0011")
    caso = casos_service.crear_caso(repo, "CLI-0011", conv["id_conversacion"], None, "otro", "motivo", "resumen")

    casos_service.marcar_caso(repo, caso["id_caso"], "resuelto", nota="Resuelto por el administrador")

    actualizada = conversaciones_service.obtener(repo, conv["id_conversacion"])
    assert actualizada["id_caso_activo"] == ""
    caso_actualizado = casos_service.obtener(repo, caso["id_caso"])
    assert caso_actualizado["estado"] == "resuelto"
    assert caso_actualizado["nota_reactivacion"] == "Resuelto por el administrador"


def test_marcar_caso_abierto_no_toca_conversacion(repo):
    conv = conversaciones_service.obtener_o_crear(repo, "5215500000012", "cliente", "CLI-0012")
    caso = casos_service.crear_caso(repo, "CLI-0012", conv["id_conversacion"], None, "otro", "motivo", "resumen")

    casos_service.marcar_caso(repo, caso["id_caso"], "abierto")

    actualizada = conversaciones_service.obtener(repo, conv["id_conversacion"])
    assert actualizada["id_caso_activo"] == caso["id_caso"]


def test_marcar_caso_inexistente_devuelve_none(repo):
    assert casos_service.marcar_caso(repo, "CASO-9999", "resuelto") is None


def test_listar_casos_filtra(repo):
    conv = conversaciones_service.obtener_o_crear(repo, "5215500000013", "cliente", "CLI-0013")
    casos_service.crear_caso(repo, "CLI-0013", conv["id_conversacion"], None, "queja", "m", "r")
    casos_service.crear_caso(repo, "CLI-0014", "OTRA-CONV", None, "pago", "m", "r")

    resultado = casos_service.listar_casos(repo, id_cliente="CLI-0013")
    assert len(resultado) == 1
    assert resultado[0]["id_cliente"] == "CLI-0013"
