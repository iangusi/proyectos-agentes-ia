"""Paso 6b: sub-divide con LLM una escena única cuando es demasiado grande para ser una sola
unidad narrativa (extiende paso_06_scene_detection, que solo cubre separadores explícitos).
"""
import json

from domain.enums import DetectionMethod
from integrations import gemini_client
from llm.schemas_extraccion import AnalisisLimitesEscena
from pipeline._texto_utils import parrafos_con_offsets
from pipeline.paso_06_scene_detection import EscenaDetectada

_UMBRAL_PALABRAS_PARA_SUBDIVIDIR = 900
_CONFIANZA_MINIMA = 0.6

_INSTRUCCIONES = """Eres un analista narrativo. Recibes los párrafos de un capítulo (numerados
desde 0) que no tiene separadores explícitos de escena. Identifica en qué párrafo empieza cada
escena NUEVA (cambio de lugar, tiempo, punto de vista, o de evento/conversación principal). No
incluyas el párrafo 0 (siempre es el inicio implícito de la primera escena). Si todo el capítulo
es una sola escena, responde con una lista de límites vacía."""


def debe_subdividir(escena: EscenaDetectada) -> bool:
    """Se aplica sin importar `detection_method`: una escena entre separadores explícitos puede
    ser tan larga como una detectada como SINGLE_SCENE, y en ambos casos una escena de miles de
    palabras exige una extracción (paso 13) demasiado grande para una sola llamada al LLM."""
    return len(escena.content_text.split()) >= _UMBRAL_PALABRAS_PARA_SUBDIVIDIR


def dividir_con_llm(escena: EscenaDetectada) -> list[EscenaDetectada]:
    """Si el LLM no propone límites válidos (vacíos, fuera de rango, no crecientes), se
    conserva la escena original tal cual — nunca se descarta contenido por un fallo del LLM."""
    parrafos = parrafos_con_offsets(escena.content_text)
    if len(parrafos) < 2:
        return [escena]

    listado = "\n".join(f"[{i}] {texto[:200]}" for i, (_, _, texto) in enumerate(parrafos))
    prompt = f"{_INSTRUCCIONES}\n\n## Párrafos\n{listado}"

    try:
        analisis = gemini_client.generar_structured(prompt, AnalisisLimitesEscena)
    except Exception:
        return [escena]

    posiciones = sorted(
        {l.posicion_parrafo for l in analisis.limites if l.confianza >= _CONFIANZA_MINIMA and 0 < l.posicion_parrafo < len(parrafos)}
    )
    if not posiciones:
        return [escena]

    limites_confianza = {l.posicion_parrafo: l.confianza for l in analisis.limites}
    cortes = [0] + posiciones + [len(parrafos)]
    nuevas_escenas = []
    for i in range(len(cortes) - 1):
        idx_inicio, idx_fin = cortes[i], cortes[i + 1]
        inicio_relativo = parrafos[idx_inicio][0]
        fin_relativo = parrafos[idx_fin - 1][1]
        nuevas_escenas.append(
            EscenaDetectada(
                sequence_number=i,
                title=None,
                content_text=escena.content_text[inicio_relativo:fin_relativo],
                start_offset=escena.start_offset + inicio_relativo,
                end_offset=escena.start_offset + fin_relativo,
                detection_method=DetectionMethod.LLM.value,
                boundary_confidence=limites_confianza.get(idx_inicio, 1.0) if i > 0 else 1.0,
            )
        )
    return nuevas_escenas
