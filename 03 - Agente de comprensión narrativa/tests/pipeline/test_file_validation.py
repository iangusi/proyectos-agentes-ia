import config
from pipeline import paso_01_file_validation as paso


def test_archivo_valido(tmp_path):
    ruta = tmp_path / "libro.txt"
    ruta.write_text("Había una vez un faro. " * 30, encoding="utf-8")
    resultado = paso.ejecutar(ruta, "libro.txt")
    assert resultado.valid is True
    assert resultado.detected_type == "text/plain"
    assert resultado.encoding == "utf-8"
    assert resultado.sha256 and len(resultado.sha256) == 64
    assert resultado.errores == []


def test_archivo_inexistente(tmp_path):
    resultado = paso.ejecutar(tmp_path / "no_existe.txt", "no_existe.txt")
    assert resultado.valid is False
    assert "archivo no encontrado" in resultado.errores


def test_archivo_muy_pequeno_es_invalido(tmp_path):
    ruta = tmp_path / "corto.txt"
    ruta.write_text("hola", encoding="utf-8")
    resultado = paso.ejecutar(ruta, "corto.txt")
    assert resultado.valid is False
    assert any("corto" in e for e in resultado.errores)


def test_extension_no_soportada(tmp_path):
    ruta = tmp_path / "libro.epub"
    ruta.write_text("Había una vez un faro. " * 30, encoding="utf-8")
    resultado = paso.ejecutar(ruta, "libro.epub")
    assert resultado.valid is False
    assert any("extensión" in e for e in resultado.errores)


def test_archivo_no_utf8_es_invalido(tmp_path):
    ruta = tmp_path / "latin1.txt"
    ruta.write_bytes("Café con ñ, muy largo texto. ".encode("latin-1") * 20)
    resultado = paso.ejecutar(ruta, "latin1.txt")
    assert resultado.valid is False
    assert any("UTF-8" in e for e in resultado.errores)


def test_archivo_excede_tamano_maximo(tmp_path, monkeypatch):
    monkeypatch.setattr(config, "MAX_UPLOAD_BYTES", 100)
    ruta = tmp_path / "grande.txt"
    ruta.write_text("x" * 500, encoding="utf-8")
    resultado = paso.ejecutar(ruta, "grande.txt")
    assert resultado.valid is False
    assert any("tamaño máximo" in e for e in resultado.errores)
