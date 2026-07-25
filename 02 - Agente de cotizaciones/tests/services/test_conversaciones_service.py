from services import conversaciones_service, mensajes_service


def test_obtener_o_crear_reutiliza_por_telefono(repo):
    c1 = conversaciones_service.obtener_o_crear(repo, "5215500000000", "cliente", "CLI-0001")
    c2 = conversaciones_service.obtener_o_crear(repo, "5215500000000", "cliente", "CLI-0001")
    assert c1["id_conversacion"] == c2["id_conversacion"]


def test_resumen_texto_tolera_json_corrupto_o_vacio():
    assert conversaciones_service.resumen_texto({"resumen_contexto": ""}) == ""
    assert conversaciones_service.resumen_texto({"resumen_contexto": "esto no es json"}) == ""
    assert conversaciones_service.resumen_texto({"resumen_contexto": None}) == ""


def test_confirmacion_pendiente_guardar_y_limpiar(repo):
    conv = conversaciones_service.obtener_o_crear(repo, "5215500000001", "administrador", "ADMIN-0001")
    assert conversaciones_service.obtener_confirmacion_pendiente(conv) is None

    conv_actualizada = conversaciones_service.guardar_confirmacion_pendiente(
        repo, conv, {"herramienta": "pausar_agente", "argumentos": {}}
    )
    pendiente = conversaciones_service.obtener_confirmacion_pendiente(conv_actualizada)
    assert pendiente["herramienta"] == "pausar_agente"

    limpia = conversaciones_service.limpiar_confirmacion_pendiente(repo, conv_actualizada)
    assert conversaciones_service.obtener_confirmacion_pendiente(limpia) is None


def test_actualizar_resumen_automatico_preserva_confirmacion_pendiente(repo):
    conv = conversaciones_service.obtener_o_crear(repo, "5215500000002", "cliente", "CLI-0002")
    conv = conversaciones_service.guardar_confirmacion_pendiente(repo, conv, {"herramienta": "x"})
    mensajes_service.guardar_mensaje(repo, conv["id_conversacion"], "cliente", "hola")
    mensajes_service.guardar_mensaje(repo, conv["id_conversacion"], "agente", "¿en qué puedo ayudarte?")

    actualizada = conversaciones_service.actualizar_resumen_automatico(repo, conv)

    assert "hola" in conversaciones_service.resumen_texto(actualizada)
    assert conversaciones_service.obtener_confirmacion_pendiente(actualizada)["herramienta"] == "x"


def test_limpiar_previous_interaction_id(repo):
    conv = conversaciones_service.obtener_o_crear(repo, "5215500000003", "cliente", "CLI-0003")
    conversaciones_service.actualizar_previous_interaction_id(repo, conv["id_conversacion"], "int-1")
    limpia = conversaciones_service.limpiar_previous_interaction_id(repo, conv["id_conversacion"])
    assert limpia["previous_interaction_id"] == ""


def test_actualizar_estado_agente_pausado_y_activo_marcan_fechas(repo):
    conv = conversaciones_service.obtener_o_crear(repo, "5215500000004", "cliente", "CLI-0004")
    pausada = conversaciones_service.actualizar_estado_agente(repo, conv["id_conversacion"], "pausado")
    assert pausada["estado_agente"] == "pausado"
    assert pausada["fecha_pausa"]

    activa = conversaciones_service.actualizar_estado_agente(repo, conv["id_conversacion"], "activo")
    assert activa["estado_agente"] == "activo"
    assert activa["fecha_reactivacion"]
