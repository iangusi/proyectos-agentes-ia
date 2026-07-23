"""Bucle principal del agente: recibe un mensaje del usuario y devuelve la respuesta a mostrar."""
from typing import Optional

import config
from llm import gemini_client, prompt
from orchestrator import confirmacion, operaciones_repo
from orchestrator.operacion_state import Operacion
from services import fechas_utils
from storage import json_store as store
from tools import registry as tools_registry


def _guardar_mensaje_publico(id_usuario: int, rol: str, texto: str, id_operacion: str) -> None:
    store.insertar(config.HISTORIAL_PUBLICO_PATH, "id_mensaje", {
        "id_usuario": id_usuario,
        "rol": rol,
        "texto": texto,
        "id_operacion": id_operacion,
    })


def _ultimos_mensajes(id_usuario: int, n: int) -> list:
    mensajes = store.listar(config.HISTORIAL_PUBLICO_PATH, id_usuario=id_usuario)
    return mensajes[-n:]


def historial_de_usuario(id_usuario: int) -> list:
    """Historial público completo de un usuario, para mostrar en la UI."""
    return store.listar(config.HISTORIAL_PUBLICO_PATH, id_usuario=id_usuario)


def manejar_mensaje(id_usuario: int, texto: str) -> str:
    hoy = fechas_utils.hoy_str()
    op = operaciones_repo.obtener_activa(id_usuario)

    # Si hay una operación activa de un día anterior, se archiva como abandonada.
    if op and op.fecha != hoy:
        operaciones_repo.archivar(op)
        op = None

    if op is None:
        op = Operacion.nueva(id_usuario, hoy)
        operaciones_repo.guardar_activa(op)
        operaciones_repo.registrar_evento("operacion_creada", id_usuario, op.id_operacion)

    _guardar_mensaje_publico(id_usuario, "usuario", texto, op.id_operacion)
    operaciones_repo.registrar_evento("mensaje_usuario", id_usuario, op.id_operacion, texto)

    esperando_confirmacion = (
        bool(op.requiere_confirmacion) and not op.confirmada and op.accion_propuesta is not None
    )
    mensaje_para_llm: Optional[str] = texto

    if esperando_confirmacion:
        # Este mensaje responde a una confirmación pendiente, no es un turno nuevo para el LLM.
        mensaje_para_llm = None
        accion = op.accion_propuesta or {}
        nombre = accion.get("nombre_funcion")
        params = tools_registry.traducir_parametros(nombre, accion.get("parametros") or {})
        descripcion = tools_registry.describir_llamada(nombre, params)

        if confirmacion.es_afirmativo(texto):
            resultado = tools_registry.dispatch(nombre, params)
            op.resultados_herramientas.append({"accion": descripcion, "resultado": resultado})
            operaciones_repo.registrar_evento(
                "tool_exec", id_usuario, op.id_operacion, {"accion": descripcion, "resultado": resultado}
            )
        else:
            op.resultados_herramientas.append({"accion": descripcion, "resultado": {"no_confirmada": texto}})
            operaciones_repo.registrar_evento("confirmacion_respuesta", id_usuario, op.id_operacion, texto)

        op.accion_propuesta = None
        op.requiere_confirmacion = False
        op.confirmada = False

    for _ in range(config.MAX_LLM_ITERACIONES):
        payload = op.payload_para_llm()
        try:
            respuesta = gemini_client.generar_respuesta(
                rol=prompt.build_rol(),
                contexto=payload,
                historial=_ultimos_mensajes(id_usuario, config.HISTORIAL_PUBLICO_MAX_MENSAJES),
                mensaje_usuario=mensaje_para_llm,
            )
        except Exception as e:
            op.estado_flujo = "error"
            operaciones_repo.guardar_activa(op)
            msg = "Tuve un problema técnico al procesar tu solicitud. ¿Podrías intentarlo de nuevo?"
            _guardar_mensaje_publico(id_usuario, "agente", msg, op.id_operacion)
            operaciones_repo.registrar_evento("error", id_usuario, op.id_operacion, str(e))
            return msg

        mensaje_para_llm = None  # solo se envía una vez por turno externo
        op.aplicar_respuesta_llm(respuesta)
        operaciones_repo.registrar_evento(
            "llm_call", id_usuario, op.id_operacion,
            {"request": payload, "response": respuesta.model_dump(mode="json")},
        )

        accion = op.accion_propuesta or {}
        tipo = accion.get("tipo")

        if tipo == "mandar_mensaje":
            msg = accion.get("mensaje") or ""
            _guardar_mensaje_publico(id_usuario, "agente", msg, op.id_operacion)
            operaciones_repo.registrar_evento("mensaje_agente", id_usuario, op.id_operacion, msg)
            op.accion_propuesta = None
            if op.estado_flujo in ("completado", "cancelado"):
                operaciones_repo.archivar(op)
            else:
                operaciones_repo.guardar_activa(op)
            return msg

        nombre = accion.get("nombre_funcion")
        if not nombre:
            op.estado_flujo = "error"
            operaciones_repo.guardar_activa(op)
            msg = "No logré entender qué acción realizar. ¿Puedes reformular tu solicitud?"
            _guardar_mensaje_publico(id_usuario, "agente", msg, op.id_operacion)
            operaciones_repo.registrar_evento(
                "error", id_usuario, op.id_operacion, "accion_propuesta sin nombre_funcion"
            )
            return msg

        params = tools_registry.traducir_parametros(nombre, accion.get("parametros") or {})

        if tools_registry.es_escritura(nombre):
            # No se ejecuta todavía: se arma el gate de confirmación y se le pregunta al usuario.
            op.requiere_confirmacion = True
            op.confirmada = False
            pregunta = confirmacion.construir_mensaje_confirmacion(nombre, params)
            _guardar_mensaje_publico(id_usuario, "agente", pregunta, op.id_operacion)
            operaciones_repo.registrar_evento("confirmacion_solicitada", id_usuario, op.id_operacion, pregunta)
            operaciones_repo.guardar_activa(op)
            return pregunta

        # Herramienta de lectura: se ejecuta de inmediato y el bucle continúa con el resultado.
        resultado = tools_registry.dispatch(nombre, params)
        descripcion = tools_registry.describir_llamada(nombre, params)
        op.resultados_herramientas.append({"accion": descripcion, "resultado": resultado})
        operaciones_repo.registrar_evento(
            "tool_exec", id_usuario, op.id_operacion, {"accion": descripcion, "resultado": resultado}
        )
        op.accion_propuesta = None
        operaciones_repo.guardar_activa(op)

    op.estado_flujo = "error"
    operaciones_repo.guardar_activa(op)
    msg = "No logré completar la solicitud tras varios intentos, ¿puedes reformularla?"
    _guardar_mensaje_publico(id_usuario, "agente", msg, op.id_operacion)
    operaciones_repo.registrar_evento("error", id_usuario, op.id_operacion, "max_iteraciones")
    return msg
