"""Paso 6: detecta escenas dentro de un capítulo.

Esta versión cubre separadores explícitos (una línea compuesta solo de símbolos decorativos,
p. ej. "***" o "* * *") y el fallback de "capítulo = una sola escena" cuando no hay separadores.
El análisis de cambio narrativo vía LLM (para sub-dividir capítulos largos sin separadores
explícitos) se añade en pipeline/paso_06b_scene_detection_llm.py y lo invoca el runner solo
cuando la escena única resultante es demasiado grande para ser una sola unidad narrativa.
"""
from dataclasses import dataclass
import re

from domain.enums import DetectionMethod
from pipeline._texto_utils import parrafos_con_offsets

_PATRON_SEPARADOR = re.compile(r"^[*\-–—•○#~=][*\-–—•○#~=\s]{0,9}$")


@dataclass
class EscenaDetectada:
    sequence_number: int
    title: str | None
    content_text: str
    start_offset: int  # relativo al capítulo
    end_offset: int
    detection_method: str
    boundary_confidence: float


def _es_separador(parrafo: str) -> bool:
    return bool(_PATRON_SEPARADOR.match(parrafo.strip())) and "\n" not in parrafo


def ejecutar(texto_capitulo: str) -> list[EscenaDetectada]:
    if not texto_capitulo.strip():
        return []

    parrafos = parrafos_con_offsets(texto_capitulo)
    separadores = [i for i, (_, _, texto) in enumerate(parrafos) if _es_separador(texto)]

    if not separadores:
        return [
            EscenaDetectada(
                sequence_number=0,
                title=None,
                content_text=texto_capitulo,
                start_offset=0,
                end_offset=len(texto_capitulo),
                detection_method=DetectionMethod.SINGLE_SCENE.value,
                boundary_confidence=1.0,
            )
        ]

    escenas = []
    grupo_actual: list[int] = []
    indices_con_marca_fin = set(separadores)
    for i in range(len(parrafos)):
        if i in indices_con_marca_fin:
            if grupo_actual:
                escenas.append(_escena_desde_grupo(texto_capitulo, parrafos, grupo_actual, len(escenas)))
                grupo_actual = []
            continue
        grupo_actual.append(i)
    if grupo_actual:
        escenas.append(_escena_desde_grupo(texto_capitulo, parrafos, grupo_actual, len(escenas)))

    return escenas


def _escena_desde_grupo(
    texto_capitulo: str,
    parrafos: list[tuple[int, int, str]],
    indices_grupo: list[int],
    sequence_number: int,
) -> EscenaDetectada:
    inicio = parrafos[indices_grupo[0]][0]
    fin = parrafos[indices_grupo[-1]][1]
    return EscenaDetectada(
        sequence_number=sequence_number,
        title=None,
        content_text=texto_capitulo[inicio:fin],
        start_offset=inicio,
        end_offset=fin,
        detection_method=DetectionMethod.SEPARATOR.value,
        boundary_confidence=1.0,
    )
