"""Registro de decisiones internas del agente: llamadas al LLM, function calls y errores.

Un fallo al auditar nunca debe tumbar el flujo principal, por eso registrar() atrapa cualquier
excepción interna y solo la reporta por logging.
"""
import logging
from typing import Optional

from domain import tablas
from services import fechas_utils
from storage.base_repo import RepositorioBase

logger = logging.getLogger(__name__)


def _recortar(valor, longitud: int = 500) -> Optional[str]:
    if valor is None:
        return None
    texto = str(valor)
    return texto if len(texto) <= longitud else texto[:longitud] + "…"


def registrar(
    repo: RepositorioBase,
    id_conversacion: Optional[str],
    tipo_evento: str,
    modelo: str = None,
    herramienta: str = None,
    entrada_min=None,
    salida_min=None,
    error: str = None,
) -> None:
    try:
        repo.insertar(tablas.AUDITORIA, "id_auditoria", {
            "fecha_hora": fechas_utils.ahora_str(),
            "id_conversacion": id_conversacion,
            "tipo_evento": tipo_evento,
            "modelo": modelo,
            "herramienta": herramienta,
            "entrada_min": _recortar(entrada_min),
            "salida_min": _recortar(salida_min),
            "error": _recortar(error),
        })
    except Exception:
        logger.exception("No se pudo registrar el evento de auditoría tipo_evento=%s", tipo_evento)
