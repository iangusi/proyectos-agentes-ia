"""Paso 2: decodifica el archivo validado, retira marcas técnicas, repara mojibake y guarda
raw.txt."""
from dataclasses import dataclass
from pathlib import Path
import hashlib

import config
from pipeline import _epub_utils

_MARCADORES_MOJIBAKE = ("Ã", "Â")


@dataclass
class ResultadoExtraccion:
    raw_text_path: str  # relativo a config.LIBROS_SUBIDOS_DIR
    encoding: str
    character_count: int
    line_count: int
    word_estimate: int
    raw_text_hash: str


def _retirar_marcas_tecnicas(texto: str) -> str:
    texto = texto.lstrip("﻿")  # BOM al inicio
    texto = texto.rstrip("\x00")  # caracteres nulos accidentales al final
    return texto


def _reparar_mojibake(texto: str) -> str:
    """Revierte el caso típico de un archivo UTF-8 cuyos bytes fueron re-interpretados como
    Latin-1 antes de guardarse (aparecen secuencias como "Ã³", "Â¡" en vez de "ó", "¡"). Solo se
    aplica la reparación si efectivamente reduce la cantidad de marcadores sospechosos, y nunca
    si el round-trip no es un UTF-8 válido — así un texto ya correcto (con o sin acentos) no se
    toca."""
    marcadores_antes = sum(texto.count(m) for m in _MARCADORES_MOJIBAKE)
    if marcadores_antes == 0:
        return texto
    try:
        reparado = texto.encode("latin-1").decode("utf-8")
    except (UnicodeDecodeError, UnicodeEncodeError):
        return texto
    marcadores_despues = sum(reparado.count(m) for m in _MARCADORES_MOJIBAKE)
    return reparado if marcadores_despues < marcadores_antes else texto


def ejecutar(ruta_archivo: Path, book_id: str) -> ResultadoExtraccion:
    if ruta_archivo.suffix.lower() == ".epub":
        texto = _epub_utils.extraer_texto_plano(ruta_archivo)
    else:
        texto = ruta_archivo.read_bytes().decode("utf-8")
    texto = _retirar_marcas_tecnicas(texto)
    texto = _reparar_mojibake(texto)

    if not texto.strip():
        raise ValueError("el texto extraído está vacío tras retirar marcas técnicas")

    destino = config.LIBROS_SUBIDOS_DIR / book_id / "extracted" / "raw.txt"
    destino.parent.mkdir(parents=True, exist_ok=True)
    destino.write_text(texto, encoding="utf-8")

    return ResultadoExtraccion(
        raw_text_path=f"{book_id}/extracted/raw.txt",
        encoding="utf-8",
        character_count=len(texto),
        line_count=len(texto.splitlines()),
        word_estimate=len(texto.split()),
        raw_text_hash=hashlib.sha256(texto.encode("utf-8")).hexdigest(),
    )
