"""Helper compartido para construir EPUBs sintéticos mínimos en tests (no es un módulo de tests:
sin prefijo test_, pytest no lo colecciona)."""
from pathlib import Path
import zipfile

from ebooklib import epub


def crear_epub_sintetico(ruta: Path, documentos_html: list[str]) -> None:
    """Escribe en `ruta` un EPUB válido cuyo spine contiene, en orden, un documento XHTML por cada
    string de `documentos_html` (cada uno ya debe ser un <html>...</html> completo).

    Construye el contenedor a mano con zipfile en vez de usar epub.EpubBook + write_epub: el
    escritor de ebooklib reprocesa el HTML dado (descarta `<head>`/`<title>` originales y regenera
    su propia plantilla), lo cual no permite probar casos reales como un `<head><title>` propio o
    atributos arbitrarios en el `<head>` — exactamente el estilo con el que vienen los EPUB reales
    (ver el EPUB de prueba de Dune en data/libros_prueba/, generado por una herramienta externa).
    """
    manifest_items = []
    spine_items = []
    for i, html in enumerate(documentos_html):
        item_id = f"doc{i}"
        manifest_items.append(
            f'<item id="{item_id}" href="{item_id}.xhtml" media-type="application/xhtml+xml"/>'
        )
        spine_items.append(f'<itemref idref="{item_id}"/>')

    opf = f"""<?xml version="1.0" encoding="utf-8"?>
<package xmlns="http://www.idpf.org/2007/opf" version="3.0" unique-identifier="bookid">
  <metadata xmlns:dc="http://purl.org/dc/elements/1.1/">
    <dc:identifier id="bookid">id-test</dc:identifier>
    <dc:title>Libro sintético de prueba</dc:title>
    <dc:language>es</dc:language>
  </metadata>
  <manifest>
    {"".join(manifest_items)}
  </manifest>
  <spine>
    {"".join(spine_items)}
  </spine>
</package>"""

    container = """<?xml version="1.0" encoding="utf-8"?>
<container version="1.0" xmlns="urn:oasis:names:tc:opendocument:xmlns:container">
  <rootfiles>
    <rootfile full-path="OEBPS/content.opf" media-type="application/oebps-package+xml"/>
  </rootfiles>
</container>"""

    with zipfile.ZipFile(ruta, "w") as z:
        z.writestr("mimetype", "application/epub+zip", zipfile.ZIP_STORED)
        z.writestr("META-INF/container.xml", container)
        z.writestr("OEBPS/content.opf", opf)
        for i, html in enumerate(documentos_html):
            z.writestr(f"OEBPS/doc{i}.xhtml", html)
