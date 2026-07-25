"""Notificación al empresario (todos los administradores activos) por WhatsApp.

Es una notificación best-effort: un fallo de WhatsApp aquí nunca debe interrumpir el flujo
principal del agente (el mensaje del cliente ya fue procesado y guardado igual).
"""
import logging
from pathlib import Path

from integrations import whatsapp_client
from integrations.errores import ErrorWhatsApp
from services import administradores_service
from storage.base_repo import RepositorioBase

logger = logging.getLogger(__name__)


def notificar_administradores(repo: RepositorioBase, texto: str) -> None:
    for admin in administradores_service.listar_activos(repo):
        try:
            whatsapp_client.enviar_mensaje(admin["telefono"], texto)
        except ErrorWhatsApp:
            logger.exception("No se pudo notificar al administrador %s", admin.get("id_administrador"))


def notificar_administradores_documento(repo: RepositorioBase, ruta_local: Path, nombre_archivo: str) -> None:
    for admin in administradores_service.listar_activos(repo):
        try:
            whatsapp_client.enviar_documento(admin["telefono"], ruta_local, nombre_archivo)
        except ErrorWhatsApp:
            logger.exception("No se pudo enviar el documento al administrador %s", admin.get("id_administrador"))
