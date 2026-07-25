"""Construye el `input` textual enviado a Gemini: contexto de negocio + mensaje del usuario.

Dos variantes (sección 19 del documento de planeación):
- normal: cuando ya hay previous_interaction_id (Gemini conserva el historial), solo se envía el
  contexto de negocio actualizado (resumen, cotización/caso activos) + el mensaje nuevo.
- recuperación: al iniciar o reiniciar una cadena (primer mensaje, o justo tras una reactivación),
  se añade el paquete completo: resumen del caso, cotización relacionada, última respuesta
  humana, nota de reactivación y los últimos mensajes públicos.
"""
import json
from typing import Optional

from services import conversaciones_service, fechas_utils


def construir_input_normal(
    mensaje: str,
    conversacion: dict,
    cotizacion_activa: Optional[dict],
    caso_activo: Optional[dict],
) -> str:
    contexto = {
        "fecha_hora_actual": fechas_utils.ahora_str(),
        "identidad": {
            "telefono": conversacion.get("telefono"),
            "tipo_interlocutor": conversacion.get("tipo_interlocutor"),
        },
        "estado_agente": conversacion.get("estado_agente"),
        "resumen_contexto": conversaciones_service.resumen_texto(conversacion),
        "cotizacion_activa": cotizacion_activa,
        "caso_activo": caso_activo,
    }
    return json.dumps({"contexto": contexto, "mensaje_usuario": mensaje}, ensure_ascii=False, default=str)


def construir_input_recuperacion(
    mensaje: str,
    conversacion: dict,
    caso: Optional[dict],
    cotizacion: Optional[dict],
    ultima_respuesta_humana: Optional[dict],
    ultimos_mensajes: list[dict],
) -> str:
    contexto = {
        "fecha_hora_actual": fechas_utils.ahora_str(),
        "identidad": {
            "telefono": conversacion.get("telefono"),
            "tipo_interlocutor": conversacion.get("tipo_interlocutor"),
        },
        "resumen_caso_anterior": (caso or {}).get("resumen"),
        "estado_caso_actual": (caso or {}).get("estado"),
        "nota_reactivacion": (caso or {}).get("nota_reactivacion"),
        "cotizacion_relacionada": cotizacion,
        "ultima_respuesta_humana": ultima_respuesta_humana,
        "ultimos_mensajes": ultimos_mensajes,
    }
    return json.dumps({"contexto_recuperacion": contexto, "mensaje_usuario": mensaje}, ensure_ascii=False, default=str)
