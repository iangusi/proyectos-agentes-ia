import config
from domain import tablas
from integrations.errores import ErrorWhatsApp
from services import conversaciones_service, cotizaciones_service


def _crear_conversacion_y_cotizacion(repo, telefono="5215500001000"):
    conv = conversaciones_service.obtener_o_crear(repo, telefono, "cliente", "CLI-X")
    cot = cotizaciones_service.crear_cotizacion(repo, "CLI-X", conv["id_conversacion"])
    return conv, cot


def _crear_cliente_con_telefono(repo, id_cliente="CLI-X", telefono="5215500001000"):
    return repo.insertar(tablas.CLIENTES, "id_cliente", {
        "id_cliente": id_cliente, "telefono": telefono, "nombre": "Cliente Test", "tipo": "prospecto",
        "fecha_primer_contacto": "01/07/2026", "fecha_ultimo_contacto": "01/07/2026",
    })


def test_crear_cotizacion_cancela_activa_previa(repo):
    conv, primera = _crear_conversacion_y_cotizacion(repo)
    segunda = cotizaciones_service.crear_cotizacion(repo, "CLI-X", conv["id_conversacion"])

    primera_actualizada = cotizaciones_service.obtener(repo, primera["id_cotizacion"])
    assert primera_actualizada["estado"] == "cancelada"
    assert segunda["estado"] == "borrador"

    conv_actualizada = conversaciones_service.obtener(repo, conv["id_conversacion"])
    assert conv_actualizada["id_cotizacion_activa"] == segunda["id_cotizacion"]


def test_agregar_concepto_congela_descripcion_y_precio(repo):
    conv, _cot = _crear_conversacion_y_cotizacion(repo)
    resultado = cotizaciones_service.agregar_concepto(repo, conv["id_conversacion"], "producto", "PROD-102", 2)

    assert "error" not in resultado
    detalle = resultado["detalle"][0]
    assert detalle["descripcion"] == "Cámara Web HD 1080p StreamMaster"
    assert detalle["precio_unitario"] == 899.00
    assert detalle["subtotal"] == 1798.00
    assert resultado["cotizacion"]["costo_prod_serv"] == 1798.00


def test_agregar_concepto_producto_inexistente_devuelve_error(repo):
    conv, _cot = _crear_conversacion_y_cotizacion(repo)
    resultado = cotizaciones_service.agregar_concepto(repo, conv["id_conversacion"], "producto", "PROD-999", 1)
    assert "error" in resultado


def test_eliminar_concepto_excluye_de_totales(repo):
    conv, _cot = _crear_conversacion_y_cotizacion(repo)
    r1 = cotizaciones_service.agregar_concepto(repo, conv["id_conversacion"], "producto", "PROD-102", 1)
    id_detalle = r1["detalle"][0]["id_detalle"]

    resultado = cotizaciones_service.eliminar_concepto(repo, conv["id_conversacion"], id_detalle)

    assert resultado["detalle"] == []
    assert resultado["cotizacion"]["costo_prod_serv"] == 0.0
    fila_cruda = repo.obtener_por_id(tablas.DETALLE_COTIZACION, "id_detalle", id_detalle)
    assert fila_cruda["cantidad"] == 0


def test_cambiar_cantidad_recalcula_subtotal(repo):
    conv, _cot = _crear_conversacion_y_cotizacion(repo)
    r1 = cotizaciones_service.agregar_concepto(repo, conv["id_conversacion"], "producto", "PROD-102", 1)
    id_detalle = r1["detalle"][0]["id_detalle"]

    resultado = cotizaciones_service.cambiar_cantidad_concepto(repo, conv["id_conversacion"], id_detalle, 3)

    assert resultado["detalle"][0]["cantidad"] == 3
    assert resultado["detalle"][0]["subtotal"] == 2697.00


def test_descuento_automatico_sobre_umbral(repo):
    conv, _cot = _crear_conversacion_y_cotizacion(repo)
    resultado = cotizaciones_service.agregar_concepto(repo, conv["id_conversacion"], "producto", "PROD-101", 2)

    assert resultado["cotizacion"]["costo_prod_serv"] == 32998.00
    assert resultado["cotizacion"]["descuento"] == round(32998.00 * config.PORCENTAJE_DESCUENTO_AUTOMATICO, 10)


def test_modificar_durante_confirmacion_revierte_estado_cierra_caso_y_notifica(repo, monkeypatch):
    notificaciones = []
    monkeypatch.setattr(
        "services.cotizaciones_service.notificaciones_service.notificar_administradores",
        lambda repo, texto: notificaciones.append(texto),
    )
    conv, _cot = _crear_conversacion_y_cotizacion(repo)
    cotizaciones_service.agregar_concepto(repo, conv["id_conversacion"], "producto", "PROD-102", 1)
    solicitud = cotizaciones_service.solicitar_confirmacion(repo, conv["id_conversacion"])
    id_caso = solicitud["caso"]["id_caso"]
    notificaciones.clear()  # descarta la notificación de solicitar_confirmacion, no la de este test

    resultado = cotizaciones_service.agregar_concepto(repo, conv["id_conversacion"], "producto", "PROD-103", 1)

    assert "error" not in resultado
    assert resultado["cotizacion"]["estado"] == "enviada"
    caso_actualizado = repo.obtener_por_id(tablas.CASOS, "id_caso", id_caso)
    assert caso_actualizado["estado"] == "resuelto"
    assert len(notificaciones) == 1


def test_bloquea_modificacion_cuando_confirmada(repo):
    conv, _cot = _crear_conversacion_y_cotizacion(repo)
    r1 = cotizaciones_service.agregar_concepto(repo, conv["id_conversacion"], "producto", "PROD-102", 1)
    cotizaciones_service.confirmar_cotizacion(repo, r1["cotizacion"]["id_cotizacion"])

    resultado = cotizaciones_service.agregar_concepto(repo, conv["id_conversacion"], "producto", "PROD-103", 1)

    assert resultado["error"]
    assert resultado["requiere_escalamiento"] is True


def test_cancelar_cotizacion_en_confirmacion_cierra_caso_y_notifica(repo, monkeypatch):
    notificaciones = []
    monkeypatch.setattr(
        "services.cotizaciones_service.notificaciones_service.notificar_administradores",
        lambda repo, texto: notificaciones.append(texto),
    )
    conv, _cot = _crear_conversacion_y_cotizacion(repo)
    cotizaciones_service.agregar_concepto(repo, conv["id_conversacion"], "producto", "PROD-102", 1)
    solicitud = cotizaciones_service.solicitar_confirmacion(repo, conv["id_conversacion"])
    id_caso = solicitud["caso"]["id_caso"]
    id_cotizacion = solicitud["cotizacion"]["id_cotizacion"]
    notificaciones.clear()  # descarta la notificación de solicitar_confirmacion, no la de este test

    resultado = cotizaciones_service.cancelar_cotizacion(repo, conv["id_conversacion"])

    assert resultado["cotizacion"]["estado"] == "cancelada"
    caso_actualizado = repo.obtener_por_id(tablas.CASOS, "id_caso", id_caso)
    assert caso_actualizado["estado"] == "resuelto"
    assert len(notificaciones) == 1
    conv_actualizada = conversaciones_service.obtener(repo, conv["id_conversacion"])
    assert conv_actualizada["id_cotizacion_activa"] == ""
    assert id_cotizacion == resultado["cotizacion"]["id_cotizacion"]


def test_cancelar_cotizacion_confirmada_bloquea_y_no_cancela(repo):
    conv, _cot = _crear_conversacion_y_cotizacion(repo)
    r1 = cotizaciones_service.agregar_concepto(repo, conv["id_conversacion"], "producto", "PROD-102", 1)
    id_cotizacion = r1["cotizacion"]["id_cotizacion"]
    cotizaciones_service.confirmar_cotizacion(repo, id_cotizacion)

    resultado = cotizaciones_service.cancelar_cotizacion(repo, conv["id_conversacion"])

    assert resultado["error"]
    assert resultado["requiere_escalamiento"] is True
    cot_actualizada = cotizaciones_service.obtener(repo, id_cotizacion)
    assert cot_actualizada["estado"] == "confirmada"


def test_cancelar_cotizacion_en_borrador_no_notifica(repo, monkeypatch):
    notificaciones = []
    monkeypatch.setattr(
        "services.cotizaciones_service.notificaciones_service.notificar_administradores",
        lambda repo, texto: notificaciones.append(texto),
    )
    conv, cot = _crear_conversacion_y_cotizacion(repo)

    resultado = cotizaciones_service.cancelar_cotizacion(repo, conv["id_conversacion"])

    assert resultado["cotizacion"]["estado"] == "cancelada"
    assert notificaciones == []


def test_solicitar_confirmacion_pausa_agente_y_crea_caso(repo):
    conv, _cot = _crear_conversacion_y_cotizacion(repo)
    cotizaciones_service.agregar_concepto(repo, conv["id_conversacion"], "producto", "PROD-102", 1)

    resultado = cotizaciones_service.solicitar_confirmacion(repo, conv["id_conversacion"])

    assert resultado["cotizacion"]["estado"] == "confirmacion_solicitada"
    assert resultado["caso"]["tipo"] == "confirmacion"
    conv_actualizada = conversaciones_service.obtener(repo, conv["id_conversacion"])
    assert conv_actualizada["estado_agente"] == "pausado"
    cliente = repo.obtener_por_id(tablas.CLIENTES, "id_cliente", "CLI-X")


def test_crear_nueva_version_no_muta_la_base_y_enlaza_anterior(repo):
    conv, _cot = _crear_conversacion_y_cotizacion(repo)
    r1 = cotizaciones_service.agregar_concepto(repo, conv["id_conversacion"], "producto", "PROD-102", 1)
    base_id = r1["cotizacion"]["id_cotizacion"]
    cotizaciones_service.confirmar_cotizacion(repo, base_id)

    resultado = cotizaciones_service.crear_nueva_version(repo, base_id, {"descuento": 50.0})

    nueva = resultado["cotizacion"]
    assert nueva["id_cotizacion"] != base_id
    assert nueva["id_cotizacion_anterior"] == base_id
    assert nueva["estado"] == "borrador"
    assert len(resultado["detalle"]) == 1

    base_tras_version = cotizaciones_service.obtener(repo, base_id)
    assert base_tras_version["estado"] == "confirmada"


def test_generar_pdf_sin_conceptos_devuelve_error(repo):
    conv, _cot = _crear_conversacion_y_cotizacion(repo)
    resultado = cotizaciones_service.generar_pdf(repo, conv["id_conversacion"])
    assert "error" in resultado


def test_generar_pdf_sin_telefono_de_cliente_no_envia(repo):
    conv, _cot = _crear_conversacion_y_cotizacion(repo)
    cotizaciones_service.agregar_concepto(repo, conv["id_conversacion"], "producto", "PROD-102", 1)

    resultado = cotizaciones_service.generar_pdf(repo, conv["id_conversacion"])

    assert resultado["documento_enviado"] is False
    assert "aviso" in resultado
    assert resultado["ruta_local"]


def test_generar_pdf_envio_por_whatsapp_fallando_no_crashea(repo, monkeypatch):
    conv, _cot = _crear_conversacion_y_cotizacion(repo)
    _crear_cliente_con_telefono(repo)
    cotizaciones_service.agregar_concepto(repo, conv["id_conversacion"], "producto", "PROD-102", 1)

    def _falla(telefono, ruta, nombre):
        raise ErrorWhatsApp("fallo de red")

    monkeypatch.setattr("services.cotizaciones_service.whatsapp_client.enviar_documento", _falla)

    resultado = cotizaciones_service.generar_pdf(repo, conv["id_conversacion"])

    assert resultado["documento_enviado"] is False
    assert "aviso" in resultado
    assert resultado["ruta_local"]
    auditoria = repo.listar(tablas.AUDITORIA, id_conversacion=conv["id_conversacion"])
    assert any(a["tipo_evento"] == "error" for a in auditoria)


def test_generar_pdf_exitoso_marca_enviada_y_envia_documento(repo, monkeypatch):
    conv, _cot = _crear_conversacion_y_cotizacion(repo)
    _crear_cliente_con_telefono(repo)
    cotizaciones_service.agregar_concepto(repo, conv["id_conversacion"], "producto", "PROD-102", 1)

    enviados = []
    monkeypatch.setattr(
        "services.cotizaciones_service.whatsapp_client.enviar_documento",
        lambda telefono, ruta, nombre: enviados.append((telefono, nombre)),
    )

    resultado = cotizaciones_service.generar_pdf(repo, conv["id_conversacion"])

    assert resultado["documento_enviado"] is True
    cot_actualizada = cotizaciones_service.obtener(repo, _cot["id_cotizacion"])
    assert cot_actualizada["estado"] == "enviada"
    assert enviados == [("5215500001000", f"{_cot['id_cotizacion']}.pdf")]


def test_solicitar_confirmacion_envia_pdf_a_administradores(repo, admin_activo, monkeypatch):
    monkeypatch.setattr("services.notificaciones_service.whatsapp_client.enviar_mensaje", lambda *a, **k: None)
    documentos_enviados = []
    monkeypatch.setattr(
        "services.notificaciones_service.whatsapp_client.enviar_documento",
        lambda telefono, ruta, nombre: documentos_enviados.append((telefono, nombre)),
    )
    conv, _cot = _crear_conversacion_y_cotizacion(repo)
    cotizaciones_service.agregar_concepto(repo, conv["id_conversacion"], "producto", "PROD-102", 1)

    cotizaciones_service.solicitar_confirmacion(repo, conv["id_conversacion"])

    assert documentos_enviados == [(admin_activo["telefono"], f"{_cot['id_cotizacion']}.pdf")]


def test_cambiar_tipo_entrega_a_direccion_usa_entrega_service(repo, monkeypatch):
    conv, _cot = _crear_conversacion_y_cotizacion(repo)
    monkeypatch.setattr(
        "services.cotizaciones_service.entrega_service.calcular_costo_entrega",
        lambda repo, id_conv, direccion: {"distancia_km": 3.0, "duracion_min": 8.0, "costo_entrega": 80.0, "requiere_escalamiento": False},
    )

    resultado = cotizaciones_service.cambiar_tipo_entrega(repo, conv["id_conversacion"], "a_direccion", "Calle 123")

    assert resultado["cotizacion"]["costo_entrega"] == 80.0
    assert resultado["cotizacion"]["direccion_entrega"] == "Calle 123"


def test_cambiar_tipo_entrega_propaga_escalamiento(repo, monkeypatch):
    conv, _cot = _crear_conversacion_y_cotizacion(repo)
    monkeypatch.setattr(
        "services.cotizaciones_service.entrega_service.calcular_costo_entrega",
        lambda repo, id_conv, direccion: {"distancia_km": 40.0, "duracion_min": 60.0, "requiere_escalamiento": True},
    )

    resultado = cotizaciones_service.cambiar_tipo_entrega(repo, conv["id_conversacion"], "a_direccion", "Muy lejos")

    assert resultado["requiere_escalamiento"] is True
    cot_actualizada = cotizaciones_service.obtener(repo, _cot["id_cotizacion"])
    assert cot_actualizada["costo_entrega"] == 0.0


def test_consultar_cotizacion_sin_activa_devuelve_error(repo):
    conv = conversaciones_service.obtener_o_crear(repo, "5215500002000", "cliente", "CLI-Y")
    resultado = cotizaciones_service.consultar_cotizacion(repo, conv["id_conversacion"])
    assert "error" in resultado
