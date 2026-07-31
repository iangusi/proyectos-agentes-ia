"""Contratos de salida estructurada de la SÍNTESIS por capítulo (paso 14b del pipeline).

Diferencia clave con llm/schemas_extraccion.py: aquellos modelos describen *hechos observados en
una escena* (metadato para recuperación); estos describen *prosa escrita para un humano que no ha
leído el libro*. Por eso aquí casi todos los campos son texto libre obligatorio y ninguno es una
etiqueta.

Todo lo que produce este módulo se persiste asociado a un `chapter_id`, así que hereda gratis el
filtrado anti-spoiler por progreso del lector que ya aplica services/progreso_service.py — nunca
hay que reimplementarlo aquí.
"""
from pydantic import BaseModel


class DossierPersonajeCapitulo(BaseModel):
    """Retrato de un personaje TAL COMO SE LE CONOCE al terminar este capítulo.

    Nunca es acumulativo hacia el futuro: se reconstruye por forward-scan de los capítulos ya
    leídos en services/personajes_service.obtener_ficha, igual que description/status_text.
    """

    nombre_canonico: str
    retrato: str
    estado_actual: str
    motivacion: str
    arco_hasta_aqui: str
    rol_en_la_historia: str


class RelacionExplicada(BaseModel):
    personaje_a: str
    personaje_b: str
    explicacion: str


class SintesisCapitulo(BaseModel):
    """Dos longitudes del MISMO relato, no dos tipos de contenido.

    Antes había además `que_cambio`, `por_que_importa`, `conceptos_clave` y `preguntas_abiertas`:
    cuatro apartados etiquetados que convertían el capítulo en una ficha de estudio. Se sustituyen
    por `resumen_breve` (lo que se lee de un vistazo para seguir el hilo) y `resumen_extenso` (el
    capítulo contado entero), que es lo que pide la divulgación progresiva de la línea de tiempo.
    """

    resumen_breve: str
    resumen_extenso: str
    dossiers: list[DossierPersonajeCapitulo] = []
    relaciones_explicadas: list[RelacionExplicada] = []
    # Digest de TODA la historia hasta este capítulo, tamaño acotado sin importar cuántos capítulos
    # lleve el libro: alimenta la síntesis del SIGUIENTE capítulo en vez de reenviar cada resumen
    # anterior sin límite (ver paso_14b_chapter_synthesis.py::_contexto_capitulos_anteriores).
    resumen_acumulado_historia: str
