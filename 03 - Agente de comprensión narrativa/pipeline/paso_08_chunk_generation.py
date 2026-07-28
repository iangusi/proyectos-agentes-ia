"""Paso 8: divide una escena en chunks de ~600-800 tokens con overlap de 100 tokens.

Conteo de tokens vía tiktoken (cl100k_base) como proxy determinista y gratis del conteo real de
Gemini — la propia Planeación.txt ya trata el rango 600-800 como aproximado, así que un proxy
consistente es aceptable para decidir dónde cortar.
"""
from dataclasses import dataclass
import re

import config
from pipeline._texto_utils import contar_tokens as _contar_tokens
from pipeline._texto_utils import parrafos_con_offsets


@dataclass
class ChunkGenerado:
    sequence_number: int
    content_text: str
    start_offset: int  # relativo a la escena, del contenido propio (sin overlap)
    end_offset: int
    token_count: int  # del content_text completo, incluyendo overlap
    word_count: int
    overlap_before: int  # tokens de overlap prepuestos desde el chunk anterior


def _oraciones_con_offsets(inicio_base: int, texto: str) -> list[tuple[int, int, str]]:
    oraciones = []
    pos = 0
    for oracion in re.split(r"(?<=[.!?])\s+", texto):
        if not oracion:
            continue
        oraciones.append((inicio_base + pos, inicio_base + pos + len(oracion), oracion))
        pos += len(oracion) + 1
    return oraciones or [(inicio_base, inicio_base + len(texto), texto)]


def _unidades(texto_escena: str) -> list[tuple[int, int, str, int]]:
    """Unidades naturales (párrafo, o si es muy grande, oración) con (inicio, fin, texto, tokens)."""
    unidades = []
    for inicio, fin, parrafo in parrafos_con_offsets(texto_escena):
        tokens = _contar_tokens(parrafo)
        if tokens <= config.CHUNK_TOKENS_MAX:
            unidades.append((inicio, fin, parrafo, tokens))
        else:
            for o_inicio, o_fin, oracion in _oraciones_con_offsets(inicio, parrafo):
                unidades.append((o_inicio, o_fin, oracion, _contar_tokens(oracion)))
    return unidades


def ejecutar(texto_escena: str) -> list[ChunkGenerado]:
    if not texto_escena.strip():
        return []

    unidades = _unidades(texto_escena)
    chunks: list[ChunkGenerado] = []
    unidades_chunk_previo: list[tuple[int, int, str, int]] = []
    i = 0
    n = len(unidades)

    while i < n:
        actuales: list[tuple[int, int, str, int]] = []
        tokens_actuales = 0
        while i < n:
            unidad = unidades[i]
            if actuales and tokens_actuales + unidad[3] > config.CHUNK_TOKENS_MAX:
                break
            actuales.append(unidad)
            tokens_actuales += unidad[3]
            i += 1
            if tokens_actuales >= config.CHUNK_TOKENS_OBJETIVO:
                break

        inicio_core = actuales[0][0]
        fin_core = actuales[-1][1]
        texto_core = texto_escena[inicio_core:fin_core]

        texto_overlap = ""
        tokens_overlap = 0
        for unidad in reversed(unidades_chunk_previo):
            if tokens_overlap >= config.CHUNK_OVERLAP_TOKENS:
                break
            texto_overlap = unidad[2] + ("\n\n" + texto_overlap if texto_overlap else "")
            tokens_overlap += unidad[3]

        contenido_final = f"{texto_overlap}\n\n{texto_core}" if texto_overlap else texto_core
        chunks.append(
            ChunkGenerado(
                sequence_number=len(chunks),
                content_text=contenido_final,
                start_offset=inicio_core,
                end_offset=fin_core,
                token_count=_contar_tokens(contenido_final),
                word_count=len(contenido_final.split()),
                overlap_before=tokens_overlap,
            )
        )
        unidades_chunk_previo = actuales

    return chunks
