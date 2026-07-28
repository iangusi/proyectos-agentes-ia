"""Utilidades de texto compartidas entre pasos del pipeline (offsets de párrafos, conteo de tokens)."""
import re

import tiktoken

_ENCODER = tiktoken.get_encoding("cl100k_base")


def contar_tokens(texto: str) -> int:
    return len(_ENCODER.encode(texto))


def parrafos_con_offsets(texto: str) -> list[tuple[int, int, str]]:
    """Párrafos (bloques separados por una o más líneas en blanco) con sus offsets absolutos."""
    parrafos = []
    pos = 0
    for parte in re.split(r"(\n\n+)", texto):
        if parte.strip() == "":
            pos += len(parte)
            continue
        parrafos.append((pos, pos + len(parte), parte))
        pos += len(parte)
    return parrafos
