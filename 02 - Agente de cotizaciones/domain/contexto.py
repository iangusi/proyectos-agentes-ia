"""Estructuras de datos compartidas entre tools/ y orchestrator/ (sin lógica de negocio)."""
from dataclasses import dataclass
from typing import Optional


@dataclass
class ContextoEjecucion:
    """Identidad server-side inyectada en cada dispatch de herramienta.

    En modo cliente, el LLM nunca ve ni controla estos ids: el dispatcher los añade. En modo
    administrador, id_cliente/id_conversacion suelen venir como parámetros explícitos del LLM
    (el propio propósito de ese modo), pero id_administrador siempre es server-side.
    """

    id_conversacion: str
    tipo_interlocutor: str
    telefono: str
    id_cliente: Optional[str] = None
    id_administrador: Optional[str] = None
