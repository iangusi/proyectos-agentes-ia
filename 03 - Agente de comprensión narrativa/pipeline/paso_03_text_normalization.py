"""Paso 3: normaliza el texto crudo a un canonical.txt estable, con reglas 100% deterministas.

Reglas de unión de líneas cortadas artificialmente (hard-wrap de libros en texto plano), tal como
las especifica Planeación.txt: dos líneas consecutivas dentro del mismo párrafo se unen si la
primera NO termina en punto/interrogación/exclamación. Un caso previo separado (no mencionado
explícitamente en la doc pero necesario en la práctica) es la palabra partida por guion al final
de línea: se repara concatenando sin espacio ni guion, antes de aplicar la regla general.
"""
from dataclasses import dataclass
import hashlib
import re
import unicodedata

import config

_CARACTERES_INVISIBLES = re.compile(
    r"[​‌‍﻿­]"  # zero-width space/joiners, BOM residual, soft hyphen
)
_CONTROL_NO_IMPRIMIBLE = re.compile(r"[\x00-\x08\x0b\x0c\x0e-\x1f\x7f]")
_ESPACIOS_DUPLICADOS = re.compile(r"[ \t]{2,}")
_SALTOS_EXCESIVOS = re.compile(r"\n{3,}")
_FIN_ORACION = (".", "?", "!", "…", '"', "”", "»")
_PALABRA_PARTIDA = re.compile(r"[A-Za-zÁÉÍÓÚÑáéíóúñ]-$")


@dataclass
class ResultadoNormalizacion:
    canonical_text_path: str  # relativo a config.LIBROS_SUBIDOS_DIR
    canonical_text_hash: str
    character_count: int
    word_count: int
    paragraph_count: int
    line_count: int
    metricas: dict


def _unir_lineas_parrafo(lineas: list[str]) -> tuple[str, int]:
    """Une líneas hard-wrapped dentro de un mismo párrafo. Devuelve (texto_unido, lineas_unidas)."""
    if not lineas:
        return "", 0
    resultado = [lineas[0]]
    lineas_unidas = 0
    for linea in lineas[1:]:
        anterior = resultado[-1]
        if _PALABRA_PARTIDA.search(anterior):
            resultado[-1] = anterior[:-1] + linea.lstrip()
            lineas_unidas += 1
        elif anterior.rstrip() and not anterior.rstrip().endswith(_FIN_ORACION):
            resultado[-1] = anterior.rstrip() + " " + linea.lstrip()
            lineas_unidas += 1
        else:
            resultado.append(linea)
    return "\n".join(resultado), lineas_unidas


def _normalizar_parrafos(texto: str) -> tuple[str, int]:
    parrafos = texto.split("\n\n")
    unidos_total = 0
    nuevos_parrafos = []
    for parrafo in parrafos:
        lineas = [l for l in parrafo.split("\n")]
        texto_unido, unidos = _unir_lineas_parrafo(lineas)
        unidos_total += unidos
        nuevos_parrafos.append(texto_unido)
    return "\n\n".join(nuevos_parrafos), unidos_total


def ejecutar(texto_raw: str, book_id: str) -> ResultadoNormalizacion:
    raw_character_count = len(texto_raw)

    # 1. Unificar saltos de línea
    texto = texto_raw.replace("\r\n", "\n").replace("\r", "\n")
    saltos_normalizados = raw_character_count - len(texto)  # cuenta \r eliminados

    # 2. Eliminar caracteres invisibles / de control
    texto, n_invisibles = _CARACTERES_INVISIBLES.subn("", texto)
    texto, n_control = _CONTROL_NO_IMPRIMIBLE.subn("", texto)
    control_removidos = n_invisibles + n_control

    # 3. Limpiar espacios duplicados (dentro de una línea, no toca saltos de línea) y bordes de línea
    texto, espacios_colapsados = _ESPACIOS_DUPLICADOS.subn(" ", texto)
    texto = "\n".join(linea.strip() for linea in texto.split("\n"))

    # 4. Reducir saltos excesivos (máximo una línea en blanco entre párrafos) — debe ir ANTES de
    # partir por "\n\n" para que cada párrafo quede delimitado por exactamente un separador.
    texto, n_saltos_excesivos = _SALTOS_EXCESIVOS.subn("\n\n", texto)

    # 5. Unir líneas cortadas artificialmente + reparar palabras divididas
    texto, lineas_unidas = _normalizar_parrafos(texto)

    # 6. Normalización Unicode NFC
    texto = unicodedata.normalize("NFC", texto)
    texto = texto.strip() + "\n"

    canonical_hash = hashlib.sha256(texto.encode("utf-8")).hexdigest()

    destino = config.LIBROS_SUBIDOS_DIR / book_id / "extracted" / "canonical.txt"
    destino.parent.mkdir(parents=True, exist_ok=True)
    destino.write_text(texto, encoding="utf-8")

    parrafos = [p for p in texto.split("\n\n") if p.strip()]

    metricas = {
        "raw_character_count": raw_character_count,
        "canonical_character_count": len(texto),
        "canonical_text_hash": canonical_hash,
        "unicode_form": "NFC",
        "line_endings_normalized": saltos_normalizados,
        "control_characters_removed": control_removidos,
        "duplicate_spaces_collapsed": espacios_colapsados,
        "blank_lines_removed": n_saltos_excesivos,
        "wrapped_lines_joined": lineas_unidas,
        "external_sections_removed": 0,
        "output_path": f"{book_id}/extracted/canonical.txt",
    }

    return ResultadoNormalizacion(
        canonical_text_path=f"{book_id}/extracted/canonical.txt",
        canonical_text_hash=canonical_hash,
        character_count=len(texto),
        word_count=len(texto.split()),
        paragraph_count=len(parrafos),
        line_count=len(texto.splitlines()),
        metricas=metricas,
    )
