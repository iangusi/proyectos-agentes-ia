"""Wrapper sobre el SDK google-genai para llamar a Gemini con salida estructurada (JSON mode)."""
import json
from typing import Optional

from google import genai
from google.genai import types

import config
from llm.schema import RespuestaLLM

_client: Optional[genai.Client] = None


def _get_client() -> genai.Client:
    global _client
    if _client is None:
        _client = genai.Client(api_key=config.GEMINI_API_KEY)
    return _client


def _formatear_historial(historial: list[dict]) -> str:
    if not historial:
        return "(sin mensajes previos)"
    lineas = []
    for m in historial:
        quien = "Usuario" if m.get("rol") == "usuario" else "Agente"
        lineas.append(f"{quien}: {m.get('texto', '')}")
    return "\n".join(lineas)


def generar_respuesta(
    rol: str,
    contexto: dict,
    historial: list[dict],
    mensaje_usuario: Optional[str],
) -> RespuestaLLM:
    """Llama a Gemini con el rol, el contexto de la operación e historial, y devuelve RespuestaLLM.

    `mensaje_usuario` es None cuando este turno es una continuación interna del bucle (ej. tras
    ejecutar una consulta de solo lectura) y no hay un mensaje nuevo del usuario que procesar.
    """
    partes = [
        rol,
        "\n## Historial público reciente\n" + _formatear_historial(historial),
        "\n## Contexto de la operación actual (JSON)\n" + json.dumps(contexto, ensure_ascii=False, indent=2, default=str),
    ]
    if mensaje_usuario is not None:
        partes.append("\n## Nuevo mensaje del usuario\n" + mensaje_usuario)
    else:
        partes.append(
            "\n## Nota\nNo hay un mensaje nuevo del usuario en este turno: continúa procesando la "
            "operación con base en los resultados_herramientas más recientes del contexto anterior."
        )
    contenido = "\n".join(partes)

    respuesta = _get_client().models.generate_content(
        model=config.MODEL_ID,
        contents=contenido,
        config=types.GenerateContentConfig(
            response_mime_type="application/json",
            response_schema=RespuestaLLM,
        ),
    )
    return RespuestaLLM.model_validate_json(respuesta.text)
