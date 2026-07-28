"""Paso 2: decodifica el archivo validado, retira marcas técnicas y guarda raw.txt."""
from dataclasses import dataclass
from pathlib import Path
import hashlib

import config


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


def ejecutar(ruta_archivo: Path, book_id: str) -> ResultadoExtraccion:
    contenido_bytes = ruta_archivo.read_bytes()
    texto = contenido_bytes.decode("utf-8")
    texto = _retirar_marcas_tecnicas(texto)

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
