"""Contratos de salida estructurada para el flujo de chat (services/chat_service.py)."""
from typing import Optional

from pydantic import BaseModel

from domain.enums import IntentConsulta


class AnalisisConsulta(BaseModel):
    intent: IntentConsulta
    entities: list[str] = []
    time_reference: Optional[str] = None


class Cita(BaseModel):
    chapter_number: int
    scene_id: str
    chunk_id: Optional[str] = None


class RespuestaChat(BaseModel):
    # `respuesta` es prosa desarrollada (varios párrafos separados por "\n\n"), no una línea:
    # quien pregunta puede no haber leído el libro y necesita la explicación completa.
    respuesta: str
    es_interpretacion: bool
    puntos_clave: list[str] = []
    contexto_para_entender: Optional[str] = None  # trasfondo que probablemente le falta al lector
    citas: list[Cita] = []
