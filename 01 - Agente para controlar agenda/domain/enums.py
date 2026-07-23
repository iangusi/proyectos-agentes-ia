"""Vocabularios cerrados del dominio, compartidos entre el prompt, el esquema del LLM y el backend."""
from enum import Enum


class Intencion(str, Enum):
    CREAR_EVENTO = "crear_evento"
    CREAR_DEADLINE = "crear_deadline"
    MODIFICAR_DEADLINE = "modificar_deadline"
    MODIFICAR_EVENTO = "modificar_evento"
    CONSULTAR = "consultar"
    ELIMINAR_EVENTO = "eliminar_evento"
    ELIMINAR_DEADLINE = "eliminar_deadline"
    DESCONOCIDO = "desconocido"
    FUERA_DE_ALCANCE = "fuera_de_alcance"


class EstadoFlujoLLM(str, Enum):
    """Estados de flujo que el LLM puede emitir. 'error' queda excluido: solo lo asigna el backend."""
    INICIADO = "iniciado"
    RECOPILANDO_DATOS = "recopilando_datos"
    RESOLVIENDO_AMBIGUEDAD = "resolviendo_ambiguedad"
    EJECUTANDO_ACCION = "ejecutando_accion"
    COMPLETADO = "completado"
    CANCELADO = "cancelado"


class EstadoFlujo(str, Enum):
    """Todos los estados de flujo posibles, incluido 'error' (exclusivo del backend)."""
    INICIADO = "iniciado"
    RECOPILANDO_DATOS = "recopilando_datos"
    RESOLVIENDO_AMBIGUEDAD = "resolviendo_ambiguedad"
    EJECUTANDO_ACCION = "ejecutando_accion"
    COMPLETADO = "completado"
    CANCELADO = "cancelado"
    ERROR = "error"


class TipoAccion(str, Enum):
    LLAMAR_FUNCION = "llamar_funcion"
    MANDAR_MENSAJE = "mandar_mensaje"


class EstadoDeadline(str, Enum):
    ASIGNADA = "asignada"
    EN_PROCESO = "en_proceso"
    COMPLETADA = "completada"
    CANCELADA = "cancelada"


class TipoConsulta(str, Enum):
    ALL = "all"
    EVENTOS = "eventos"
    DEADLINES = "deadlines"


class Relativo(str, Enum):
    DIA = "dia"
    SEMANA = "semana"
    MES = "mes"


class NombreFuncion(str, Enum):
    CONSULTA_GENERAL = "consulta_general"
    CONSULTA_DETALLADA_DIA = "consulta_detallada_dia"
    CONSULTA_INDIVIDUAL = "consulta_individual"
    CONSULTAR_EQUIPOS = "consultar_equipos"
    CONSULTAR_USUARIOS = "consultar_usuarios"
    CREAR_DEADLINE = "crear_deadline"
    CREAR_EVENTO = "crear_evento"
    MARCAR_DEADLINE = "marcar_deadline"
    MODIFICAR_DEADLINE = "modificar_deadline"
    MODIFICAR_EVENTO = "modificar_evento"
    ELIMINAR_DEADLINE = "eliminar_deadline"
    ELIMINAR_EVENTO = "eliminar_evento"


class CampoDato(str, Enum):
    TITULO = "titulo"
    USUARIOS = "usuarios"
    EQUIPO = "equipo"
    EQUIPOS = "equipos"
    NOMBRE = "nombre"
    FECHA = "fecha"
    HORA = "hora"
    DURACION_MINUTOS = "duracion_minutos"
    UBICACION = "ubicacion"
    DESCRIPCION = "descripcion"
    PRIORIDAD = "prioridad"
    ESTADO_DEADLINE = "estado_deadline"
    ID_EVENTO = "id_evento"
    ID_DEADLINE = "id_deadline"
    RELATIVO = "relativo"
    TIPO_CONSULTA = "tipo_consulta"
