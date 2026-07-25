"""Cliente HTTP para WhatsApp Cloud API (envío de mensajes de texto y documentos).

Los documentos se envían como adjunto nativo, en dos pasos (sin depender de ningún link ni
hosting externo): se sube el archivo al endpoint de medios de WhatsApp para obtener un
`media_id`, y luego se manda un mensaje "document" referenciando ese id.
"""
from pathlib import Path

import httpx

import config
from integrations.errores import ErrorWhatsApp

_TIMEOUT_SEGUNDOS = 10.0


def _url_mensajes() -> str:
    return f"https://graph.facebook.com/{config.WHATSAPP_API_VERSION}/{config.WHATSAPP_PHONE_NUMBER_ID}/messages"


def _url_media() -> str:
    return f"https://graph.facebook.com/{config.WHATSAPP_API_VERSION}/{config.WHATSAPP_PHONE_NUMBER_ID}/media"


def _headers() -> dict:
    return {"Authorization": f"Bearer {config.WHATSAPP_TOKEN}", "Content-Type": "application/json"}


def _normalizar_para_envio(telefono: str) -> str:
    """Quita el "1" extra que Meta antepone al código de país 52 en mensajes entrantes de México.

    Los webhooks de números móviles mexicanos llegan como "521XXXXXXXXXX" (13 dígitos), pero la
    Graph API rechaza el envío a ese mismo formato: exige "52XXXXXXXXXX" (12 dígitos) en "to".
    """
    if telefono.startswith("521") and len(telefono) == 13:
        return "52" + telefono[3:]
    return telefono


def _ejecutar(operacion) -> dict:
    try:
        respuesta = operacion()
        respuesta.raise_for_status()
    except httpx.TimeoutException as e:
        raise ErrorWhatsApp(f"Timeout en la llamada a WhatsApp Cloud API: {e}") from e
    except httpx.HTTPStatusError as e:
        raise ErrorWhatsApp(
            f"WhatsApp Cloud API devolvió un error HTTP {e.response.status_code}: {e.response.text}"
        ) from e
    except httpx.HTTPError as e:
        raise ErrorWhatsApp(f"Error de red al llamar a WhatsApp Cloud API: {e}") from e
    return respuesta.json()


def _post(payload: dict) -> dict:
    if not config.WHATSAPP_TOKEN or not config.WHATSAPP_PHONE_NUMBER_ID:
        raise ErrorWhatsApp("Faltan WHATSAPP_TOKEN o WHATSAPP_PHONE_NUMBER_ID.")
    return _ejecutar(lambda: httpx.post(_url_mensajes(), json=payload, headers=_headers(), timeout=_TIMEOUT_SEGUNDOS))


def _subir_media(ruta_local: Path, mime_type: str) -> str:
    if not config.WHATSAPP_TOKEN or not config.WHATSAPP_PHONE_NUMBER_ID:
        raise ErrorWhatsApp("Faltan WHATSAPP_TOKEN o WHATSAPP_PHONE_NUMBER_ID.")
    with open(ruta_local, "rb") as archivo:
        resultado = _ejecutar(lambda: httpx.post(
            _url_media(),
            data={"messaging_product": "whatsapp", "type": mime_type},
            files={"file": (Path(ruta_local).name, archivo, mime_type)},
            headers={"Authorization": f"Bearer {config.WHATSAPP_TOKEN}"},
            timeout=_TIMEOUT_SEGUNDOS,
        ))
    return resultado["id"]


def enviar_mensaje(telefono: str, texto: str) -> dict:
    payload = {
        "messaging_product": "whatsapp",
        "to": _normalizar_para_envio(telefono),
        "type": "text",
        "text": {"body": texto},
    }
    return _post(payload)


def enviar_documento(telefono: str, ruta_local: Path, nombre_archivo: str) -> dict:
    """Sube `ruta_local` como medio de WhatsApp y lo manda como documento adjunto (sin link ni
    hosting externo)."""
    media_id = _subir_media(ruta_local, "application/pdf")
    payload = {
        "messaging_product": "whatsapp",
        "to": _normalizar_para_envio(telefono),
        "type": "document",
        "document": {"id": media_id, "filename": nombre_archivo},
    }
    return _post(payload)
