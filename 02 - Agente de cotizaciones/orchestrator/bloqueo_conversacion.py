"""Serializa el procesamiento de mensajes de un mismo teléfono.

WhatsApp dispara un webhook por mensaje, y cada uno se procesa en background en su propio hilo
(ver api/webhook.py). Sin este lock, dos mensajes casi simultáneos del mismo número corren
procesar_mensaje_entrante en paralelo sobre la misma conversación, y como la lógica de negocio hace
"leer → decidir → escribir" en varios pasos (no solo el `insertar`/`actualizar` individual, que sí
está protegido por el lock por tabla del repositorio), eso deja carreras: filas de conversación
duplicadas, previous_interaction_id pisado, totales de cotización calculados sobre una foto
incompleta, etc.

Mismo patrón que storage/sheets_repo.py (_lock_de/_adquirir_lock): un lock por clave, guardado por
un lock global que protege la creación perezosa del diccionario. La clave es el teléfono (no
id_conversacion) porque también cubre la carrera de "conversación aún inexistente" en el primer
mensaje de un número nuevo.
"""
import logging
import threading
from contextlib import contextmanager

import config

logger = logging.getLogger(__name__)

_locks: dict[str, threading.Lock] = {}
_locks_guard = threading.Lock()


def _lock_de(telefono: str) -> threading.Lock:
    with _locks_guard:
        if telefono not in _locks:
            _locks[telefono] = threading.Lock()
        return _locks[telefono]


@contextmanager
def turno_exclusivo(telefono: str):
    """Bloquea hasta que ningún otro turno del mismo teléfono esté en curso. No afecta a otros
    teléfonos, que corren en paralelo sin esperar. Lanza TimeoutError si no se pudo adquirir el
    lock dentro de config.TIMEOUT_LOCK_CONVERSACION_SEGUNDOS, para nunca dejar un hilo bloqueado
    indefinidamente."""
    lock = _lock_de(telefono)
    if not lock.acquire(timeout=config.TIMEOUT_LOCK_CONVERSACION_SEGUNDOS):
        raise TimeoutError(
            f"No se pudo adquirir el lock de conversación para '{telefono}' tras "
            f"{config.TIMEOUT_LOCK_CONVERSACION_SEGUNDOS}s."
        )
    try:
        yield
    finally:
        lock.release()
