"""Ciclo de vida de la conversación: identidad, estado del agente, y el sobre JSON de
resumen_contexto (resumen derivado + confirmación pendiente del administrador).

Es el único módulo que interpreta el contenido de la columna `resumen_contexto`: el resto del
backend pasa siempre por estas funciones, nunca parsea ese JSON directamente.
"""
import json
from typing import Optional

from domain import tablas
from domain.enums import EstadoAgente
from services import fechas_utils, mensajes_service
from storage.base_repo import RepositorioBase

_ENVOLTURA_VACIA = {"resumen": "", "confirmacion_pendiente": None}


def _parsear_envoltura(resumen_contexto: Optional[str]) -> dict:
    if not resumen_contexto:
        return dict(_ENVOLTURA_VACIA)
    try:
        datos = json.loads(resumen_contexto)
        if not isinstance(datos, dict):
            return dict(_ENVOLTURA_VACIA)
        return {"resumen": datos.get("resumen", ""), "confirmacion_pendiente": datos.get("confirmacion_pendiente")}
    except (json.JSONDecodeError, TypeError):
        return dict(_ENVOLTURA_VACIA)


def _serializar_envoltura(envoltura: dict) -> str:
    return json.dumps(envoltura, ensure_ascii=False)


def obtener_o_crear(repo: RepositorioBase, telefono: str, tipo_interlocutor: str, id_interlocutor: str) -> dict:
    existente = repo.obtener_por_id(tablas.CONVERSACIONES, "telefono", telefono)
    if existente:
        return existente
    ahora = fechas_utils.ahora_str()
    return repo.insertar(tablas.CONVERSACIONES, "id_conversacion", {
        "tipo_interlocutor": tipo_interlocutor,
        "id_interlocutor": id_interlocutor,
        "telefono": telefono,
        "estado_agente": EstadoAgente.ACTIVO.value,
        "id_caso_activo": None,
        "id_cotizacion_activa": None,
        "resumen_contexto": _serializar_envoltura(_ENVOLTURA_VACIA),
        "previous_interaction_id": None,
        "fecha_ultimo_mensaje": ahora,
        "fecha_pausa": None,
        "fecha_reactivacion": None,
    })


def obtener(repo: RepositorioBase, id_conversacion: str) -> Optional[dict]:
    return repo.obtener_por_id(tablas.CONVERSACIONES, "id_conversacion", id_conversacion)


def actualizar_fecha_ultimo_mensaje(repo: RepositorioBase, id_conversacion: str) -> dict:
    return repo.actualizar(
        tablas.CONVERSACIONES, "id_conversacion", id_conversacion, {"fecha_ultimo_mensaje": fechas_utils.ahora_str()}
    )


def actualizar_estado_agente(
    repo: RepositorioBase, id_conversacion: str, estado_agente: str, notas: Optional[str] = None
) -> dict:
    cambios = {"estado_agente": estado_agente}
    if estado_agente == EstadoAgente.PAUSADO.value:
        cambios["fecha_pausa"] = fechas_utils.ahora_str()
    elif estado_agente == EstadoAgente.ACTIVO.value:
        cambios["fecha_reactivacion"] = fechas_utils.ahora_str()
    return repo.actualizar(tablas.CONVERSACIONES, "id_conversacion", id_conversacion, cambios)


def actualizar_activos(
    repo: RepositorioBase, id_conversacion: str, id_caso_activo: Optional[str] = None, id_cotizacion_activa: Optional[str] = None
) -> dict:
    """Solo pasa las claves distintas de None; para limpiar un activo se pasa "" explícitamente."""
    cambios = {}
    if id_caso_activo is not None:
        cambios["id_caso_activo"] = id_caso_activo
    if id_cotizacion_activa is not None:
        cambios["id_cotizacion_activa"] = id_cotizacion_activa
    return repo.actualizar(tablas.CONVERSACIONES, "id_conversacion", id_conversacion, cambios)


def actualizar_previous_interaction_id(repo: RepositorioBase, id_conversacion: str, valor: str) -> dict:
    return repo.actualizar(tablas.CONVERSACIONES, "id_conversacion", id_conversacion, {"previous_interaction_id": valor})


def limpiar_previous_interaction_id(repo: RepositorioBase, id_conversacion: str) -> dict:
    """Fuerza que el próximo mensaje entre por el camino de "paquete de recuperación"."""
    return actualizar_previous_interaction_id(repo, id_conversacion, "")


def resumen_texto(conversacion: dict) -> str:
    return _parsear_envoltura(conversacion.get("resumen_contexto")).get("resumen", "")


def obtener_confirmacion_pendiente(conversacion: dict) -> Optional[dict]:
    return _parsear_envoltura(conversacion.get("resumen_contexto")).get("confirmacion_pendiente")


def guardar_confirmacion_pendiente(repo: RepositorioBase, conversacion: dict, confirmacion_pendiente: dict) -> dict:
    envoltura = _parsear_envoltura(conversacion.get("resumen_contexto"))
    envoltura["confirmacion_pendiente"] = confirmacion_pendiente
    return repo.actualizar(
        tablas.CONVERSACIONES, "id_conversacion", conversacion["id_conversacion"],
        {"resumen_contexto": _serializar_envoltura(envoltura)},
    )


def limpiar_confirmacion_pendiente(repo: RepositorioBase, conversacion: dict) -> dict:
    return guardar_confirmacion_pendiente(repo, conversacion, None)


def actualizar_resumen_automatico(repo: RepositorioBase, conversacion: dict, n_mensajes: int = 6) -> dict:
    """Deriva el resumen concatenando/truncando los últimos mensajes públicos, sin llamar a un LLM.
    Preserva la confirmacion_pendiente actual del sobre (no la toca)."""
    mensajes = mensajes_service.ultimos_mensajes_publicos(repo, conversacion["id_conversacion"], n_mensajes)
    lineas = [f"{m['origen']}: {m['contenido']}" for m in mensajes]
    resumen = " | ".join(lineas)[-2000:]
    envoltura = _parsear_envoltura(conversacion.get("resumen_contexto"))
    envoltura["resumen"] = resumen
    return repo.actualizar(
        tablas.CONVERSACIONES, "id_conversacion", conversacion["id_conversacion"],
        {"resumen_contexto": _serializar_envoltura(envoltura)},
    )


def buscar(repo: RepositorioBase, id_conversacion: str = None, telefono: str = None) -> list[dict]:
    if id_conversacion:
        encontrada = obtener(repo, id_conversacion)
        return [encontrada] if encontrada else []
    if telefono:
        encontrada = repo.obtener_por_id(tablas.CONVERSACIONES, "telefono", telefono)
        return [encontrada] if encontrada else []
    return repo.listar(tablas.CONVERSACIONES)
