"""Paso 1 del pipeline de ingesta: valida el archivo subido antes de tocar nada más.

No conoce el repositorio ni genera efectos secundarios: el rechazo de duplicados por hash es
responsabilidad de services/libros_service.py (necesita consultar books.source_hash).
"""
from dataclasses import dataclass, field
from pathlib import Path
import hashlib

import config


@dataclass
class ResultadoValidacion:
    valid: bool
    detected_type: str | None
    encoding: str | None
    byte_size: int
    sha256: str | None
    character_estimate: int | None
    errores: list[str] = field(default_factory=list)


def ejecutar(ruta_archivo: Path, filename_original: str) -> ResultadoValidacion:
    errores: list[str] = []

    if not ruta_archivo.exists():
        return ResultadoValidacion(
            valid=False, detected_type=None, encoding=None, byte_size=0,
            sha256=None, character_estimate=None, errores=["archivo no encontrado"],
        )

    byte_size = ruta_archivo.stat().st_size
    if byte_size == 0:
        errores.append("archivo vacío")
    if byte_size > config.MAX_UPLOAD_BYTES:
        errores.append(f"excede el tamaño máximo de {config.MAX_UPLOAD_MB}MB")
    if not filename_original.lower().endswith(".txt"):
        errores.append("extensión no soportada: solo se acepta .txt en este prototipo")

    contenido_bytes = ruta_archivo.read_bytes()
    sha256 = hashlib.sha256(contenido_bytes).hexdigest()

    detected_type: str | None = None
    encoding: str | None = None
    character_estimate: int | None = None
    try:
        texto = contenido_bytes.decode("utf-8")
        detected_type = "text/plain"
        encoding = "utf-8"
        character_estimate = len(texto)
        if character_estimate < config.MIN_CARACTERES_VALIDOS:
            errores.append("el contenido textual es demasiado corto para ser un libro válido")
    except UnicodeDecodeError:
        errores.append("el archivo no es UTF-8 válido")

    return ResultadoValidacion(
        valid=len(errores) == 0,
        detected_type=detected_type,
        encoding=encoding,
        byte_size=byte_size,
        sha256=sha256,
        character_estimate=character_estimate,
        errores=errores,
    )
