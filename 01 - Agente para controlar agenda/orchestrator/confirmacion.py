"""Gate de confirmación: decide si un mensaje del usuario confirma o rechaza una acción de escritura."""
import re
import unicodedata
from typing import Optional

from services import usuarios_service
from tools.registry import WRITE_TOOLS

_AFIRMATIVAS_PALABRAS = {
    "si", "sii", "siii", "sip", "confirmo", "confirmado", "dale", "ok", "okay", "vale",
    "correcto", "adelante", "hazlo", "claro", "afirmativo", "exacto", "perfecto",
}
_AFIRMATIVAS_FRASES = {"por supuesto", "de acuerdo", "asi es", "esta bien", "esta correcto"}


def es_escritura(nombre: str) -> bool:
    return nombre in WRITE_TOOLS


def _normalizar(texto: str) -> str:
    texto = texto.strip().lower()
    sin_acentos = "".join(c for c in unicodedata.normalize("NFD", texto) if unicodedata.category(c) != "Mn")
    return re.sub(r"[^a-z0-9 ]", "", sin_acentos).strip()


def es_afirmativo(texto: str) -> bool:
    """Cualquier respuesta que no sea una afirmación clara se trata como NO confirmada
    (dirección segura por defecto: permite que respuestas ambiguas o correcciones libres
    vuelvan a pasar por el LLM en vez de ejecutar la escritura por error).

    Compara por palabras/frases individuales (no el mensaje completo) para que respuestas
    como "Sí, confirmo" o "Ok, adelante" también cuenten como afirmativas.
    """
    normalizado = _normalizar(texto)
    if not normalizado:
        return False
    palabras = set(normalizado.split())
    if palabras & _AFIRMATIVAS_PALABRAS:
        return True
    return any(frase in normalizado for frase in _AFIRMATIVAS_FRASES)


def _nombres(usuarios: Optional[list]) -> str:
    if not usuarios:
        return "(sin usuarios)"
    return ", ".join(usuarios_service.obtener_nombres(usuarios))


def _fmt_crear_evento(params: dict) -> str:
    return (
        f"crear el evento '{params.get('titulo')}' el {params.get('fecha')} a las {params.get('hora')} "
        f"({params.get('duracion_minutos')} min) en {params.get('ubicacion')}, con {_nombres(params.get('usuarios'))}"
    )


def _fmt_crear_deadline(params: dict) -> str:
    return (
        f"crear la deadline '{params.get('titulo')}' con fecha límite {params.get('fecha')}, "
        f"prioridad {params.get('prioridad')}, estado '{params.get('estado')}', para {_nombres(params.get('usuarios'))}"
    )


def _fmt_marcar_deadline(params: dict) -> str:
    return f"marcar la deadline #{params.get('id_deadline')} como '{params.get('estado')}'"


def _fmt_modificar_deadline(params: dict) -> str:
    cambios = {k: v for k, v in params.items() if k != "id_deadline"}
    return f"modificar la deadline #{params.get('id_deadline')} con estos cambios: {cambios}"


def _fmt_modificar_evento(params: dict) -> str:
    cambios = {k: v for k, v in params.items() if k != "id_evento"}
    return f"modificar el evento #{params.get('id_evento')} con estos cambios: {cambios}"


def _fmt_eliminar_deadline(params: dict) -> str:
    return f"eliminar la deadline #{params.get('id_deadline')}"


def _fmt_eliminar_evento(params: dict) -> str:
    return f"eliminar el evento #{params.get('id_evento')}"


_FORMATEADORES = {
    "crear_evento": _fmt_crear_evento,
    "crear_deadline": _fmt_crear_deadline,
    "marcar_deadline": _fmt_marcar_deadline,
    "modificar_deadline": _fmt_modificar_deadline,
    "modificar_evento": _fmt_modificar_evento,
    "eliminar_deadline": _fmt_eliminar_deadline,
    "eliminar_evento": _fmt_eliminar_evento,
}


def construir_mensaje_confirmacion(nombre: str, params: dict) -> str:
    formateador = _FORMATEADORES.get(nombre)
    detalle = formateador(params) if formateador else f"{nombre}({params})"
    detalle = detalle[0].upper() + detalle[1:]
    return f"¿Confirmar la siguiente operación? {detalle}."
