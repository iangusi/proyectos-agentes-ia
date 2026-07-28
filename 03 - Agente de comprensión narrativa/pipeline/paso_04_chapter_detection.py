"""Paso 4: detecta encabezados de capítulo en el texto canónico, sin LLM.

Heurística (Planeación.txt): un párrafo de una sola línea, corto, es candidato a encabezado si
contiene una palabra clave (capítulo/prólogo/introducción/epílogo/interludio) — señal fuerte,
siempre se acepta — o si es mayormente mayúsculas / un numeral romano o arábigo solo — señal
débil, solo se acepta si aparece después de una sección suficientemente larga (evita falsos
positivos como una línea de diálogo gritado en mayúsculas justo después de otro encabezado).
"""
from dataclasses import dataclass
import re

from domain.enums import ChapterType
from pipeline._texto_utils import parrafos_con_offsets

_PATRON_PALABRA_CLAVE = re.compile(
    r"^(pr[oó]logo|introducci[oó]n|ep[ií]logo|interludio|cap[ií]tulo)\b", re.IGNORECASE
)
_PATRON_NUMERO_ROMANO = re.compile(r"^[IVXLCDM]+\.?$")
_PATRON_SOLO_NUMERO = re.compile(r"^\d+\.?$")
_MAX_PALABRAS_ENCABEZADO = 8
_MIN_CARACTERES_SECCION_PREVIA = 200


@dataclass
class CapituloDetectado:
    sequence_number: int
    display_title: str
    chapter_type: str
    start_offset: int
    end_offset: int
    word_count: int


def _es_encabezado_fuerte(texto: str) -> bool:
    return bool(_PATRON_PALABRA_CLAVE.match(texto))


def _es_encabezado_debil(texto: str) -> bool:
    if _PATRON_NUMERO_ROMANO.match(texto) or _PATRON_SOLO_NUMERO.match(texto):
        return True
    letras = [c for c in texto if c.isalpha()]
    return bool(letras) and sum(1 for c in letras if c.isupper()) / len(letras) >= 0.8


def _clasificar_tipo(texto_encabezado: str) -> str:
    t = texto_encabezado.lower()
    if "epílogo" in t or "epilogo" in t:
        return ChapterType.EPILOGUE.value
    if "prólogo" in t or "prologo" in t:
        return ChapterType.PROLOGUE.value
    if "interludio" in t:
        return ChapterType.INTERLUDE.value
    return ChapterType.CHAPTER.value


def _candidatos_encabezado(texto: str) -> list[tuple[int, int, str]]:
    candidatos = []
    ultimo_fin_aceptado = 0
    for inicio, fin, parrafo in parrafos_con_offsets(texto):
        if "\n" in parrafo:
            continue  # los encabezados son párrafos de una sola línea
        candidato = parrafo.strip()
        palabras = candidato.split()
        if not candidato or len(palabras) > _MAX_PALABRAS_ENCABEZADO:
            continue
        if _es_encabezado_fuerte(candidato):
            candidatos.append((inicio, fin, candidato))
            ultimo_fin_aceptado = fin
        elif _es_encabezado_debil(candidato) and (inicio - ultimo_fin_aceptado) >= _MIN_CARACTERES_SECCION_PREVIA:
            candidatos.append((inicio, fin, candidato))
            ultimo_fin_aceptado = fin
    return candidatos


def ejecutar(texto_canonico: str) -> list[CapituloDetectado]:
    candidatos = _candidatos_encabezado(texto_canonico)

    if not candidatos:
        # Fallback: sin encabezados detectables, todo el libro es un único capítulo.
        return [
            CapituloDetectado(
                sequence_number=0,
                display_title="Capítulo único",
                chapter_type=ChapterType.CHAPTER.value,
                start_offset=0,
                end_offset=len(texto_canonico),
                word_count=len(texto_canonico.split()),
            )
        ]

    capitulos = []
    for i, (inicio, _fin_encabezado, titulo) in enumerate(candidatos):
        fin_capitulo = candidatos[i + 1][0] if i + 1 < len(candidatos) else len(texto_canonico)
        contenido = texto_canonico[inicio:fin_capitulo]
        capitulos.append(
            CapituloDetectado(
                sequence_number=i,
                display_title=titulo,
                chapter_type=_clasificar_tipo(titulo),
                start_offset=inicio,
                end_offset=fin_capitulo,
                word_count=len(contenido.split()),
            )
        )
    return capitulos
