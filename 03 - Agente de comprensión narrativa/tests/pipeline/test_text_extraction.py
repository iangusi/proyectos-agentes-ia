import config
from pipeline import paso_02_text_extraction as paso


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
