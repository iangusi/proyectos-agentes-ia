"""Webhook de WhatsApp Cloud API: verificación (GET) y recepción de mensajes (POST).

El POST responde 200 a Meta de inmediato, antes de procesar los mensajes: el trabajo pesado
(Gemini, Sheets, WhatsApp) corre en background para no bloquear el único event loop del proceso ni
retrasar el ack a Meta. Cualquier excepción durante ese procesamiento se atrapa y solo se registra
por logging, para no provocar reintentos de WhatsApp.
"""
import logging

from fastapi import APIRouter, BackgroundTasks, Query, Request, Response

import config
import storage
from integrations import whatsapp_client
from integrations.errores import ErrorWhatsApp
from orchestrator import orchestrator

logger = logging.getLogger(__name__)
router = APIRouter()


@router.get("/webhook")
def verificar(
    hub_mode: str = Query(alias="hub.mode", default=""),
    hub_verify_token: str = Query(alias="hub.verify_token", default=""),
    hub_challenge: str = Query(alias="hub.challenge", default=""),
):
    if hub_mode == "subscribe" and hub_verify_token == config.WHATSAPP_VERIFY_TOKEN and config.WHATSAPP_VERIFY_TOKEN:
        return Response(content=hub_challenge, media_type="text/plain", status_code=200)
    return Response(content="Token de verificación inválido.", status_code=403)


def _extraer_mensajes(payload: dict) -> list[dict]:
    """Aplana el payload de WhatsApp a una lista de {telefono, contenido, tipo_contenido}."""
    mensajes = []
    for entrada in payload.get("entry", []) or []:
        for cambio in entrada.get("changes", []) or []:
            valor = cambio.get("value", {}) or {}
            for msg in valor.get("messages", []) or []:
                telefono = msg.get("from")
                tipo = msg.get("type", "text")
                if tipo == "text":
                    contenido = (msg.get("text") or {}).get("body", "")
                    tipo_contenido = "texto"
                elif tipo == "image":
                    contenido = "[El cliente envió una imagen]"
                    tipo_contenido = "imagen"
                elif tipo == "document":
                    contenido = "[El cliente envió un documento]"
                    tipo_contenido = "documento"
                else:
                    contenido = f"[Mensaje de tipo no soportado: {tipo}]"
                    tipo_contenido = "texto"
                if telefono:
                    mensajes.append({"telefono": telefono, "contenido": contenido, "tipo_contenido": tipo_contenido})
    return mensajes


def _procesar_mensajes(repo, mensajes: list[dict]) -> None:
    """Corre en background: cada mensaje se aísla en su propio try/except porque una excepción
    sin atrapar aquí rompería la BackgroundTask completa."""
    for mensaje in mensajes:
        try:
            logger.info("Procesando mensaje de %s (tipo=%s)", mensaje["telefono"], mensaje["tipo_contenido"])
            respuesta = orchestrator.procesar_mensaje_entrante(
                repo, mensaje["telefono"], mensaje["contenido"], mensaje["tipo_contenido"]
            )
            if respuesta:
                try:
                    whatsapp_client.enviar_mensaje(mensaje["telefono"], respuesta)
                    logger.info("Respuesta enviada a %s", mensaje["telefono"])
                except ErrorWhatsApp:
                    logger.exception("No se pudo enviar la respuesta por WhatsApp a %s", mensaje["telefono"])
        except Exception:
            logger.exception("Fallo inesperado procesando el mensaje de %s.", mensaje.get("telefono"))


@router.post("/webhook")
async def recibir(request: Request, background_tasks: BackgroundTasks):
    try:
        payload = await request.json()
    except Exception:
        logger.exception("Payload de WhatsApp no es JSON válido.")
        return {"status": "ignorado"}

    mensajes = _extraer_mensajes(payload)
    if mensajes:
        repo = storage.obtener_repositorio()
        background_tasks.add_task(_procesar_mensajes, repo, mensajes)

    return {"status": "ok"}
