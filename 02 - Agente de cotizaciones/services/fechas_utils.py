"""Utilidades de fecha/hora compartidas por los servicios (formato dd/mm/aaaa)."""
from datetime import datetime, timedelta

FORMATO_FECHA = "%d/%m/%Y"
FORMATO_FECHA_HORA = "%d/%m/%Y %H:%M"


def hoy_str() -> str:
    return datetime.now().strftime(FORMATO_FECHA)


def ahora_str() -> str:
    return datetime.now().strftime(FORMATO_FECHA_HORA)


def sumar_dias(fecha_str: str, dias: int) -> str:
    fecha = datetime.strptime(fecha_str, FORMATO_FECHA)
    return (fecha + timedelta(days=dias)).strftime(FORMATO_FECHA)
