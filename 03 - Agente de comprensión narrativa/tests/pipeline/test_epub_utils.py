import pytest

from pipeline import _epub_utils
from tests.pipeline._epub_fixtures import crear_epub_sintetico


def test_titulo_por_texto_visible_del_encabezado(tmp_path):
    ruta = tmp_path / "libro.epub"
    crear_epub_sintetico(ruta, [
        "<html><body><h1>Prólogo</h1><p>Contenido del prólogo.</p></body></html>",
    ])
    texto = _epub_utils.extraer_texto_plano(ruta)
    assert texto.startswith("Prólogo")


def test_titulo_cae_al_atributo_title_si_encabezado_esta_vacio(tmp_path):
    """Replica el caso real encontrado en el EPUB de prueba de Dune: el <h2> es decorativo (solo
    una imagen, sin texto), y el título de capítulo real vive en su atributo `title`."""
    ruta = tmp_path / "libro.epub"
    crear_epub_sintetico(ruta, [
        '<html><body><h2 title="Capítulo 7"><img alt="cuerda" src="cuerda.png"/></h2>'
        "<p>Cuerpo del capítulo.</p></body></html>",
    ])
    texto = _epub_utils.extraer_texto_plano(ruta)
    assert texto.startswith("Capítulo 7")


def test_documento_sin_ningun_titulo_no_revienta(tmp_path):
    ruta = tmp_path / "libro.epub"
    crear_epub_sintetico(ruta, [
        "<html><body><p>Solo un párrafo suelto, sin encabezado.</p></body></html>",
    ])
    texto = _epub_utils.extraer_texto_plano(ruta)
    assert texto == "Solo un párrafo suelto, sin encabezado."


def test_respeta_el_orden_del_spine(tmp_path):
    ruta = tmp_path / "libro.epub"
    crear_epub_sintetico(ruta, [
        "<html><body><h1>Capítulo 1</h1><p>Primero.</p></body></html>",
        "<html><body><h1>Capítulo 2</h1><p>Segundo.</p></body></html>",
        "<html><body><h1>Capítulo 3</h1><p>Tercero.</p></body></html>",
    ])
    texto = _epub_utils.extraer_texto_plano(ruta)
    assert texto.index("Primero.") < texto.index("Segundo.") < texto.index("Tercero.")


def test_documento_sin_parrafos_se_omite(tmp_path):
    """Páginas puramente decorativas (portada con solo una imagen, sin ningún <p>) no deben
    aportar bloques vacíos al texto concatenado."""
    ruta = tmp_path / "libro.epub"
    crear_epub_sintetico(ruta, [
        '<html><body><img src="portada.png"/></body></html>',
        "<html><body><h1>Capítulo 1</h1><p>Contenido real.</p></body></html>",
    ])
    texto = _epub_utils.extraer_texto_plano(ruta)
    assert texto == "Capítulo 1\n\nContenido real."


def test_epub_corrupto_lanza_error_epub_invalido(tmp_path):
    ruta = tmp_path / "corrupto.epub"
    ruta.write_bytes(b"no es un zip valido")
    with pytest.raises(_epub_utils.ErrorEpubInvalido):
        _epub_utils.extraer_texto_plano(ruta)
