"""Chat RAG híbrido sobre el contenido del libro, respetando siempre el progreso del lector."""
from typing import Literal

from fastapi import APIRouter
from pydantic import BaseModel

import config
from services import chat_service, progreso_service
from storage import obtener_repositorio, obtener_repositorio_vectorial

router = APIRouter(prefix="/libros/{book_id}/chat", tags=["chat"])


class MensajeChat(BaseModel):
    autor: Literal["usuario", "agente"]
    texto: str


class PreguntaRequest(BaseModel):
    pregunta: str
    # El historial lo mantiene el cliente (no hay sesión en servidor): permite entender preguntas
    # que se apoyan en la anterior, como "¿y por qué hizo eso?".
    historial: list[MensajeChat] = []


@router.post("")
def chat(book_id: str, body: PreguntaRequest):
    repo = obtener_repositorio()
    vector_repo = obtener_repositorio_vectorial()
    ultimo = progreso_service.obtener_ultimo_capitulo_permitido(repo, book_id)
    historial = [m.model_dump() for m in body.historial[-config.CHAT_MAX_TURNOS_HISTORIAL:]]
    respuesta = chat_service.responder(repo, vector_repo, book_id, body.pregunta, ultimo, historial)
    return respuesta.model_dump()
