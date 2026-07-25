"""Wrapper sobre la Interactions API de google-genai (client.interactions.create).

Homogeniza la respuesta del SDK a ResultadoInteraccion para que el resto del backend no dependa
de la forma exacta de los objetos Interaction/Step del SDK, y traduce cualquier fallo (SDK, red,
credenciales) a ErrorGemini.
"""
from dataclasses import dataclass, field
from typing import Any, Optional, Union

import config
from integrations.errores import ErrorGemini

_client: Optional[Any] = None


@dataclass
class ResultadoInteraccion:
    id: str
    output_text: Optional[str]
    pasos_function_call: list[dict] = field(default_factory=list)


def _get_client():
    global _client
    if _client is None:
        try:
            from google import genai
            from google.genai import types
            _client = genai.Client(
                api_key=config.GEMINI_API_KEY,
                http_options=types.HttpOptions(timeout=int(config.TIMEOUT_GEMINI_SEGUNDOS * 1000)),
            )
        except Exception as e:
            raise ErrorGemini(f"No se pudo inicializar el cliente de Gemini: {e}") from e
    return _client


def _extraer_pasos_function_call(interaction: Any) -> list[dict]:
    pasos = []
    for paso in getattr(interaction, "steps", None) or []:
        if getattr(paso, "type", None) == "function_call":
            pasos.append({
                "name": paso.name,
                "arguments": dict(paso.arguments) if paso.arguments else {},
                "call_id": paso.id,
            })
    return pasos


def crear_interaccion(
    input: Union[str, list[dict]],
    tools: list[dict],
    system_instruction: str,
    previous_interaction_id: Optional[str] = None,
) -> ResultadoInteraccion:
    """Llama a la Interactions API y homogeniza la respuesta.

    `tools` y `system_instruction` son interaction-scoped (deben redeclararse en cada llamada,
    incluso cuando se continúa con previous_interaction_id).
    """
    cliente = _get_client()
    try:
        interaction = cliente.interactions.create(
            model=config.MODEL_ID,
            input=input,
            tools=tools,
            system_instruction=system_instruction,
            previous_interaction_id=previous_interaction_id,
            store=True,
        )
    except ErrorGemini:
        raise
    except Exception as e:
        raise ErrorGemini(f"Fallo al llamar a Gemini (Interactions API): {e}") from e

    return ResultadoInteraccion(
        id=interaction.id,
        output_text=getattr(interaction, "output_text", None),
        pasos_function_call=_extraer_pasos_function_call(interaction),
    )
