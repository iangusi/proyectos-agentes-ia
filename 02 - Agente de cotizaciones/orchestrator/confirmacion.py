"""Gate de confirmación por reglas para las herramientas de escritura del modo administrador.

Solo aplica en modo administrador (en modo cliente las acciones de cotización se ejecutan
directamente, según la especificación). Basado en el mismo patrón de `../01/orchestrator/confirmacion.py`.
"""
import re
import unicodedata

_AFIRMATIVAS_PALABRAS = {
    "si", "sii", "siii", "sip", "confirmo", "confirmado", "dale", "ok", "okay", "vale",
    "correcto", "adelante", "hazlo", "claro", "afirmativo", "exacto", "perfecto",
}
_AFIRMATIVAS_FRASES = {"por supuesto", "de acuerdo", "asi es", "esta bien", "esta correcto"}

_FORMATEADORES = {
    "modificar_cotizacion": lambda a: f"modificar la cotización {a.get('id_cotizacion')} con estos cambios: {a.get('cambios')}",
    "crear_nueva_version_cotizacion": lambda a: f"crear una nueva versión de la cotización {a.get('id_cotizacion')} con estos cambios: {a.get('cambios')}",
    "confirmar_cotizacion": lambda a: f"confirmar la cotización {a.get('id_cotizacion')}",
    "marcar_caso": lambda a: f"marcar el caso {a.get('id_caso')} como '{a.get('estado')}'",
    "pausar_agente": lambda a: f"pausar al agente para la conversación {a.get('id_conversacion')}",
    "reactivar_agente": lambda a: f"reactivar al agente para la conversación {a.get('id_conversacion')} con nota: {a.get('nota')!r}",
}


def _normalizar(texto: str) -> str:
    texto = texto.strip().lower()
    sin_acentos = "".join(c for c in unicodedata.normalize("NFD", texto) if unicodedata.category(c) != "Mn")
    return re.sub(r"[^a-z0-9 ]", "", sin_acentos).strip()


def es_afirmativo(texto: str) -> bool:
    """Cualquier respuesta que no sea una afirmación clara se trata como NO confirmada (dirección
    segura por defecto): deja que el mensaje vuelva a pasar por Gemini como turno normal."""
    normalizado = _normalizar(texto)
    if not normalizado:
        return False
    palabras = set(normalizado.split())
    if palabras & _AFIRMATIVAS_PALABRAS:
        return True
    return any(frase in normalizado for frase in _AFIRMATIVAS_FRASES)


def construir_mensaje_confirmacion(nombre: str, argumentos: dict) -> str:
    formateador = _FORMATEADORES.get(nombre)
    detalle = formateador(argumentos) if formateador else f"{nombre}({argumentos})"
    detalle = detalle[0].upper() + detalle[1:]
    return f"¿Confirmar la siguiente operación? {detalle}."
