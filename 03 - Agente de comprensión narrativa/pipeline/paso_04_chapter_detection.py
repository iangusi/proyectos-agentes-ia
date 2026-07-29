"""Paso 4: detecta encabezados de capítulo en el texto canónico, sin LLM.

Heurística (Planeación.txt), en tres señales combinadas — un párrafo de una sola línea, corto,
es candidato a encabezado si:

1. Contiene una palabra clave de PALABRAS_CLAVE_ENCABEZADO (ver más abajo) — señal fuerte,
   siempre se acepta.
2. Es, ignorando hasta 3 palabras de prefijo, un numeral romano o arábigo ("Canto I",
   "Capítulo 12", "12") y forma parte de una corrida de al menos _MIN_CORRIDA_NUMERADA
   candidatos con valores estrictamente crecientes en todo el documento — señal de numeración,
   independiente de qué palabra (si alguna) acompañe al número. Esto es lo que permite
   reconocer estilos de encabezado que no usan ninguna de las palabras clave conocidas (p. ej.
   "Canto I"…"Canto XXIV"), sin tener que hardcodear cada variante posible: una corrida larga de
   números consecutivos es, en sí misma, evidencia estructural de que se trata de divisiones de
   capítulo, sin importar el vocabulario usado.
3. Es mayormente mayúsculas, o un numeral solo que no llegó a formar una corrida ≥3 — señal
   débil, solo se acepta si aparece después de una sección suficientemente larga (evita falsos
   positivos como una línea de diálogo gritado en mayúsculas justo después de otro encabezado).

Si ninguna de las tres señales encuentra nada, o el resultado sigue pareciendo insuficiente para
un documento largo, el runner escala a pipeline/paso_04b_chapter_detection_llm.py.
"""
from dataclasses import dataclass
import re

from domain.enums import ChapterType
from pipeline._texto_utils import parrafos_con_offsets

# Lista editable: para soportar un nuevo estilo de encabezado con palabra clave fija, basta con
# agregarlo acá — no hace falta tocar la expresión regular.
PALABRAS_CLAVE_ENCABEZADO = [
    "prólogo", "prologo",
    "introducción", "introduccion",
    "epílogo", "epilogo",
    "interludio",
    "capítulo", "capitulo",
    "canto",
    "libro",
    "parte",
    "acto",
]

_PATRON_PALABRA_CLAVE = re.compile(
    r"^(" + "|".join(re.escape(p) for p in PALABRAS_CLAVE_ENCABEZADO) + r")\b", re.IGNORECASE
)
_PATRON_NUMERO_ROMANO = re.compile(r"^[IVXLCDM]+\.?$", re.IGNORECASE)
_PATRON_SOLO_NUMERO = re.compile(r"^\d+\.?$")
_MAX_PALABRAS_ENCABEZADO = 8
_MIN_CARACTERES_SECCION_PREVIA = 200

# Señal de numeración: cuántas palabras de prefijo se toleran antes del numeral ("Canto I" tiene
# 1) y cuántos candidatos consecutivos con valor creciente hacen falta para confiar en la corrida.
_MAX_PALABRAS_PREFIJO_NUMERAL = 3
_MIN_CORRIDA_NUMERADA = 3

_VALORES_ROMANOS = {"I": 1, "V": 5, "X": 10, "L": 50, "C": 100, "D": 500, "M": 1000}


@dataclass
class CapituloDetectado:
    sequence_number: int
    display_title: str
    chapter_type: str
    start_offset: int
    end_offset: int
    word_count: int


def _romano_a_entero(numero: str) -> int | None:
    numero = numero.upper()
    if not numero or any(c not in _VALORES_ROMANOS for c in numero):
        return None
    total = 0
    valor_anterior = 0
    for caracter in reversed(numero):
        valor = _VALORES_ROMANOS[caracter]
        if valor < valor_anterior:
            total -= valor
        else:
            total += valor
            valor_anterior = valor
    return total


def _valor_numeral_encabezado(candidato: str) -> int | None:
    """Extrae el valor numérico de un candidato tipo "<prefijo opcional> <numeral>", sin
    importar qué palabra(s) formen el prefijo (por eso "Canto I" y "Capítulo 12" se tratan igual
    que "I" o "12" solos)."""
    tokens = candidato.split()
    if not tokens or len(tokens) > _MAX_PALABRAS_PREFIJO_NUMERAL + 1:
        return None
    ultimo = tokens[-1].rstrip(".")
    if not ultimo:
        return None
    if ultimo.isdigit():
        return int(ultimo)
    return _romano_a_entero(ultimo)


def _es_encabezado_fuerte(texto: str) -> bool:
    return bool(_PATRON_PALABRA_CLAVE.match(texto))


def _es_encabezado_debil(texto: str) -> bool:
    if _PATRON_NUMERO_ROMANO.match(texto) or _PATRON_SOLO_NUMERO.match(texto):
        return True
    letras = [c for c in texto if c.isalpha()]
    return bool(letras) and sum(1 for c in letras if c.isupper()) / len(letras) >= 0.8


def clasificar_tipo_capitulo(texto_encabezado: str) -> str:
    t = texto_encabezado.lower()
    if "epílogo" in t or "epilogo" in t:
        return ChapterType.EPILOGUE.value
    if "prólogo" in t or "prologo" in t:
        return ChapterType.PROLOGUE.value
    if "interludio" in t:
        return ChapterType.INTERLUDE.value
    return ChapterType.CHAPTER.value


def parrafos_candidatos_capitulo(texto: str) -> list[tuple[int, int, str]]:
    """Párrafos de una sola línea, cortos, no vacíos: universo común de candidatos a encabezado
    que consumen las tres señales (y que también reutiliza paso_04b_chapter_detection_llm)."""
    candidatos = []
    for inicio, fin, parrafo in parrafos_con_offsets(texto):
        if "\n" in parrafo:
            continue  # los encabezados son párrafos de una sola línea
        candidato = parrafo.strip()
        if not candidato or len(candidato.split()) > _MAX_PALABRAS_ENCABEZADO:
            continue
        candidatos.append((inicio, fin, candidato))
    return candidatos


def _candidatos_por_palabra_clave_y_senal_debil(
    parrafos_candidatos: list[tuple[int, int, str]],
) -> list[tuple[int, int, str]]:
    candidatos = []
    ultimo_fin_aceptado = 0
    for inicio, fin, candidato in parrafos_candidatos:
        if _es_encabezado_fuerte(candidato):
            candidatos.append((inicio, fin, candidato))
            ultimo_fin_aceptado = fin
        elif _es_encabezado_debil(candidato) and (inicio - ultimo_fin_aceptado) >= _MIN_CARACTERES_SECCION_PREVIA:
            candidatos.append((inicio, fin, candidato))
            ultimo_fin_aceptado = fin
    return candidatos


def _candidatos_por_numeracion(
    parrafos_candidatos: list[tuple[int, int, str]],
) -> list[tuple[int, int, str]]:
    """Busca, entre los candidatos de todo el documento, la corrida más larga de valores
    numéricos estrictamente crecientes (sin importar el prefijo que los acompañe) y la devuelve
    completa si tiene al menos _MIN_CORRIDA_NUMERADA elementos."""
    numerados = []
    for inicio, fin, candidato in parrafos_candidatos:
        valor = _valor_numeral_encabezado(candidato)
        if valor is not None:
            numerados.append((inicio, fin, candidato, valor))

    mejor_corrida: list[tuple[int, int, str, int]] = []
    corrida_actual: list[tuple[int, int, str, int]] = []
    for item in numerados:
        if corrida_actual and item[3] <= corrida_actual[-1][3]:
            corrida_actual = []
        corrida_actual.append(item)
        if len(corrida_actual) > len(mejor_corrida):
            mejor_corrida = corrida_actual

    if len(mejor_corrida) < _MIN_CORRIDA_NUMERADA:
        return []
    return [(inicio, fin, texto) for inicio, fin, texto, _valor in mejor_corrida]


def _candidatos_encabezado(texto: str) -> list[tuple[int, int, str]]:
    parrafos_candidatos = parrafos_candidatos_capitulo(texto)

    candidatos_base = _candidatos_por_palabra_clave_y_senal_debil(parrafos_candidatos)
    candidatos_numerados = _candidatos_por_numeracion(parrafos_candidatos)

    fusion = {inicio: (inicio, fin, texto) for inicio, fin, texto in candidatos_base}
    for inicio, fin, texto in candidatos_numerados:
        fusion.setdefault(inicio, (inicio, fin, texto))

    return [fusion[inicio] for inicio in sorted(fusion)]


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
                chapter_type=clasificar_tipo_capitulo(titulo),
                start_offset=inicio,
                end_offset=fin_capitulo,
                word_count=len(contenido.split()),
            )
        )
    return capitulos
