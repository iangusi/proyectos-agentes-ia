from enum import Enum

from pydantic import BaseModel


class Intencion(str, Enum):
    CONSULTAR_HORARIO = "consultar_horario"
    CONSULTAR_UBICACION = "consultar_ubicacion"
    CONSULTAR_SERVICIO = "consultar_servicio"
    CONSULTAR_CONTACTO = "consultar_contacto"
    SALUDO = "saludo"
    DESPEDIDA = "despedida"
    PREGUNTA_DESCONOCIDA = "pregunta_desconocida"
    SOLICITAR_ATENCION_HUMANA = "solicitar_atencion_humana"


class RespuestaLLM(BaseModel):
    intencion_detectada: Intencion
    confianza_intencion: float
    respuesta_generada: str
    fuentes_consultadas: list[str]
    requiere_atencion_humana: bool
    informacion_faltante: list[str]


class DecisionFaq(BaseModel):
    es_nueva: bool
    indice_coincidencia: int | None
    actualizar_respuesta: bool
