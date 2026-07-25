"""Creación, conceptos, versionado y cálculo de totales de cotizaciones.

Nota sobre "eliminar" conceptos: la interfaz de repositorio no expone un método de borrado (
ninguna regla de negocio elimina filas). "Quitar" un concepto se implementa como un borrado
lógico (cantidad=0, subtotal=0): la fila permanece en Detalle de cotización para auditoría, pero
se excluye de los cálculos de totales y de la vista al cliente/PDF.
"""
import logging
from typing import Optional

import config
from domain import tablas
from domain.enums import (
    ESTADOS_COTIZACION_ACTIVA,
    ESTADOS_COTIZACION_NO_MODIFICABLE,
    EstadoCaso,
    EstadoCotizacion,
    TipoCaso,
    TipoEntrega,
    TipoItem,
)
from integrations import pdf_generator, whatsapp_client
from integrations.errores import ErrorWhatsApp
from services import (
    auditoria_service,
    casos_service,
    catalogo_service,
    clientes_service,
    conversaciones_service,
    entrega_service,
    fechas_utils,
    notificaciones_service,
)
from storage.base_repo import RepositorioBase

logger = logging.getLogger(__name__)


def obtener(repo: RepositorioBase, id_cotizacion: str) -> Optional[dict]:
    return repo.obtener_por_id(tablas.COTIZACIONES, "id_cotizacion", id_cotizacion)


def listar_detalle(repo: RepositorioBase, id_cotizacion: str) -> list[dict]:
    """Todas las filas, incluidas las eliminadas lógicamente (cantidad=0). Ver docstring del módulo."""
    return repo.listar(tablas.DETALLE_COTIZACION, id_cotizacion=id_cotizacion)


def _detalle_activo(repo: RepositorioBase, id_cotizacion: str) -> list[dict]:
    return [d for d in listar_detalle(repo, id_cotizacion) if (d.get("cantidad") or 0) > 0]


def obtener_con_detalle(repo: RepositorioBase, id_cotizacion: str) -> Optional[dict]:
    cot = obtener(repo, id_cotizacion)
    if cot is None:
        return None
    return {"cotizacion": cot, "detalle": _detalle_activo(repo, id_cotizacion)}


def bloquear_si_no_modificable(cotizacion: dict) -> Optional[dict]:
    if cotizacion["estado"] in ESTADOS_COTIZACION_NO_MODIFICABLE:
        return {
            "error": (
                f"La cotización {cotizacion['id_cotizacion']} está en estado "
                f"'{cotizacion['estado']}' y no puede modificarse directamente."
            ),
            "requiere_escalamiento": True,
        }
    return None


def bloquear_si_confirmada(cotizacion: dict) -> Optional[dict]:
    """Como bloquear_si_no_modificable, pero deja pasar 'confirmacion_solicitada': el cliente
    puede modificar/cancelar una cotización en confirmación directamente (se notifica al
    administrador), y solo se bloquea/escala cuando ya está 'confirmada'."""
    if cotizacion["estado"] == EstadoCotizacion.CONFIRMADA.value:
        return {
            "error": (
                f"La cotización {cotizacion['id_cotizacion']} ya está confirmada y no puede "
                "modificarse ni cancelarse directamente."
            ),
            "requiere_escalamiento": True,
        }
    return None


def _cerrar_caso_confirmacion_y_notificar(repo: RepositorioBase, cot: dict, nota_caso: str, mensaje_notificacion: str) -> None:
    casos_activos = casos_service.listar_casos(repo, id_cliente=cot.get("id_cliente"), estado=EstadoCaso.ABIERTO.value)
    for caso in casos_activos:
        if caso.get("id_cotizacion") == cot["id_cotizacion"] and caso.get("tipo") == TipoCaso.CONFIRMACION.value:
            casos_service.marcar_caso(repo, caso["id_caso"], EstadoCaso.RESUELTO.value, nota=nota_caso)
    notificaciones_service.notificar_administradores(repo, mensaje_notificacion)


def crear_cotizacion(repo: RepositorioBase, id_cliente: str, id_conversacion: str) -> dict:
    conversacion = conversaciones_service.obtener(repo, id_conversacion)
    id_activa = conversacion.get("id_cotizacion_activa") if conversacion else None
    if id_activa:
        activa = obtener(repo, id_activa)
        if activa and activa["estado"] in ESTADOS_COTIZACION_ACTIVA:
            repo.actualizar(tablas.COTIZACIONES, "id_cotizacion", id_activa, {"estado": EstadoCotizacion.CANCELADA.value})

    hoy = fechas_utils.hoy_str()
    nueva = repo.insertar(tablas.COTIZACIONES, "id_cotizacion", {
        "id_cliente": id_cliente,
        "id_cotizacion_anterior": None,
        "estado": EstadoCotizacion.BORRADOR.value,
        "fecha_creacion": hoy,
        "vigencia": fechas_utils.sumar_dias(hoy, config.VIGENCIA_COTIZACION_DIAS),
        "costo_prod_serv": 0.0,
        "tipo_entrega": None,
        "direccion_entrega": None,
        "costo_entrega": 0.0,
        "descuento": 0.0,
        "total": 0.0,
        "pdf_url": None,
    })
    conversaciones_service.actualizar_activos(repo, id_conversacion, id_cotizacion_activa=nueva["id_cotizacion"])
    return nueva


def _recalcular_y_devolver(repo: RepositorioBase, id_cotizacion: str) -> dict:
    cot = obtener(repo, id_cotizacion)
    detalles = _detalle_activo(repo, id_cotizacion)
    costo_prod_serv = sum(d["subtotal"] for d in detalles)
    descuento = (
        costo_prod_serv * config.PORCENTAJE_DESCUENTO_AUTOMATICO
        if costo_prod_serv > config.UMBRAL_DESCUENTO_AUTOMATICO
        else 0.0
    )
    total = costo_prod_serv - descuento + (cot.get("costo_entrega") or 0.0)
    cambios = {"costo_prod_serv": costo_prod_serv, "descuento": descuento, "total": total}
    estaba_en_confirmacion = cot["estado"] == EstadoCotizacion.CONFIRMACION_SOLICITADA.value
    if estaba_en_confirmacion:
        cambios["estado"] = EstadoCotizacion.ENVIADA.value
    actualizada = repo.actualizar(tablas.COTIZACIONES, "id_cotizacion", id_cotizacion, cambios)
    if estaba_en_confirmacion:
        _cerrar_caso_confirmacion_y_notificar(
            repo, actualizada,
            nota_caso="El cliente modificó la cotización antes de que se confirmara; ya no está pendiente.",
            mensaje_notificacion=(
                f"El cliente {actualizada['id_cliente']} modificó la cotización {id_cotizacion} "
                f"mientras estaba en confirmación (nuevo total ${total:.2f} MXN); ya no está pendiente de confirmar."
            ),
        )
    return {"cotizacion": actualizada, "detalle": detalles}


def _cotizacion_activa_o_error(repo: RepositorioBase, id_conversacion: str):
    conversacion = conversaciones_service.obtener(repo, id_conversacion)
    id_activa = conversacion.get("id_cotizacion_activa") if conversacion else None
    if not id_activa:
        return None, {"error": "No hay una cotización activa en esta conversación; primero crea una con crear_cotizacion."}
    cot = obtener(repo, id_activa)
    if cot is None:
        return None, {"error": "La cotización activa registrada ya no existe."}
    return cot, None


def agregar_concepto(repo: RepositorioBase, id_conversacion: str, tipo_item: str, id_item: str, cantidad: int) -> dict:
    cot, error = _cotizacion_activa_o_error(repo, id_conversacion)
    if error:
        return error
    bloqueo = bloquear_si_confirmada(cot)
    if bloqueo:
        return bloqueo
    if cantidad <= 0:
        return {"error": "La cantidad debe ser mayor a 0."}

    if tipo_item == TipoItem.PRODUCTO.value:
        item = catalogo_service.obtener_producto(repo, id_item)
        if not item:
            return {"error": f"No se encontró el producto {id_item} o no está disponible."}
        descripcion, precio_unitario, tipo_precio = item["nombre"], item["precio"], "fijo"
    elif tipo_item == TipoItem.SERVICIO.value:
        item = catalogo_service.obtener_servicio(repo, id_item)
        if not item:
            return {"error": f"No se encontró el servicio {id_item}."}
        descripcion, precio_unitario, tipo_precio = item["nombre"], item["precio"], item["tipo_precio"]
    else:
        return {"error": f"tipo_item inválido: {tipo_item!r} (debe ser 'producto' o 'servicio')."}

    repo.insertar(tablas.DETALLE_COTIZACION, "id_detalle", {
        "id_cotizacion": cot["id_cotizacion"],
        "tipo_item": tipo_item,
        "id_item": id_item,
        "descripcion": descripcion,
        "cantidad": cantidad,
        "precio_unitario": precio_unitario,
        "tipo_precio": tipo_precio,
        "subtotal": precio_unitario * cantidad,
    })
    return _recalcular_y_devolver(repo, cot["id_cotizacion"])


def _detalle_de_activa_o_error(repo: RepositorioBase, id_conversacion: str, id_detalle: str):
    cot, error = _cotizacion_activa_o_error(repo, id_conversacion)
    if error:
        return None, None, error
    bloqueo = bloquear_si_confirmada(cot)
    if bloqueo:
        return cot, None, bloqueo
    detalle = repo.obtener_por_id(tablas.DETALLE_COTIZACION, "id_detalle", id_detalle)
    if not detalle or detalle["id_cotizacion"] != cot["id_cotizacion"]:
        return cot, None, {"error": f"El concepto {id_detalle} no pertenece a la cotización activa."}
    return cot, detalle, None


def eliminar_concepto(repo: RepositorioBase, id_conversacion: str, id_detalle: str) -> dict:
    cot, _detalle, error = _detalle_de_activa_o_error(repo, id_conversacion, id_detalle)
    if error:
        return error
    repo.actualizar(tablas.DETALLE_COTIZACION, "id_detalle", id_detalle, {"cantidad": 0, "subtotal": 0.0})
    return _recalcular_y_devolver(repo, cot["id_cotizacion"])


def cambiar_cantidad_concepto(repo: RepositorioBase, id_conversacion: str, id_detalle: str, cantidad: int) -> dict:
    cot, detalle, error = _detalle_de_activa_o_error(repo, id_conversacion, id_detalle)
    if error:
        return error
    if cantidad <= 0:
        return eliminar_concepto(repo, id_conversacion, id_detalle)
    repo.actualizar(tablas.DETALLE_COTIZACION, "id_detalle", id_detalle, {
        "cantidad": cantidad, "subtotal": detalle["precio_unitario"] * cantidad,
    })
    return _recalcular_y_devolver(repo, cot["id_cotizacion"])


def cambiar_tipo_entrega(
    repo: RepositorioBase, id_conversacion: str, tipo_entrega: str, direccion: Optional[str] = None
) -> dict:
    cot, error = _cotizacion_activa_o_error(repo, id_conversacion)
    if error:
        return error
    bloqueo = bloquear_si_confirmada(cot)
    if bloqueo:
        return bloqueo

    if tipo_entrega == TipoEntrega.EN_TIENDA.value:
        repo.actualizar(tablas.COTIZACIONES, "id_cotizacion", cot["id_cotizacion"], {
            "tipo_entrega": tipo_entrega, "direccion_entrega": "", "costo_entrega": 0.0,
        })
        return _recalcular_y_devolver(repo, cot["id_cotizacion"])

    if tipo_entrega == TipoEntrega.A_DIRECCION.value:
        if not direccion:
            return {"error": "Se requiere una dirección de entrega."}
        resultado_entrega = entrega_service.calcular_costo_entrega(repo, id_conversacion, direccion)
        if resultado_entrega.get("requiere_escalamiento") or resultado_entrega.get("error"):
            return resultado_entrega
        repo.actualizar(tablas.COTIZACIONES, "id_cotizacion", cot["id_cotizacion"], {
            "tipo_entrega": tipo_entrega, "direccion_entrega": direccion,
            "costo_entrega": resultado_entrega["costo_entrega"],
        })
        return _recalcular_y_devolver(repo, cot["id_cotizacion"])

    return {"error": f"tipo_entrega inválido: {tipo_entrega!r} (debe ser 'en_tienda' o 'a_direccion')."}


def consultar_cotizacion(repo: RepositorioBase, id_conversacion: str) -> dict:
    cot, error = _cotizacion_activa_o_error(repo, id_conversacion)
    if error:
        return error
    return obtener_con_detalle(repo, cot["id_cotizacion"])


def cancelar_cotizacion(repo: RepositorioBase, id_conversacion: str) -> dict:
    cot, error = _cotizacion_activa_o_error(repo, id_conversacion)
    if error:
        return error
    bloqueo = bloquear_si_confirmada(cot)
    if bloqueo:
        return bloqueo

    estado_previo = cot["estado"]
    repo.actualizar(tablas.COTIZACIONES, "id_cotizacion", cot["id_cotizacion"], {"estado": EstadoCotizacion.CANCELADA.value})
    conversaciones_service.actualizar_activos(repo, id_conversacion, id_cotizacion_activa="")
    actualizada = obtener(repo, cot["id_cotizacion"])

    if estado_previo == EstadoCotizacion.CONFIRMACION_SOLICITADA.value:
        _cerrar_caso_confirmacion_y_notificar(
            repo, actualizada,
            nota_caso="El cliente canceló la cotización antes de que se confirmara.",
            mensaje_notificacion=(
                f"El cliente {actualizada['id_cliente']} canceló la cotización {actualizada['id_cotizacion']} "
                f"que estaba en confirmación (total ${actualizada['total']:.2f} MXN)."
            ),
        )
    return {"cotizacion": actualizada}


def generar_pdf(repo: RepositorioBase, id_conversacion: str) -> dict:
    cot, error = _cotizacion_activa_o_error(repo, id_conversacion)
    if error:
        return error
    detalle = _detalle_activo(repo, cot["id_cotizacion"])
    if not detalle:
        return {"error": "La cotización todavía no tiene productos ni servicios; agrega al menos uno antes de generar el PDF."}
    cliente = repo.obtener_por_id(tablas.CLIENTES, "id_cliente", cot["id_cliente"]) or {}

    logger.info("Generando PDF de cotización %s", cot["id_cotizacion"])
    ruta = pdf_generator.generar_pdf_cotizacion(cot, detalle, cliente)
    resultado = {"ruta_local": str(ruta)}
    cambios = {}
    if cot["estado"] == EstadoCotizacion.BORRADOR.value:
        cambios["estado"] = EstadoCotizacion.ENVIADA.value

    telefono_cliente = cliente.get("telefono")
    if not telefono_cliente:
        resultado["documento_enviado"] = False
        resultado["aviso"] = "El PDF se generó pero no se encontró el teléfono del cliente para enviarlo."
    else:
        try:
            logger.info("Enviando PDF de cotización %s al cliente por WhatsApp", cot["id_cotizacion"])
            whatsapp_client.enviar_documento(telefono_cliente, ruta, f"{cot['id_cotizacion']}.pdf")
            resultado["documento_enviado"] = True
        except ErrorWhatsApp as e:
            logger.warning("Fallo al enviar por WhatsApp el PDF de la cotización %s: %s", cot["id_cotizacion"], e)
            auditoria_service.registrar(repo, id_conversacion, "error", herramienta="generar_pdf", error=str(e))
            resultado["documento_enviado"] = False
            resultado["aviso"] = "El PDF se generó pero no se pudo enviar por WhatsApp en este momento."

    if cambios:
        repo.actualizar(tablas.COTIZACIONES, "id_cotizacion", cot["id_cotizacion"], cambios)
    return resultado


def solicitar_confirmacion(repo: RepositorioBase, id_conversacion: str) -> dict:
    cot, error = _cotizacion_activa_o_error(repo, id_conversacion)
    if error:
        return error
    bloqueo = bloquear_si_no_modificable(cot)
    if bloqueo:
        return bloqueo

    repo.actualizar(
        tablas.COTIZACIONES, "id_cotizacion", cot["id_cotizacion"],
        {"estado": EstadoCotizacion.CONFIRMACION_SOLICITADA.value},
    )
    caso = casos_service.crear_caso(
        repo, cot["id_cliente"], id_conversacion, cot["id_cotizacion"], TipoCaso.CONFIRMACION.value,
        "El cliente aceptó la cotización y solicita confirmación.",
        f"Cotización {cot['id_cotizacion']} lista para confirmar. Total: {cot['total']}.",
    )
    conversaciones_service.actualizar_estado_agente(repo, id_conversacion, "pausado")
    clientes_service.marcar_como_cliente(repo, cot["id_cliente"])

    try:
        detalle = _detalle_activo(repo, cot["id_cotizacion"])
        cliente = repo.obtener_por_id(tablas.CLIENTES, "id_cliente", cot["id_cliente"]) or {}
        ruta = pdf_generator.generar_pdf_cotizacion(cot, detalle, cliente)
        notificaciones_service.notificar_administradores_documento(repo, ruta, f"{cot['id_cotizacion']}.pdf")
    except Exception:
        logger.exception("No se pudo generar/enviar el PDF de la cotización %s a los administradores", cot["id_cotizacion"])

    notificaciones_service.notificar_administradores(
        repo,
        f"El cliente {cot['id_cliente']} solicitó confirmar la cotización {cot['id_cotizacion']} "
        f"(total ${cot['total']:.2f} MXN). Caso {caso['id_caso']}.",
    )
    return {"cotizacion": obtener(repo, cot["id_cotizacion"]), "caso": caso}


def consultar_cotizaciones_cliente(repo: RepositorioBase, id_cliente: str) -> list[dict]:
    return repo.listar(tablas.COTIZACIONES, id_cliente=id_cliente)


def modificar_cotizacion_admin(repo: RepositorioBase, id_cotizacion: str, cambios: dict) -> dict:
    """Edición directa de administrador: solo permitida mientras la cotización aún es
    modificable (borrador/enviada). Para una confirmada/confirmacion_solicitada, usar
    crear_nueva_version."""
    cot = obtener(repo, id_cotizacion)
    if cot is None:
        return {"error": f"No existe la cotización {id_cotizacion}."}
    bloqueo = bloquear_si_no_modificable(cot)
    if bloqueo:
        bloqueo["sugerencia"] = "Usa crear_nueva_version_cotizacion para modificar una cotización ya confirmada."
        return bloqueo
    campos_editables = {"tipo_entrega", "direccion_entrega", "costo_entrega", "descuento", "estado"}
    cambios_validos = {k: v for k, v in (cambios or {}).items() if k in campos_editables}
    repo.actualizar(tablas.COTIZACIONES, "id_cotizacion", id_cotizacion, cambios_validos)
    return _recalcular_y_devolver(repo, id_cotizacion)


def crear_nueva_version(repo: RepositorioBase, id_cotizacion_base: str, cambios: dict) -> dict:
    """La cotización base nunca se muta: se copian cabecera y detalle a una fila nueva."""
    base = obtener(repo, id_cotizacion_base)
    if base is None:
        return {"error": f"No existe la cotización {id_cotizacion_base}."}
    detalle_base = _detalle_activo(repo, id_cotizacion_base)

    hoy = fechas_utils.hoy_str()
    nueva = repo.insertar(tablas.COTIZACIONES, "id_cotizacion", {
        "id_cliente": base["id_cliente"],
        "id_cotizacion_anterior": id_cotizacion_base,
        "estado": EstadoCotizacion.BORRADOR.value,
        "fecha_creacion": hoy,
        "vigencia": fechas_utils.sumar_dias(hoy, config.VIGENCIA_COTIZACION_DIAS),
        "costo_prod_serv": base.get("costo_prod_serv", 0.0),
        "tipo_entrega": base.get("tipo_entrega"),
        "direccion_entrega": base.get("direccion_entrega"),
        "costo_entrega": base.get("costo_entrega", 0.0),
        "descuento": base.get("descuento", 0.0),
        "total": base.get("total", 0.0),
        "pdf_url": None,
    })
    for d in detalle_base:
        repo.insertar(tablas.DETALLE_COTIZACION, "id_detalle", {
            "id_cotizacion": nueva["id_cotizacion"],
            "tipo_item": d["tipo_item"], "id_item": d["id_item"], "descripcion": d["descripcion"],
            "cantidad": d["cantidad"], "precio_unitario": d["precio_unitario"],
            "tipo_precio": d["tipo_precio"], "subtotal": d["subtotal"],
        })

    campos_editables = {"tipo_entrega", "direccion_entrega", "descuento", "costo_entrega"}
    cambios_validos = {k: v for k, v in (cambios or {}).items() if k in campos_editables}
    if cambios_validos:
        repo.actualizar(tablas.COTIZACIONES, "id_cotizacion", nueva["id_cotizacion"], cambios_validos)
    return _recalcular_y_devolver(repo, nueva["id_cotizacion"])


def confirmar_cotizacion(repo: RepositorioBase, id_cotizacion: str) -> dict:
    cot = obtener(repo, id_cotizacion)
    if cot is None:
        return {"error": f"No existe la cotización {id_cotizacion}."}
    actualizada = repo.actualizar(
        tablas.COTIZACIONES, "id_cotizacion", id_cotizacion, {"estado": EstadoCotizacion.CONFIRMADA.value}
    )
    if actualizada.get("id_cliente"):
        clientes_service.marcar_como_cliente(repo, actualizada["id_cliente"])
    casos_activos = casos_service.listar_casos(repo, id_cliente=actualizada.get("id_cliente"), estado=EstadoCaso.ABIERTO.value)
    for caso in casos_activos:
        if caso.get("id_cotizacion") == id_cotizacion:
            casos_service.marcar_caso(repo, caso["id_caso"], EstadoCaso.RESUELTO.value)
    return {"cotizacion": actualizada}
