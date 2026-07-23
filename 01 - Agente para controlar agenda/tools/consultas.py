"""Herramientas de solo lectura: consultas generales, detalladas, individuales y de catálogo."""
from typing import Optional

from services import deadlines_service, equipos_service, eventos_service, fechas_utils, usuarios_service


def _resolver_filtro_usuarios(usuarios: Optional[list[int]], equipos: Optional[list[int]]) -> Optional[set[int]]:
    """None significa 'sin filtro' (agenda general); un set (incluso vacío) sí filtra."""
    if not usuarios and not equipos:
        return None
    ids = set(usuarios or [])
    if equipos:
        ids.update(equipos_service.usuarios_de_equipos(equipos))
    return ids


def _eventos_en_rango(inicio, fin, ids_filtro: Optional[set[int]]) -> list[dict]:
    resultado = []
    for evento in eventos_service.listar():
        if not fechas_utils.fecha_en_rango(evento["fecha"], inicio, fin):
            continue
        if ids_filtro is not None:
            usuarios_evento = set(eventos_service.usuarios_de_evento(evento["id_evento"]))
            if not (usuarios_evento & ids_filtro):
                continue
        resultado.append(evento)
    return resultado


def _deadlines_en_rango(inicio, fin, ids_filtro: Optional[set[int]], estado_deadline: Optional[str]) -> list[dict]:
    resultado = []
    for deadline in deadlines_service.listar(estado=estado_deadline):
        if not fechas_utils.fecha_en_rango(deadline["fecha_limite"], inicio, fin):
            continue
        if ids_filtro is not None:
            usuarios_deadline = set(deadlines_service.usuarios_de_deadline(deadline["id_deadline"]))
            if not (usuarios_deadline & ids_filtro):
                continue
        resultado.append(deadline)
    return resultado


def _resumen_evento(evento: dict) -> dict:
    return {"titulo": evento["titulo"], "fecha": evento["fecha"], "hora": evento["hora"], "ubicacion": evento["ubicacion"]}


def _resumen_deadline(deadline: dict) -> dict:
    return {
        "titulo": deadline["titulo"],
        "fecha_limite": deadline["fecha_limite"],
        "prioridad": deadline["prioridad"],
        "estado": deadline["estado"],
    }


def _detalle_evento(evento: dict) -> dict:
    return {**evento, "usuarios": usuarios_service.obtener_nombres(eventos_service.usuarios_de_evento(evento["id_evento"]))}


def _detalle_deadline(deadline: dict) -> dict:
    return {
        **deadline,
        "usuarios": usuarios_service.obtener_nombres(deadlines_service.usuarios_de_deadline(deadline["id_deadline"])),
    }


def consulta_general(
    usuarios: Optional[list[int]] = None,
    equipos: Optional[list[int]] = None,
    estado_deadline: Optional[str] = None,
    tipo_consulta: str = "all",
    fecha: Optional[str] = None,
    relativo: Optional[str] = None,
) -> dict:
    ids_filtro = _resolver_filtro_usuarios(usuarios, equipos)
    inicio, fin = fechas_utils.resolver_rango(fechas_utils.hoy(), relativo, fecha)
    resultado: dict = {}
    if tipo_consulta in ("all", "eventos"):
        resultado["eventos"] = [_resumen_evento(e) for e in _eventos_en_rango(inicio, fin, ids_filtro)]
    if tipo_consulta in ("all", "deadlines"):
        resultado["deadlines"] = [_resumen_deadline(d) for d in _deadlines_en_rango(inicio, fin, ids_filtro, estado_deadline)]
    return resultado


def consulta_detallada_dia(
    usuarios: Optional[list[int]] = None,
    equipos: Optional[list[int]] = None,
    estado_deadline: Optional[str] = None,
    tipo_consulta: str = "all",
    fecha: Optional[str] = None,
) -> dict:
    if not fecha:
        return {"error": "Se requiere una fecha específica (dd/mm/aaaa) para consulta_detallada_dia."}
    ids_filtro = _resolver_filtro_usuarios(usuarios, equipos)
    dia = fechas_utils.parse_fecha(fecha)
    resultado: dict = {}
    if tipo_consulta in ("all", "eventos"):
        resultado["eventos"] = [_detalle_evento(e) for e in _eventos_en_rango(dia, dia, ids_filtro)]
    if tipo_consulta in ("all", "deadlines"):
        resultado["deadlines"] = [_detalle_deadline(d) for d in _deadlines_en_rango(dia, dia, ids_filtro, estado_deadline)]
    return resultado


def consulta_individual(titulo: str, fecha: Optional[str] = None) -> dict:
    titulo_lower = titulo.strip().lower()
    eventos = [e for e in eventos_service.listar() if titulo_lower in e["titulo"].lower()]
    deadlines = [d for d in deadlines_service.listar() if titulo_lower in d["titulo"].lower()]
    if fecha:
        eventos = [e for e in eventos if e["fecha"] == fecha]
        deadlines = [d for d in deadlines if d["fecha_limite"] == fecha]
    if not eventos and not deadlines:
        return {"error": f"No se encontró ningún evento o deadline con título '{titulo}'."}
    return {
        "eventos": [_detalle_evento(e) for e in eventos],
        "deadlines": [_detalle_deadline(d) for d in deadlines],
    }


def consultar_equipos(titulo: Optional[str] = None) -> dict:
    return {"equipos": equipos_service.listar(titulo)}


def consultar_usuarios(nombre: Optional[str] = None) -> dict:
    return {"usuarios": usuarios_service.listar(nombre)}
