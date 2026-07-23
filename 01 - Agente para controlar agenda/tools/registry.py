"""Registro central de herramientas: metadatos para el prompt, mapeo de parámetros y despacho.

Es la única fuente de verdad sobre qué herramientas existen, para que el texto del prompt
(llm/prompt.py) y el dispatcher nunca diverjan.
"""
from typing import Any

from domain.enums import NombreFuncion
from tools import consultas, escritura

TOOL_META: dict[str, dict[str, Any]] = {
    NombreFuncion.CONSULTA_GENERAL.value: {
        "funcion": consultas.consulta_general,
        "escritura": False,
        "parametros": "usuarios?: list[int], equipos?: list[int], estado_deadline?: str, tipo_consulta: all|eventos|deadlines, fecha?: dd/mm/aaaa, relativo?: dia|semana|mes",
        "descripcion": (
            "Devuelve una lista resumida (títulos, fechas y ubicaciones de eventos; títulos, fechas, "
            "prioridades y estados de deadlines) del día, semana o mes actual, o de una fecha específica. "
            "Filtra por usuarios y/o equipos relacionados, y por estado para deadlines. Si no hay forma de "
            "identificar el tiempo, se usa la semana por defecto."
        ),
    },
    NombreFuncion.CONSULTA_DETALLADA_DIA.value: {
        "funcion": consultas.consulta_detallada_dia,
        "escritura": False,
        "parametros": "usuarios?: list[int], equipos?: list[int], estado_deadline?: str, tipo_consulta: all|eventos|deadlines, fecha: dd/mm/aaaa",
        "descripcion": "Devuelve todos los detalles de los eventos y/o deadlines de un día específico, con los mismos filtros que consulta_general.",
    },
    NombreFuncion.CONSULTA_INDIVIDUAL.value: {
        "funcion": consultas.consulta_individual,
        "escritura": False,
        "parametros": "titulo: str, fecha?: dd/mm/aaaa",
        "descripcion": "Devuelve todos los detalles del evento o deadline específico que coincide con el título.",
    },
    NombreFuncion.CONSULTAR_EQUIPOS.value: {
        "funcion": consultas.consultar_equipos,
        "escritura": False,
        "parametros": "equipo?: str (título del equipo)",
        "descripcion": "Devuelve la lista de equipos (y sus usuarios) que coinciden con el título proporcionado, o todos si no se da título.",
    },
    NombreFuncion.CONSULTAR_USUARIOS.value: {
        "funcion": consultas.consultar_usuarios,
        "escritura": False,
        "parametros": "nombre?: str",
        "descripcion": "Devuelve la lista de usuarios que coinciden con el nombre proporcionado, o todos si no se da nombre.",
    },
    NombreFuncion.CREAR_DEADLINE.value: {
        "funcion": escritura.crear_deadline,
        "escritura": True,
        "parametros": "titulo: str, usuarios: list[int], fecha: dd/mm/aaaa, prioridad: int 0-5, descripcion: str, estado_deadline: str",
        "descripcion": "Crea la deadline y devuelve OK.",
    },
    NombreFuncion.CREAR_EVENTO.value: {
        "funcion": escritura.crear_evento,
        "escritura": True,
        "parametros": "titulo: str, usuarios: list[int], fecha: dd/mm/aaaa, hora: HH:MM, duracion_minutos: int, ubicacion: str, descripcion: str",
        "descripcion": "Crea el evento y devuelve OK; si la fecha/hora se traslapa con otro evento y hay algún usuario en común, devuelve error.",
    },
    NombreFuncion.MARCAR_DEADLINE.value: {
        "funcion": escritura.marcar_deadline,
        "escritura": True,
        "parametros": "id_deadline: int, estado_deadline: str",
        "descripcion": "Modifica el estado de esa deadline y devuelve OK.",
    },
    NombreFuncion.MODIFICAR_DEADLINE.value: {
        "funcion": escritura.modificar_deadline,
        "escritura": True,
        "parametros": "id_deadline: int, titulo?: str, usuarios?: list[int], fecha?: dd/mm/aaaa, prioridad?: int, descripcion?: str",
        "descripcion": "Modifica cualquier detalle de la deadline.",
    },
    NombreFuncion.MODIFICAR_EVENTO.value: {
        "funcion": escritura.modificar_evento,
        "escritura": True,
        "parametros": "id_evento: int, titulo?: str, usuarios?: list[int], fecha?: dd/mm/aaaa, hora?: HH:MM, duracion_minutos?: int, ubicacion?: str, descripcion?: str",
        "descripcion": "Modifica cualquier detalle del evento.",
    },
    NombreFuncion.ELIMINAR_DEADLINE.value: {
        "funcion": escritura.eliminar_deadline,
        "escritura": True,
        "parametros": "id_deadline: int",
        "descripcion": "Elimina la deadline o devuelve error si no se encuentra.",
    },
    NombreFuncion.ELIMINAR_EVENTO.value: {
        "funcion": escritura.eliminar_evento,
        "escritura": True,
        "parametros": "id_evento: int",
        "descripcion": "Elimina el evento o devuelve error si no se encuentra.",
    },
}

WRITE_TOOLS = {nombre for nombre, meta in TOOL_META.items() if meta["escritura"]}

# Traduce los campos genéricos de DatosOperacion a los nombres de argumento reales de cada herramienta.
PARAM_MAP: dict[str, dict[str, str]] = {
    NombreFuncion.CONSULTA_GENERAL.value: {
        "usuarios": "usuarios",
        "equipos": "equipos",
        "estado_deadline": "estado_deadline",
        "tipo_consulta": "tipo_consulta",
        "fecha": "fecha",
        "relativo": "relativo",
    },
    NombreFuncion.CONSULTA_DETALLADA_DIA.value: {
        "usuarios": "usuarios",
        "equipos": "equipos",
        "estado_deadline": "estado_deadline",
        "tipo_consulta": "tipo_consulta",
        "fecha": "fecha",
    },
    NombreFuncion.CONSULTA_INDIVIDUAL.value: {"titulo": "titulo", "fecha": "fecha"},
    NombreFuncion.CONSULTAR_EQUIPOS.value: {"equipo": "titulo"},
    NombreFuncion.CONSULTAR_USUARIOS.value: {"nombre": "nombre"},
    NombreFuncion.CREAR_DEADLINE.value: {
        "titulo": "titulo",
        "usuarios": "usuarios",
        "fecha": "fecha",
        "prioridad": "prioridad",
        "descripcion": "descripcion",
        "estado_deadline": "estado",
    },
    NombreFuncion.CREAR_EVENTO.value: {
        "titulo": "titulo",
        "usuarios": "usuarios",
        "fecha": "fecha",
        "hora": "hora",
        "duracion_minutos": "duracion_minutos",
        "ubicacion": "ubicacion",
        "descripcion": "descripcion",
    },
    NombreFuncion.MARCAR_DEADLINE.value: {"id_deadline": "id_deadline", "estado_deadline": "estado"},
    NombreFuncion.MODIFICAR_DEADLINE.value: {
        "id_deadline": "id_deadline",
        "titulo": "titulo",
        "usuarios": "usuarios",
        "fecha": "fecha",
        "prioridad": "prioridad",
        "descripcion": "descripcion",
    },
    NombreFuncion.MODIFICAR_EVENTO.value: {
        "id_evento": "id_evento",
        "titulo": "titulo",
        "usuarios": "usuarios",
        "fecha": "fecha",
        "hora": "hora",
        "duracion_minutos": "duracion_minutos",
        "ubicacion": "ubicacion",
        "descripcion": "descripcion",
    },
    NombreFuncion.ELIMINAR_DEADLINE.value: {"id_deadline": "id_deadline"},
    NombreFuncion.ELIMINAR_EVENTO.value: {"id_evento": "id_evento"},
}


def es_escritura(nombre: str) -> bool:
    return nombre in WRITE_TOOLS


def traducir_parametros(nombre: str, datos: dict) -> dict:
    """Convierte un dict con forma de DatosOperacion en kwargs concretos para la herramienta `nombre`."""
    mapa = PARAM_MAP.get(nombre, {})
    kwargs = {}
    for campo_datos, arg_nombre in mapa.items():
        valor = datos.get(campo_datos)
        if valor is not None:
            kwargs[arg_nombre] = valor
    return kwargs


def describir_llamada(nombre: str, kwargs: dict) -> str:
    partes = ", ".join(f"{k}={v!r}" for k, v in kwargs.items())
    return f"{nombre}({partes})"


def dispatch(nombre: str, kwargs: dict) -> Any:
    meta = TOOL_META.get(nombre)
    if meta is None:
        return {"error": f"Herramienta desconocida: {nombre}"}
    try:
        return meta["funcion"](**kwargs)
    except Exception as e:
        return {"error": f"Error ejecutando {nombre}: {e}"}
