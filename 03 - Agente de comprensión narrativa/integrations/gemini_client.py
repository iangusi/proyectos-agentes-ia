"""Wrapper sobre google-genai: salida estructurada (JSON schema) y embeddings.

A diferencia del proyecto 02 (Interactions API + function calling nativo), aquí no hay bucle
agéntico: la extracción narrativa y la clasificación de intención del chat son llamadas de salida
estructurada puntuales (mismo patrón de llm/gemini_client.py del proyecto 01:
generate_content + response_schema + model_validate_json), con el manejo de
errores/timeouts/logging al estilo de integrations/ del proyecto 02.

Rotación de API keys: soporta varias cuentas (GOOGLE_API_KEY_1..N en config.GOOGLE_API_KEYS).
Verificado en vivo en la Fase 9: el nivel gratuito de Gemini tiene una cuota DIARIA de 20
solicitudes para gemini-3.5-flash, que se agota fácilmente durante desarrollo/pruebas. Cuando una
clave se queda sin cuota (429 RESOURCE_EXHAUSTED) se rota a la siguiente automáticamente; si TODAS
están sin cuota, el proceso espera y vuelve a intentar el ciclo completo periódicamente, hasta
config.MAX_CICLOS_ESPERA_CUOTA veces — a partir de ahí abandona (ErrorCuotaAgotada) en vez de
bloquear el BackgroundTask indefinidamente, dejando el libro en 'error' y listo para reintentarse
manualmente sin perder el progreso ya persistido (ver pipeline/runner.py::reintentar_procesamiento).
"""
import logging
import time
from typing import Callable, Optional, TypeVar

from pydantic import BaseModel

import config
from integrations.errores import ErrorCuotaAgotada, ErrorGemini

logger = logging.getLogger(__name__)

_clientes: list[Optional[object]] = []
_indice_actual = 0

T = TypeVar("T", bound=BaseModel)
R = TypeVar("R")


def _asegurar_clientes_inicializados() -> None:
    global _clientes
    if not _clientes:
        if not config.GOOGLE_API_KEYS:
            raise ErrorGemini("No hay ninguna GOOGLE_API_KEY (ni GOOGLE_API_KEY_1..N) configurada en el .env")
        _clientes = [None] * len(config.GOOGLE_API_KEYS)


def _obtener_cliente(indice: int):
    _asegurar_clientes_inicializados()
    if _clientes[indice] is None:
        try:
            from google import genai
            from google.genai import types

            _clientes[indice] = genai.Client(
                api_key=config.GOOGLE_API_KEYS[indice],
                http_options=types.HttpOptions(timeout=int(config.TIMEOUT_GEMINI_SEGUNDOS * 1000)),
            )
        except Exception as e:
            raise ErrorGemini(f"No se pudo inicializar el cliente de Gemini (clave #{indice + 1}): {e}") from e
    return _clientes[indice]


def _es_error_cuota(e: Exception) -> bool:
    from google.genai import errors as genai_errors

    return isinstance(e, genai_errors.ClientError) and getattr(e, "code", None) == 429


def _es_error_servidor_transitorio(e: Exception) -> bool:
    from google.genai import errors as genai_errors

    return isinstance(e, genai_errors.ServerError)


class _RespuestaVacia(Exception):
    """Señal interna: Gemini respondió sin `text` (típicamente porque el thinking automático de
    los modelos Gemini 3 se comió todo `max_output_tokens` antes de emitir el JSON, o por un
    bloqueo de seguridad). Nunca escapa de `generar_structured` — `_llamar_con_rotacion` la trata
    como transitoria y reintenta en la misma key antes de rendirse."""


def _describir_respuesta_vacia(respuesta) -> str:
    candidatos = getattr(respuesta, "candidates", None) or []
    candidato = candidatos[0] if candidatos else None
    finish_reason = getattr(candidato, "finish_reason", None) if candidato else None
    safety_ratings = getattr(candidato, "safety_ratings", None) if candidato else None
    prompt_feedback = getattr(respuesta, "prompt_feedback", None)
    partes = [f"finish_reason={finish_reason}"]
    if safety_ratings:
        partes.append(f"safety_ratings={safety_ratings}")
    if prompt_feedback:
        partes.append(f"prompt_feedback={prompt_feedback}")
    return "Gemini no devolvió texto (" + ", ".join(partes) + ")"


def _reparar_mojibake(texto: str) -> str:
    """Repara un mojibake ocasional observado en respuestas reales de Gemini: caracteres
    acentuados emitidos como si sus bytes UTF-8 fueran cada uno un carácter Latin-1 separado
    (p. ej. "ñ" -> "Ã±"). Verificado en vivo con el libro de prueba de la Fase 9 — es un defecto
    de generación del modelo, no de nuestro cliente HTTP (la respuesta cruda del SDK y el
    round-trip contra Supabase se probaron por separado y ambos preservan UTF-8 correctamente).

    Re-codificar como Latin-1 y decodificar como UTF-8 revierte exactamente ese patrón; si el
    texto nunca estuvo mal, esa operación falla (un carácter UTF-8 correcto casi nunca es también
    una secuencia UTF-8 válida al reinterpretarlo byte a byte como Latin-1), y se devuelve el
    texto original sin tocar — nunca corrompe texto que ya estaba bien.
    """
    try:
        return texto.encode("latin-1").decode("utf-8")
    except (UnicodeEncodeError, UnicodeDecodeError):
        return texto


def _llamar_con_rotacion(construir_llamada: Callable[[object], R]) -> R:
    """Ejecuta `construir_llamada(cliente)`, rotando de API key ante 429 (cuota) y reintentando
    con backoff exponencial ante 5xx (transitorio de servidor) en la MISMA key. Si un ciclo
    completo por todas las keys termina sin éxito (todas sin cuota), espera
    config.ESPERA_CUOTA_AGOTADA_SEGUNDOS y repite, hasta config.MAX_CICLOS_ESPERA_CUOTA veces —
    cada espera se loguea, y al agotar el límite lanza ErrorCuotaAgotada en vez de seguir
    bloqueando para siempre."""
    global _indice_actual
    _asegurar_clientes_inicializados()
    n = len(_clientes)
    ciclo = 0

    while True:
        # Cada vuelta del for termina de una de tres formas: éxito (return, sale de todo),
        # error no-transitorio (raise, sale de todo), o cuota agotada (break + rota de key).
        # Si el for completa sus n vueltas sin salir, es porque las n keys dieron 429 — nunca
        # queda a medias, así que no hace falta contar ni volver a chequear nada aquí.
        for _ in range(n):
            indice = _indice_actual
            cliente = _obtener_cliente(indice)
            for intento in range(1, config.MAX_INTENTOS_LLM + 1):
                try:
                    return construir_llamada(cliente)
                except Exception as e:
                    if _es_error_cuota(e):
                        logger.warning("Gemini: clave #%d sin cuota, rotando a la siguiente.", indice + 1)
                        break
                    if isinstance(e, _RespuestaVacia):
                        logger.warning("Gemini: intento %d/%d sin texto en la respuesta (%s).", intento, config.MAX_INTENTOS_LLM, e)
                    if (_es_error_servidor_transitorio(e) or isinstance(e, _RespuestaVacia)) and intento < config.MAX_INTENTOS_LLM:
                        time.sleep(2**intento)
                        continue
                    raise
            _indice_actual = (_indice_actual + 1) % n

        ciclo += 1
        if ciclo >= config.MAX_CICLOS_ESPERA_CUOTA:
            raise ErrorCuotaAgotada(
                f"Las {n} clave(s) configuradas llevan sin cuota {ciclo} ciclo(s) consecutivos; se abandona."
            )
        logger.warning(
            "Gemini: las %d claves configuradas están sin cuota (ciclo %d). Esperando %ds antes de reintentar.",
            n, ciclo, config.ESPERA_CUOTA_AGOTADA_SEGUNDOS,
        )
        time.sleep(config.ESPERA_CUOTA_AGOTADA_SEGUNDOS)


def generar_structured(
    prompt: str,
    schema: type[T],
    temperature: Optional[float] = None,
    max_output_tokens: Optional[int] = None,
) -> T:
    """Llama a Gemini con salida estructurada y devuelve una instancia validada de `schema`.

    `temperature`/`max_output_tokens` son opcionales y solo se envían cuando el llamador los fija:
    omitirlos deja los defaults del SDK, que es como funcionaba este cliente antes de que los
    prompts empezaran a pedir prosa extensa (ver config.TEMPERATURA_* y config.MAX_OUTPUT_TOKENS).
    """
    try:
        from google.genai import types

        opciones: dict = {"response_mime_type": "application/json", "response_schema": schema}
        if temperature is not None:
            opciones["temperature"] = temperature
        if max_output_tokens is not None:
            opciones["max_output_tokens"] = max_output_tokens
            opciones["thinking_config"] = types.ThinkingConfig(thinking_budget=config.THINKING_BUDGET_TOKENS)

        def _llamada(cliente):
            respuesta = cliente.models.generate_content(
                model=config.MODEL_ID,
                contents=prompt,
                config=types.GenerateContentConfig(**opciones),
            )
            if not respuesta.text:
                raise _RespuestaVacia(_describir_respuesta_vacia(respuesta))
            return respuesta

        respuesta = _llamar_con_rotacion(_llamada)
        return schema.model_validate_json(_reparar_mojibake(respuesta.text))
    except ErrorGemini:
        raise
    except Exception as e:
        raise ErrorGemini(f"Fallo al generar salida estructurada con Gemini: {e}") from e


def generar_embedding(texto: str, task_type: str = "RETRIEVAL_DOCUMENT") -> list[float]:
    """Genera el embedding de `texto` con config.EMBEDDING_MODEL a config.EMBEDDING_DIMENSIONS.

    `task_type` distingue RETRIEVAL_DOCUMENT (ingesta, paso 10) de RETRIEVAL_QUERY (chat), tal
    como recomienda el modelo de embeddings de Gemini para mejorar la calidad de la búsqueda.
    """
    try:
        from google.genai import types

        def _llamada(cliente):
            return cliente.models.embed_content(
                model=config.EMBEDDING_MODEL,
                contents=texto,
                config=types.EmbedContentConfig(
                    output_dimensionality=config.EMBEDDING_DIMENSIONS,
                    task_type=task_type,
                ),
            )

        respuesta = _llamar_con_rotacion(_llamada)
        return list(respuesta.embeddings[0].values)
    except ErrorGemini:
        raise
    except Exception as e:
        raise ErrorGemini(f"Fallo al generar embedding con Gemini: {e}") from e
