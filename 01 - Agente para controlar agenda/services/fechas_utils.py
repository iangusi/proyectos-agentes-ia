"""Utilidades de fechas y horas: parseo, formato dd/mm/aaaa, rangos día/semana/mes."""
from datetime import date, datetime, timedelta
from typing import Optional

import config


def hoy() -> date:
    return date.today()


def hoy_str() -> str:
    return formatear(hoy())


def parse_fecha(texto: str) -> date:
    return datetime.strptime(texto, config.FORMATO_FECHA).date()


def formatear(fecha: date) -> str:
    return fecha.strftime(config.FORMATO_FECHA)


def a_minutos(hora: str) -> int:
    h, m = hora.split(":")
    return int(h) * 60 + int(m)


def rango_dia(fecha: date) -> tuple[date, date]:
    return fecha, fecha


def rango_semana(fecha: date) -> tuple[date, date]:
    inicio = fecha - timedelta(days=fecha.weekday())
    fin = inicio + timedelta(days=6)
    return inicio, fin


def rango_mes(fecha: date) -> tuple[date, date]:
    inicio = fecha.replace(day=1)
    if inicio.month == 12:
        siguiente = inicio.replace(year=inicio.year + 1, month=1)
    else:
        siguiente = inicio.replace(month=inicio.month + 1)
    fin = siguiente - timedelta(days=1)
    return inicio, fin


def resolver_rango(
    fecha_base: date, relativo: Optional[str], fecha_especifica: Optional[str]
) -> tuple[date, date]:
    """Determina el rango [inicio, fin] a consultar.

    Prioridad: fecha específica > relativo > semana por defecto (según notas.txt:
    "si no hay forma de identificar el tiempo, usa por default la semana").
    """
    if fecha_especifica:
        return rango_dia(parse_fecha(fecha_especifica))
    if relativo == "dia":
        return rango_dia(fecha_base)
    if relativo == "mes":
        return rango_mes(fecha_base)
    return rango_semana(fecha_base)


def fecha_en_rango(fecha_str: str, inicio: date, fin: date) -> bool:
    return inicio <= parse_fecha(fecha_str) <= fin
