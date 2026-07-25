"""Bucle principal del agente: recibe un mensaje entrante y devuelve el texto a enviar (o None
si el agente está pausado y no debe responder).
"""
import json
import logging
from typing import Optional

import config
from domain.contexto import ContextoEjecucion
from domain.enums import EstadoAgente, TipoCaso, TipoInterlocutor
from integrations import gemini_client
from integrations.errores import ErrorGemini
from llm import contexto as llm_contexto
from llm import prompt_admin, prompt_cliente
from orchestrator import bloqueo_conversacion, confirmacion
from services import (
    administradores_service,
    auditoria_service,
    casos_service,
    clientes_service,
    conversaciones_service,
    cotizaciones_service,
    mensajes_service,
    notificaciones_service,
)
from storage.base_repo import RepositorioBase
from tools import registry as tools_registry

logger = logging.getLogger(__name__)

_MENSAJE_ERROR_TECNICO = "Tuve un problema técnico al procesar tu mensaje. Por favor, intenta de nuevo en un momento."
_MENSAJE_MAX_ITERACIONES = "Tu solicitud requiere revisión adicional; un miembro de nuestro equipo te contactará en breve."


def _cotizacion_activa_dict(repo: RepositorioBase, conversacion: dict) -> Optional[dict]:
    id_activa = conversacion.get("id_cotizacion_activa")
    if not id_activa:
        return None
    return cotizaciones_service.obtener_con_detalle(repo, id_activa)


def _caso_activo_dict(repo: RepositorioBase, conversacion: dict) -> Optional[dict]:
    id_caso = conversacion.get("id_caso_activo")
    if not id_caso:
        return None
    return casos_service.obtener(repo, id_caso)


def _ultima_respuesta_humana(repo: RepositorioBase, conversacion: dict) -> Optional[dict]:
    for mensaje in reversed(mensajes_service.historial_completo(repo, conversacion["id_conversacion"])):
        if mensaje["origen"] == TipoInterlocutor.ADMINISTRADOR.value:
            return mensaje
    return None


def _preparar_turno_normal(repo: RepositorioBase, conversacion: dict, contenido: str) -> tuple:
    previous_interaction_id = conversacion.get("previous_interaction_id") or None
    modo_recuperacion = not previous_interaction_id
    if modo_recuperacion:
        input_inicial = llm_contexto.construir_input_recuperacion(
            contenido, conversacion,
            _caso_activo_dict(repo, conversacion),
            _cotizacion_activa_dict(repo, conversacion),
            _ultima_respuesta_humana(repo, conversacion),
            mensajes_service.ultimos_mensajes_publicos(repo, conversacion["id_conversacion"], config.ULTIMOS_MENSAJES_RECUPERACION),
        )
    else:
        input_inicial = llm_contexto.construir_input_normal(
            contenido, conversacion,
            _cotizacion_activa_dict(repo, conversacion),
            _caso_activo_dict(repo, conversacion),
        )
    return input_inicial, previous_interaction_id, modo_recuperacion


def _resolver_confirmacion_pendiente(repo: RepositorioBase, conversacion: dict, contenido: str, contexto: ContextoEjecucion) -> tuple:
    pendiente = conversaciones_service.obtener_confirmacion_pendiente(conversacion)
    nombre, argumentos, call_id = pendiente["herramienta"], pendiente["argumentos"], pendiente["call_id"]

    if confirmacion.es_afirmativo(contenido):
        resultado_tool = tools_registry.dispatch(tools_registry.TOOL_META_ADMIN, nombre, argumentos, repo, contexto)
        auditoria_service.registrar(repo, conversacion["id_conversacion"], "resultado_funcion", herramienta=nombre, salida_min=resultado_tool)
    else:
        resultado_tool = {"no_confirmada": contenido}
        auditoria_service.registrar(repo, conversacion["id_conversacion"], "cambio_estado", herramienta=nombre, salida_min="descartada_por_administrador")

    conversaciones_service.limpiar_confirmacion_pendiente(repo, conversacion)
    input_inicial = [{
        "type": "function_result", "name": nombre, "call_id": call_id,
        "result": [{"type": "text", "text": json.dumps(resultado_tool, ensure_ascii=False, default=str)}],
    }]
    return input_inicial, pendiente["previous_interaction_id"], False


def procesar_mensaje_entrante(
    repo: RepositorioBase, telefono: str, contenido: str, tipo_contenido: str = "texto", archivo_url: str = None
) -> Optional[str]:
    """Serializa por teléfono (ver orchestrator/bloqueo_conversacion.py): dos mensajes casi
    simultáneos del mismo número corren en hilos distintos (BackgroundTasks de FastAPI) y sin este
    lock competirían por la misma conversación. Otros teléfonos no se ven afectados."""
    try:
        with bloqueo_conversacion.turno_exclusivo(telefono):
            return _procesar_mensaje_entrante(repo, telefono, contenido, tipo_contenido, archivo_url)
    except TimeoutError:
        logger.warning("No se pudo adquirir el lock de conversación para %s a tiempo.", telefono)
        return _MENSAJE_ERROR_TECNICO


def _procesar_mensaje_entrante(
    repo: RepositorioBase, telefono: str, contenido: str, tipo_contenido: str = "texto", archivo_url: str = None
) -> Optional[str]:
    admin = administradores_service.es_administrador(repo, telefono)
    if admin:
        modo = TipoInterlocutor.ADMINISTRADOR.value
        id_interlocutor = admin["id_administrador"]
        id_cliente = None
    else:
        modo = TipoInterlocutor.CLIENTE.value
        cliente = clientes_service.obtener_o_crear_por_telefono(repo, telefono)
        id_interlocutor = cliente["id_cliente"]
        id_cliente = cliente["id_cliente"]

    conversacion = conversaciones_service.obtener_o_crear(repo, telefono, modo, id_interlocutor)
    mensajes_service.guardar_mensaje(repo, conversacion["id_conversacion"], modo, contenido, tipo_contenido, archivo_url)

    if conversacion["estado_agente"] == EstadoAgente.PAUSADO.value:
        conversaciones_service.actualizar_fecha_ultimo_mensaje(repo, conversacion["id_conversacion"])
        notificaciones_service.notificar_administradores(
            repo, f"Nuevo mensaje de {telefono} mientras el agente está pausado: {contenido}"
        )
        return None

    contexto = ContextoEjecucion(
        id_conversacion=conversacion["id_conversacion"], tipo_interlocutor=modo, telefono=telefono,
        id_cliente=id_cliente, id_administrador=admin["id_administrador"] if admin else None,
    )
    tool_meta = tools_registry.TOOL_META_ADMIN if modo == TipoInterlocutor.ADMINISTRADOR.value else tools_registry.TOOL_META_CLIENTE

    tiene_confirmacion_pendiente = (
        modo == TipoInterlocutor.ADMINISTRADOR.value
        and conversaciones_service.obtener_confirmacion_pendiente(conversacion) is not None
    )
    if tiene_confirmacion_pendiente:
        input_actual, previous_interaction_id, modo_recuperacion = _resolver_confirmacion_pendiente(
            repo, conversacion, contenido, contexto
        )
        conversacion = conversaciones_service.obtener(repo, conversacion["id_conversacion"])
    else:
        input_actual, previous_interaction_id, modo_recuperacion = _preparar_turno_normal(repo, conversacion, contenido)

    prompt_modulo = prompt_admin if modo == TipoInterlocutor.ADMINISTRADOR.value else prompt_cliente
    system_instruction = prompt_modulo.construir_system_instruction(modo_recuperacion)
    tools_gemini = tools_registry.construir_tools_gemini(tool_meta)

    mensaje_final = None
    for _ in range(config.MAX_LLM_ITERACIONES):
        try:
            logger.info("Conversación %s: llamando a Gemini (previous_interaction_id=%s)", conversacion["id_conversacion"], previous_interaction_id)
            resultado = gemini_client.crear_interaccion(input_actual, tools_gemini, system_instruction, previous_interaction_id)
        except ErrorGemini as e:
            auditoria_service.registrar(repo, conversacion["id_conversacion"], "error", modelo=config.MODEL_ID, error=str(e))
            mensaje_final = _MENSAJE_ERROR_TECNICO
            break

        logger.info(
            "Conversación %s: Gemini respondió (function_calls=%d)",
            conversacion["id_conversacion"], len(resultado.pasos_function_call),
        )
        auditoria_service.registrar(
            repo, conversacion["id_conversacion"], "llamada_llm", modelo=config.MODEL_ID,
            entrada_min=input_actual, salida_min=resultado.output_text,
        )
        conversaciones_service.actualizar_previous_interaction_id(repo, conversacion["id_conversacion"], resultado.id)
        previous_interaction_id = resultado.id

        if not resultado.pasos_function_call:
            mensaje_final = resultado.output_text or ""
            break

        function_results = []
        turno_en_espera_de_confirmacion = False
        for paso in resultado.pasos_function_call:
            nombre, argumentos, call_id = paso["name"], paso["arguments"], paso["call_id"]
            auditoria_service.registrar(
                repo, conversacion["id_conversacion"], "function_call", herramienta=nombre, entrada_min=argumentos
            )

            if modo == TipoInterlocutor.ADMINISTRADOR.value and tools_registry.es_escritura(tool_meta, nombre):
                pregunta = confirmacion.construir_mensaje_confirmacion(nombre, argumentos)
                conversacion = conversaciones_service.guardar_confirmacion_pendiente(repo, conversacion, {
                    "herramienta": nombre, "argumentos": argumentos, "call_id": call_id,
                    "previous_interaction_id": resultado.id,
                })
                mensajes_service.guardar_mensaje(repo, conversacion["id_conversacion"], "agente", pregunta)
                conversaciones_service.actualizar_resumen_automatico(repo, conversacion)
                conversaciones_service.actualizar_fecha_ultimo_mensaje(repo, conversacion["id_conversacion"])
                turno_en_espera_de_confirmacion = True
                break

            resultado_tool = tools_registry.dispatch(tool_meta, nombre, argumentos, repo, contexto)
            auditoria_service.registrar(
                repo, conversacion["id_conversacion"], "resultado_funcion", herramienta=nombre, salida_min=resultado_tool
            )
            function_results.append({
                "type": "function_result", "name": nombre, "call_id": call_id,
                "result": [{"type": "text", "text": json.dumps(resultado_tool, ensure_ascii=False, default=str)}],
            })

        if turno_en_espera_de_confirmacion:
            return pregunta

        input_actual = function_results
    else:
        auditoria_service.registrar(repo, conversacion["id_conversacion"], "error", error="max_iteraciones")
        conversacion_actual = conversaciones_service.obtener(repo, conversacion["id_conversacion"])
        casos_service.crear_caso(
            repo, contexto.id_cliente, conversacion["id_conversacion"],
            conversacion_actual.get("id_cotizacion_activa") or None, TipoCaso.OTRO.value,
            "Se alcanzó el máximo de iteraciones del agente sin llegar a una respuesta final.",
            "Revisar la conversación: el agente no logró completar la solicitud automáticamente.",
        )
        conversaciones_service.actualizar_estado_agente(repo, conversacion["id_conversacion"], EstadoAgente.PAUSADO.value)
        mensaje_final = _MENSAJE_MAX_ITERACIONES

    mensajes_service.guardar_mensaje(repo, conversacion["id_conversacion"], "agente", mensaje_final)
    conversacion_final = conversaciones_service.obtener(repo, conversacion["id_conversacion"])
    conversaciones_service.actualizar_resumen_automatico(repo, conversacion_final)
    conversaciones_service.actualizar_fecha_ultimo_mensaje(repo, conversacion["id_conversacion"])
    return mensaje_final
