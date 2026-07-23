import json
import time

import streamlit as st
from google import genai
from google.genai import types

from schemas import DecisionFaq, Intencion, RespuestaLLM

NOMBRE_MODELO = "gemini-3.5-flash-lite"

INTENCIONES_VALIDAS = ", ".join(i.value for i in Intencion)

INSTRUCCIONES = f"""Eres un chatbot de asistencia para clientes de la Panadería La Espiga Dorada.
Responde SIEMPRE apoyándote en la información de negocio dada abajo en formato JSON.
Si la pregunta no se puede responder con esa información, usa la intención "pregunta_desconocida"
y sugiere contacto humano por WhatsApp.

Responde de forma muy amable y servicial en español. Igualmente tienes permitido actuar tambien como vendedor
ofreciendo, destacando y sugiriendo nuestros servicios y productos, pero siempre dejando claro que las compras 
y pedidos deber hacerse contactandoce con nosotros y no por medio del chat.

Clasifica cada mensaje del usuario en una de estas intenciones: {INTENCIONES_VALIDAS}.

"""

INSTRUCCIONES_DECISION_FAQ = """Administras el registro de preguntas frecuentes (FAQ) de una panadería.
Se te da una pregunta nueva de un usuario junto con la respuesta que se le dio, y la lista de
preguntas ya registradas en la FAQ (con su respuesta actual) para la misma categoría.

Decide:
- es_nueva=false e indice_coincidencia=<índice> si la pregunta nueva es, en esencia, la misma
  pregunta que una ya registrada (aunque esté redactada distinto).
- es_nueva=true (indice_coincidencia=null) si la pregunta nueva es distinta, o es más específica/
  puntual sobre un aspecto particular que amerita registrarse como una pregunta frecuente aparte.
- Si es_nueva=false, decide también actualizar_respuesta=true solo si la respuesta nueva es más
  completa que la respuesta ya registrada para esa pregunta; si la registrada ya está bien,
  usa actualizar_respuesta=false."""


@st.cache_resource
def obtener_cliente() -> genai.Client:
    return genai.Client(api_key=st.secrets["GEMINI_API_KEY"])


def construir_prompt_sistema(conocimiento: dict, historial_reciente: list[dict]) -> str:
    partes = [INSTRUCCIONES, "\n\nBase de conocimiento del negocio (JSON):\n" + json.dumps(conocimiento, ensure_ascii=False)]

    if historial_reciente:
        partes.append("\n\nÚltimas interacciones de esta conversación (para contexto):")
        for mensaje in historial_reciente:
            partes.append(f"Pregunta: {mensaje['contenido']}\nRespuesta: {mensaje['respuesta_generada']}")

    return "\n".join(partes)


def _respuesta_fallback(detalle_error: str) -> RespuestaLLM:
    return RespuestaLLM(
        intencion_detectada=Intencion.PREGUNTA_DESCONOCIDA,
        confianza_intencion=0.0,
        respuesta_generada=(
            "Tuvimos un problema técnico para responder tu pregunta. "
            "Por favor contáctanos por WhatsApp al 55 0000 4826."
        ),
        fuentes_consultadas=[],
        requiere_atencion_humana=True,
        informacion_faltante=[detalle_error],
    )


def consultar_llm(
    mensaje_usuario: str, conocimiento: dict, historial_reciente: list[dict]
) -> tuple[RespuestaLLM, int, bool, str]:
    inicio = time.perf_counter()
    try:
        cliente = obtener_cliente()
        prompt_sistema = construir_prompt_sistema(conocimiento, historial_reciente)
        respuesta = cliente.models.generate_content(
            model=NOMBRE_MODELO,
            contents=mensaje_usuario,
            config=types.GenerateContentConfig(
                system_instruction=prompt_sistema,
                response_mime_type="application/json",
                response_schema=RespuestaLLM,
            ),
        )
        tiempo_ms = int((time.perf_counter() - inicio) * 1000)
        return respuesta.parsed, tiempo_ms, False, ""
    except Exception as exc:  # noqa: BLE001 - se registra en auditoria, no se relanza
        tiempo_ms = int((time.perf_counter() - inicio) * 1000)
        return _respuesta_fallback(str(exc)), tiempo_ms, True, str(exc)


def evaluar_decision_faq(
    pregunta_nueva: str, respuesta_nueva: str, existentes: list[tuple[str, str]]
) -> DecisionFaq:
    if not existentes:
        return DecisionFaq(es_nueva=True, indice_coincidencia=None, actualizar_respuesta=False)

    try:
        cliente = obtener_cliente()
        lista_existentes = "\n".join(
            f"{i}. Pregunta: {pregunta}\n   Respuesta actual: {respuesta}"
            for i, (pregunta, respuesta) in enumerate(existentes)
        )
        contenido = (
            f"Pregunta nueva: {pregunta_nueva}\n"
            f"Respuesta nueva: {respuesta_nueva}\n\n"
            f"Preguntas ya registradas en la FAQ:\n{lista_existentes}"
        )
        respuesta = cliente.models.generate_content(
            model=NOMBRE_MODELO,
            contents=contenido,
            config=types.GenerateContentConfig(
                system_instruction=INSTRUCCIONES_DECISION_FAQ,
                response_mime_type="application/json",
                response_schema=DecisionFaq,
            ),
        )
        return respuesta.parsed
    except Exception:  # noqa: BLE001 - no debe romper el flujo de chat
        return DecisionFaq(es_nueva=True, indice_coincidencia=None, actualizar_respuesta=False)
