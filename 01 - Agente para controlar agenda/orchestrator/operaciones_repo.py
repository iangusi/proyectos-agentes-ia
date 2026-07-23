"""Persistencia de operaciones: activas (una por usuario) y archivadas en historial_completo."""
from datetime import datetime
from typing import Any, Optional

import config
from orchestrator.operacion_state import Operacion
from storage import json_store as store


def obtener_activa(id_usuario: int) -> Optional[Operacion]:
    activas = store.load(config.OPERACIONES_ACTIVAS_PATH, dict)
    data = activas.get(str(id_usuario))
    return Operacion.from_dict(data) if data else None


def guardar_activa(op: Operacion) -> None:
    activas = store.load(config.OPERACIONES_ACTIVAS_PATH, dict)
    activas[str(op.id_usuario)] = op.to_dict()
    store.save(config.OPERACIONES_ACTIVAS_PATH, activas)


def eliminar_activa(id_usuario: int) -> None:
    activas = store.load(config.OPERACIONES_ACTIVAS_PATH, dict)
    activas.pop(str(id_usuario), None)
    store.save(config.OPERACIONES_ACTIVAS_PATH, activas)


def registrar_evento(tipo_evento: str, id_usuario: int, id_operacion: str, detalle: Any = None) -> None:
    """Añade una entrada al historial_completo (auditoría permanente, nunca se envía al LLM)."""
    historial = store.load(config.HISTORIAL_COMPLETO_PATH, list)
    historial.append({
        "tipo_evento": tipo_evento,
        "id_usuario": id_usuario,
        "id_operacion": id_operacion,
        "timestamp": datetime.now().isoformat(timespec="seconds"),
        "detalle": detalle,
    })
    store.save(config.HISTORIAL_COMPLETO_PATH, historial)


def archivar(op: Operacion) -> None:
    registrar_evento("operacion_cerrada", op.id_usuario, op.id_operacion, op.to_dict())
    eliminar_activa(op.id_usuario)
