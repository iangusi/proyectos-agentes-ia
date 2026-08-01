import config
from pipeline import paso_02_text_extraction as paso
from tests.pipeline._epub_fixtures import crear_epub_sintetico


def test_extraccion_basica_escribe_raw_txt(tmp_path, monkeypatch):
    monkeypatch.setattr(config, "LIBROS_SUBIDOS_DIR", tmp_path)
    ruta = tmp_path / "origen.txt"
    ruta.write_text("Elena miró el mar.\nEra de noche.\n", encoding="utf-8")

    resultado = paso.ejecutar(ruta, "libro-1")

    assert resultado.encoding == "utf-8"
    assert resultado.character_count > 0
    assert resultado.word_estimate == 7
    destino = tmp_path / "libro-1" / "extracted" / "raw.txt"
    assert destino.exists()
    assert "Elena miró el mar." in destino.read_text(encoding="utf-8")


def test_extraccion_retira_bom_y_nulos(tmp_path, monkeypatch):
    monkeypatch.setattr(config, "LIBROS_SUBIDOS_DIR", tmp_path)
    ruta = tmp_path / "origen.txt"
    contenido = "﻿Hola mundo.\x00\x00"
    ruta.write_bytes(contenido.encode("utf-8"))

    resultado = paso.ejecutar(ruta, "libro-2")

    texto_guardado = (tmp_path / "libro-2" / "extracted" / "raw.txt").read_text(encoding="utf-8")
    assert not texto_guardado.startswith("﻿")
    assert "\x00" not in texto_guardado


def test_extraccion_texto_vacio_lanza_error(tmp_path, monkeypatch):
    monkeypatch.setattr(config, "LIBROS_SUBIDOS_DIR", tmp_path)
    ruta = tmp_path / "vacio.txt"
    ruta.write_bytes("﻿\x00".encode("utf-8"))

    try:
        paso.ejecutar(ruta, "libro-3")
        assert False, "debía lanzar ValueError"
    except ValueError:
        pass


def test_extraccion_repara_mojibake(tmp_path, monkeypatch):
    monkeypatch.setattr(config, "LIBROS_SUBIDOS_DIR", tmp_path)
    texto_correcto = "Canto I\n\nOdiseo miró el océano. ¡Qué aventura! ¿Volverá a Ítaca?"
    # Simula un archivo cuyos bytes UTF-8 originales fueron re-decodificados como Latin-1 antes
    # de guardarse (el caso real: "Ã³", "Â¡", etc. en vez de "ó", "¡").
    texto_mojibake = texto_correcto.encode("utf-8").decode("latin-1")
    ruta = tmp_path / "origen.txt"
    ruta.write_bytes(texto_mojibake.encode("utf-8"))

    paso.ejecutar(ruta, "libro-4")

    texto_guardado = (tmp_path / "libro-4" / "extracted" / "raw.txt").read_text(encoding="utf-8")
    assert texto_guardado == texto_correcto
    assert "Ã" not in texto_guardado
    assert "Â" not in texto_guardado


def test_extraccion_no_modifica_texto_ya_correcto(tmp_path, monkeypatch):
    monkeypatch.setattr(config, "LIBROS_SUBIDOS_DIR", tmp_path)
    texto_correcto = "Canto I\n\nOdiseo miró el océano. ¡Qué aventura! ¿Volverá a Ítaca?"
    ruta = tmp_path / "origen.txt"
    ruta.write_bytes(texto_correcto.encode("utf-8"))

    paso.ejecutar(ruta, "libro-5")

    texto_guardado = (tmp_path / "libro-5" / "extracted" / "raw.txt").read_text(encoding="utf-8")
    assert texto_guardado == texto_correcto


def test_extraccion_epub_escribe_raw_txt_con_capitulos(tmp_path, monkeypatch):
    monkeypatch.setattr(config, "LIBROS_SUBIDOS_DIR", tmp_path)
    ruta = tmp_path / "origen.epub"
    crear_epub_sintetico(ruta, [
        "<html><body><h1>Capítulo 1</h1><p>Elena miró el mar.</p><p>Era de noche.</p></body></html>",
        "<html><head><title>Capítulo 2</title></head>"
        '<body><h2 title="Capítulo 2"><img/></h2><p>El faro se encendió.</p></body></html>',
    ])

    resultado = paso.ejecutar(ruta, "libro-epub-1")

    assert resultado.character_count > 0
    texto_guardado = (tmp_path / "libro-epub-1" / "extracted" / "raw.txt").read_text(encoding="utf-8")
    assert "Capítulo 1" in texto_guardado
    assert "Elena miró el mar." in texto_guardado
    assert "Capítulo 2" in texto_guardado
    assert "El faro se encendió." in texto_guardado
    # el capítulo 2 detecta su título vía el atributo title del <h2> vacío (caso real de EPUBs
    # con encabezados decorativos, p. ej. una imagen sin texto)
    assert texto_guardado.index("Capítulo 1") < texto_guardado.index("Capítulo 2")
