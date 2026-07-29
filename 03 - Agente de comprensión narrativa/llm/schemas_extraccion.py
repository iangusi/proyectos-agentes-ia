"""Contratos de salida estructurada para la extracción narrativa (pasos 6b y 13 del pipeline).

Gemini structured-output no soporta dicts dinámicos (additionalProperties, confirmado en el
patrón ya usado en el proyecto 01), así que cada modelo es un conjunto de campos fijos, no un
dict libre. La integración incremental en narrative_state (paso 14) es responsabilidad de código
Python determinista, no del LLM: aquí el LLM solo describe qué observó en ESTA escena.
"""
from typing import Optional

from pydantic import BaseModel

from domain.enums import EventRole, TimeRelationType, TipoMencion


class LimiteEscena(BaseModel):
    posicion_parrafo: int
    confianza: float


class AnalisisLimitesEscena(BaseModel):
    """Salida del paso 6b: dónde, dentro de un capítulo sin separadores explícitos, empieza
    cada escena nueva (índice de párrafo, 0-based; 0 nunca se incluye, es el inicio implícito
    de la primera escena)."""

    limites: list[LimiteEscena] = []


class LimiteCapitulo(BaseModel):
    indice_candidato: int
    confianza: float


class AnalisisLimitesCapitulo(BaseModel):
    """Salida del paso 4b: cuáles de los candidatos a encabezado de capítulo (líneas cortas
    aisladas en todo el libro, ya prefiltradas por paso_04) son en verdad encabezados de una
    nueva división narrativa, cuando la heurística determinista no encontró suficiente evidencia
    estructural (ni palabra clave ni corrida numerada). indice_candidato es 0-based sobre la
    lista de candidatos enviada en el prompt, no sobre los párrafos del libro completo."""

    limites: list[LimiteCapitulo] = []


class PersonajeMencionado(BaseModel):
    nombre_canonico: str
    alias_detectado: str
    tipo_mencion: TipoMencion
    que_hace_en_la_escena: str  # obligatorio: alimenta la síntesis por capítulo (paso 14b)
    descripcion_nueva: Optional[str] = None
    estado_actual: Optional[str] = None


class LugarMencionado(BaseModel):
    nombre_canonico: str
    alias_detectado: str
    region: Optional[str] = None
    tipo_lugar: Optional[str] = None


class ParticipanteEvento(BaseModel):
    nombre_canonico_personaje: str
    rol: EventRole


class EventoExtraido(BaseModel):
    """Un evento tal como lo observó UNA escena.

    `relato` es UN SOLO campo obligatorio, no una taxonomía. Antes había cuatro
    (descripcion/causa_inmediata/consecuencia/por_que_importa) y el resultado era una ficha
    técnica: el lector tenía que recomponer mentalmente lo ocurrido a partir de cuatro etiquetas.
    Un único campo de prosa continua obliga al modelo a *contar* en vez de clasificar, y además
    gasta menos tokens. Que sea obligatorio importa: mientras fue Optional, el modelo lo dejaba
    sistemáticamente en null y la línea de tiempo quedaba en una fila de títulos sueltos.
    """

    titulo: str
    relato: str
    importancia: int  # 1-5
    evidencia_textual: str
    lugar_nombre_canonico: Optional[str] = None
    participantes: list[ParticipanteEvento] = []
    tipo_relacion_temporal: TimeRelationType
    descripcion_evento_relacionado: Optional[str] = None  # se resuelve a related_event_id en paso 14
    tiempo_historia_estimado: Optional[str] = None  # ISO 8601 si se puede inferir


class RelacionExtraida(BaseModel):
    personaje_a_nombre_canonico: str
    personaje_b_nombre_canonico: str
    tipo_relacion: str
    descripcion: str


class RasgoPersonalidad(BaseModel):
    personaje_nombre_canonico: str
    rasgo: str
    evidencia_textual: str


class AnalisisEscena(BaseModel):
    # `resumen_escena` cumple dos funciones: memoria para la escena siguiente (paso 13) y materia
    # prima del recap de capítulo que lee el usuario (paso 14b). El prompt pide 120-200 palabras
    # narradas, no una línea telegráfica.
    resumen_escena: str
    personajes: list[PersonajeMencionado] = []
    lugares: list[LugarMencionado] = []
    eventos: list[EventoExtraido] = []
    relaciones: list[RelacionExtraida] = []
    rasgos_personalidad: list[RasgoPersonalidad] = []
