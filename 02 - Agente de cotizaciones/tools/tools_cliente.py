"""Herramientas de modo cliente: adaptadores delgados entre Gemini y services/.

Todas reciben (repo, contexto: ContextoEjecucion, **kwargs). Los ids de identidad (id_cliente,
id_conversacion) nunca vienen de `kwargs` (el LLM no los controla): siempre se toman de
`contexto`, inyectado por el orquestador/dispatcher.
"""
from domain.contexto import ContextoEjecucion
from services import (
    catalogo_service,
    conversaciones_service,
    cotizaciones_service,
    casos_service,
    entrega_service,
    info_negocio_service,
    notificaciones_service,
)
from storage.base_repo import RepositorioBase


def consultar_empresa(repo: RepositorioBase, contexto: ContextoEjecucion) -> dict:
    return {"informacion": info_negocio_service.consultar(repo, categoria="empresa")}


def buscar_productos(
    repo: RepositorioBase, contexto: ContextoEjecucion,
    categoria: str = None, texto: str = None, disponibilidad: str = None,
) -> dict:
    return {"productos": catalogo_service.buscar_productos(repo, categoria, texto, disponibilidad)}


def consultar_producto(repo: RepositorioBase, contexto: ContextoEjecucion, id_producto: str) -> dict:
    producto = catalogo_service.obtener_producto(repo, id_producto)
    if producto is None:
        return {"error": f"No se encontró el producto {id_producto} o no está disponible."}
    return {"producto": producto}


def comparar_productos(repo: RepositorioBase, contexto: ContextoEjecucion, ids: list[str]) -> dict:
    return catalogo_service.comparar_productos(repo, ids)


def consultar_servicios(repo: RepositorioBase, contexto: ContextoEjecucion, texto: str = None) -> dict:
    return {"servicios": catalogo_service.consultar_servicios(repo, texto)}


def consultar_politicas(repo: RepositorioBase, contexto: ContextoEjecucion, categoria: str = None) -> dict:
    return {"informacion": info_negocio_service.consultar(repo, categoria=categoria)}


def consultar_entregas(repo: RepositorioBase, contexto: ContextoEjecucion, direccion: str = None) -> dict:
    info = (
        info_negocio_service.consultar(repo, categoria="entrega")
        + info_negocio_service.consultar(repo, categoria="cobertura")
        + info_negocio_service.consultar(repo, categoria="traslado")
    )
    resultado = {"informacion": info}
    if direccion:
        resultado["estimacion"] = entrega_service.calcular_costo_entrega(repo, contexto.id_conversacion, direccion)
    return resultado


def consultar_pagos(repo: RepositorioBase, contexto: ContextoEjecucion) -> dict:
    return {"informacion": info_negocio_service.consultar(repo, categoria="pago")}


def crear_cotizacion(repo: RepositorioBase, contexto: ContextoEjecucion) -> dict:
    return cotizaciones_service.crear_cotizacion(repo, contexto.id_cliente, contexto.id_conversacion)


def consultar_cotizacion(repo: RepositorioBase, contexto: ContextoEjecucion) -> dict:
    return cotizaciones_service.consultar_cotizacion(repo, contexto.id_conversacion)


def agregar_o_eliminar_conceptos(
    repo: RepositorioBase, contexto: ContextoEjecucion, accion: str,
    tipo_item: str = None, id_item: str = None, cantidad: int = None, id_detalle: str = None,
) -> dict:
    if accion == "agregar":
        if not tipo_item or not id_item:
            return {"error": "Se requieren tipo_item e id_item para agregar un concepto."}
        return cotizaciones_service.agregar_concepto(repo, contexto.id_conversacion, tipo_item, id_item, cantidad or 1)
    if accion == "eliminar":
        if not id_detalle:
            return {"error": "Se requiere id_detalle para eliminar un concepto."}
        return cotizaciones_service.eliminar_concepto(repo, contexto.id_conversacion, id_detalle)
    if accion == "cambiar_cantidad":
        if not id_detalle or cantidad is None:
            return {"error": "Se requieren id_detalle y cantidad para cambiar la cantidad."}
        return cotizaciones_service.cambiar_cantidad_concepto(repo, contexto.id_conversacion, id_detalle, cantidad)
    return {"error": f"accion inválida: {accion!r} (debe ser 'agregar', 'eliminar' o 'cambiar_cantidad')."}


def modificar_cotizacion(
    repo: RepositorioBase, contexto: ContextoEjecucion, tipo_entrega: str = None, direccion_entrega: str = None
) -> dict:
    if not tipo_entrega:
        return {"error": "No hay nada que modificar: se requiere al menos tipo_entrega."}
    return cotizaciones_service.cambiar_tipo_entrega(repo, contexto.id_conversacion, tipo_entrega, direccion_entrega)


def cancelar_cotizacion(repo: RepositorioBase, contexto: ContextoEjecucion) -> dict:
    return cotizaciones_service.cancelar_cotizacion(repo, contexto.id_conversacion)


def generar_pdf(repo: RepositorioBase, contexto: ContextoEjecucion) -> dict:
    return cotizaciones_service.generar_pdf(repo, contexto.id_conversacion)


def solicitar_confirmacion_cotizacion(repo: RepositorioBase, contexto: ContextoEjecucion) -> dict:
    return cotizaciones_service.solicitar_confirmacion(repo, contexto.id_conversacion)


def escalar_a_humano(repo: RepositorioBase, contexto: ContextoEjecucion, tipo: str, motivo: str, resumen: str) -> dict:
    conversacion = conversaciones_service.obtener(repo, contexto.id_conversacion)
    id_cotizacion_activa = (conversacion or {}).get("id_cotizacion_activa") or None
    caso = casos_service.crear_caso(
        repo, contexto.id_cliente, contexto.id_conversacion, id_cotizacion_activa, tipo, motivo, resumen
    )
    conversaciones_service.actualizar_estado_agente(repo, contexto.id_conversacion, "pausado")
    notificaciones_service.notificar_administradores(
        repo, f"Escalamiento ({tipo}) del cliente {contexto.id_cliente}: {motivo}. Caso {caso['id_caso']}."
    )
    return {"caso": caso}
