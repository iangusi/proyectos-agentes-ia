"""Extracción de texto plano desde EPUB, compartida entre paso_01 (validación) y paso_02
(extracción real) para no parsear el contenedor dos veces con lógicas distintas.

El texto de salida respeta el mismo contrato que un .txt bien formado: párrafos separados por
"\n\n", con el título de cada documento del spine como línea independiente antes de su cuerpo —
así paso_04_chapter_detection (regex sobre texto plano) puede reconocer los capítulos sin saber
que el origen fue un EPUB.
"""
from pathlib import Path

from bs4 import BeautifulSoup
from ebooklib import epub

_ETIQUETAS_ENCABEZADO = ("h1", "h2", "h3", "h4", "h5", "h6")


class ErrorEpubInvalido(Exception):
    pass


def _titulo_documento(soup: BeautifulSoup) -> str:
    """Título de capítulo de un documento del spine: texto visible del primer encabezado; si el
    encabezado es puramente decorativo (p. ej. una imagen sin texto, caso real de Dune), cae al
    atributo `title` del propio encabezado. Si no hay ningún encabezado, no hay título (el cuerpo
    del documento igual se incluye; solo no aporta señal de encabezado a paso_04).

    No se usa `<head><title>` como fallback: `ebooklib` reconstruye el `<head>` de cada documento
    al leerlo (`EpubHtml.get_content()` descarta el `<head>` original), así que el `<title>` real
    del archivo XHTML nunca sobrevive el parseo — solo lo que está dentro del `<body>` es fiable.
    """
    encabezado = soup.find(_ETIQUETAS_ENCABEZADO)
    if encabezado is None:
        return ""
    texto = encabezado.get_text(" ", strip=True)
    if texto:
        return texto
    return encabezado.get("title", "").strip()


def _cuerpo_documento(soup: BeautifulSoup) -> str:
    parrafos = [p.get_text(" ", strip=True) for p in soup.find_all("p")]
    parrafos = [p for p in parrafos if p]
    return "\n\n".join(parrafos)


def extraer_texto_plano(ruta_archivo: Path) -> str:
    try:
        libro = epub.read_epub(str(ruta_archivo))
    except Exception as e:
        raise ErrorEpubInvalido(f"no se pudo leer el EPUB: {e}") from e

    bloques: list[str] = []
    for idref, _linear in libro.spine:
        item = libro.get_item_with_id(idref)
        if item is None:
            continue
        soup = BeautifulSoup(item.get_content(), "html.parser")
        titulo = _titulo_documento(soup)
        cuerpo = _cuerpo_documento(soup)
        if not cuerpo:
            continue
        bloque = f"{titulo}\n\n{cuerpo}" if titulo else cuerpo
        bloques.append(bloque)

    if not bloques:
        raise ErrorEpubInvalido("el EPUB no contiene ningún documento con texto")

    return "\n\n".join(bloques)
