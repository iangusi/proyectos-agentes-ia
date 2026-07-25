"""Herramientas de modo administrador: a diferencia de tools_cliente, los ids de cliente/
conversación/cotización SÍ son parámetros explícitos del LLM (es el propósito de este modo).
"""
from domain.contexto import ContextoEjecucion
from services import casos_service, clientes_service, conversaciones_service, cotizaciones_service
from storage.base_repo import RepositorioBase


def buscar_cliente(repo: RepositorioBase, contexto: ContextoEjecucion, telefono: str = None, nombre: str = None) -> dict:
    return {"clientes": clientes_service.buscar(repo, telefono, nombre)}


def consultar_conversacion(
    repo: RepositorioBase, contexto: ContextoEjecucion, id_conversacion: str = None, telefono: str = None
) -> dict:
    return {"conversaciones": conversaciones_service.buscar(repo, id_conversacion, telefono)}


def consultar_casos(repo: RepositorioBase, contexto: ContextoEjecucion, id_cliente: str = None, estado: str = None) -> dict:
    return {"casos": casos_service.listar_casos(repo, id_cliente, estado)}


def consultar_cotizaciones_cliente(repo: RepositorioBase, contexto: ContextoEjecucion, id_cliente: str) -> dict:
    return {"cotizaciones": cotizaciones_service.consultar_cotizaciones_cliente(repo, id_cliente)}


def modificar_cotizacion(repo: RepositorioBase, contexto: ContextoEjecucion, id_cotizacion: str, cambios: dict) -> dict:
    return cotizaciones_service.modificar_cotizacion_admin(repo, id_cotizacion, cambios or {})


def crear_nueva_version_cotizacion(
    repo: RepositorioBase, contexto: ContextoEjecucion, id_cotizacion: str, cambios: dict = None
) -> dict:
    return cotizaciones_service.crear_nueva_version(repo, id_cotizacion, cambios or {})


def confirmar_cotizacion(repo: RepositorioBase, contexto: ContextoEjecucion, id_cotizacion: str) -> dict:
    return cotizaciones_service.confirmar_cotizacion(repo, id_cotizacion)


def marcar_caso(repo: RepositorioBase, contexto: ContextoEjecucion, id_caso: str, estado: str, nota: str = None) -> dict:
    actualizado = casos_service.marcar_caso(repo, id_caso, estado, nota)
    if actualizado is None:
        return {"error": f"No se encontró el caso {id_caso}."}
    return {"caso": actualizado}


def pausar_agente(repo: RepositorioBase, contexto: ContextoEjecucion, id_conversacion: str, motivo: str = None) -> dict:
    conversacion = conversaciones_service.obtener(repo, id_conversacion)
    if conversacion is None:
        return {"error": f"No se encontró la conversación {id_conversacion}."}
    actualizada = conversaciones_service.actualizar_estado_agente(repo, id_conversacion, "pausado")
    return {"conversacion": actualizada}


def reactivar_agente(repo: RepositorioBase, contexto: ContextoEjecucion, id_conversacion: str, nota: str) -> dict:
    conversacion = conversaciones_service.obtener(repo, id_conversacion)
    if conversacion is None:
        return {"error": f"No se encontró la conversación {id_conversacion}."}

    actualizada = conversaciones_service.actualizar_estado_agente(repo, id_conversacion, "activo")
    conversaciones_service.limpiar_previous_interaction_id(repo, id_conversacion)

    id_caso_activo = conversacion.get("id_caso_activo")
    if id_caso_activo:
        nota_completa = f"Reactivado por administrador {contexto.id_administrador}: {nota}"
        casos_service.anotar_reactivacion(repo, id_caso_activo, nota_completa)

    return {"conversacion": actualizada}
