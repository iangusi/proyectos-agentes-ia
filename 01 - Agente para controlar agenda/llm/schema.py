"""Contrato de salida estructurada del LLM: se pasa como response_schema a Gemini."""
from typing import List, Optional

from pydantic import BaseModel

from domain.enums import (
    CampoDato,
    EstadoDeadline,
    EstadoFlujoLLM,
    Intencion,
    NombreFuncion,
    Relativo,
    TipoAccion,
    TipoConsulta,
)


class DatosOperacion(BaseModel):
    """Superconjunto plano de todos los campos que cualquier intención/herramienta puede necesitar.

    Se reutiliza tanto para `datos_recopilados` como para `accion_propuesta.parametros` (misma
    forma, distinto propósito). Gemini structured-output no soporta dicts dinámicos
    (`additionalProperties`), de ahí el aplanado en vez de un dict libre.
    """

    titulo: Optional[str] = None
    usuarios: Optional[List[int]] = None
    equipo: Optional[str] = None
    equipos: Optional[List[int]] = None
    nombre: Optional[str] = None
    fecha: Optional[str] = None
    hora: Optional[str] = None
    duracion_minutos: Optional[int] = None
    ubicacion: Optional[str] = None
    descripcion: Optional[str] = None
    prioridad: Optional[int] = None
    estado_deadline: Optional[EstadoDeadline] = None
    id_evento: Optional[int] = None
    id_deadline: Optional[int] = None
    relativo: Optional[Relativo] = None
    tipo_consulta: Optional[TipoConsulta] = None


class AccionPropuesta(BaseModel):
    tipo: TipoAccion
    nombre_funcion: Optional[NombreFuncion] = None
    parametros: Optional[DatosOperacion] = None
    mensaje: Optional[str] = None


class RespuestaLLM(BaseModel):
    plan: List[Intencion]
    estado_plan: Intencion
    estado_flujo: EstadoFlujoLLM
    datos_recopilados: DatosOperacion
    datos_faltantes: List[CampoDato]
    accion_propuesta: AccionPropuesta
