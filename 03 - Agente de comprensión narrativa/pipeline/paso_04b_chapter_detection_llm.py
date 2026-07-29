"""Paso 4b: detecta encabezados de capítulo con LLM cuando la heurística determinista de
paso_04_chapter_detection no encuentra suficiente evidencia estructural (ni palabra clave
conocida ni una corrida de numerales consecutivos) y el libro es demasiado largo para ser
plausiblemente un único capítulo.

No se le manda el libro completo al LLM: se le manda solo el mismo universo de candidatos
(párrafos cortos y aislados) que ya evalúa paso_04, para que decida cuáles son en verdad
encabezados de una nueva división narrativa — sin necesitar ninguna lista de palabras clave,
porque razona semánticamente sobre marcadores, números, palabras sueltas o frases cortas.
"""
from domain.enums import ChapterType
from integrations import gemini_client
from llm.schemas_extraccion import AnalisisLimitesCapitulo
from pipeline.paso_04_chapter_detection import CapituloDetectado, clasificar_tipo_capitulo, parrafos_candidatos_capitulo

_UMBRAL_PALABRAS_PARA_REINTENTAR = 3000
_CONFIANZA_MINIMA = 0.6
_LARGO_EXCERPT = 200

_INSTRUCCIONES = """Eres un analista editorial. Recibes una lista de líneas cortas y aisladas
(rodeadas de líneas en blanco) extraídas de un libro completo, numeradas desde 0 en el orden en
que aparecen. Algunas de ellas son encabezados que marcan el inicio de un nuevo capítulo, canto,
parte, libro o división narrativa similar; otras son solo líneas de diálogo, exclamaciones u
otro texto corto que no marca ninguna división. Los encabezados pueden ser un marcador
decorativo, un número solo, una palabra, una frase corta, o una combinación de estas — no hay
una palabra fija que buscar. Identifica cuáles de las líneas listadas son realmente encabezados
de una nueva división narrativa. Si ninguna lo es, responde con una lista de límites vacía."""


def debe_reintentar(capitulos: list[CapituloDetectado], texto_canonico: str) -> bool:
    return len(capitulos) <= 1 and len(texto_canonico.split()) >= _UMBRAL_PALABRAS_PARA_REINTENTAR


def detectar_con_llm(texto_canonico: str) -> list[CapituloDetectado]:
    """Si el LLM no propone encabezados válidos (vacíos, fuera de rango, baja confianza), se
    conserva el fallback de "Capítulo único" — nunca se descarta contenido por un fallo del LLM."""
    capitulo_unico = [
        CapituloDetectado(
            sequence_number=0,
            display_title="Capítulo único",
            chapter_type=ChapterType.CHAPTER.value,
            start_offset=0,
            end_offset=len(texto_canonico),
            word_count=len(texto_canonico.split()),
        )
    ]

    candidatos = parrafos_candidatos_capitulo(texto_canonico)
    if not candidatos:
        return capitulo_unico

    listado = "\n".join(f"[{i}] {texto[:_LARGO_EXCERPT]}" for i, (_, _, texto) in enumerate(candidatos))
    prompt = f"{_INSTRUCCIONES}\n\n## Líneas candidatas\n{listado}"

    try:
        analisis = gemini_client.generar_structured(prompt, AnalisisLimitesCapitulo)
    except Exception:
        return capitulo_unico

    indices = sorted(
        {
            l.indice_candidato
            for l in analisis.limites
            if l.confianza >= _CONFIANZA_MINIMA and 0 <= l.indice_candidato < len(candidatos)
        }
    )
    if not indices:
        return capitulo_unico

    encabezados = [candidatos[i] for i in indices]
    capitulos = []
    for i, (inicio, _fin_encabezado, titulo) in enumerate(encabezados):
        fin_capitulo = encabezados[i + 1][0] if i + 1 < len(encabezados) else len(texto_canonico)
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
