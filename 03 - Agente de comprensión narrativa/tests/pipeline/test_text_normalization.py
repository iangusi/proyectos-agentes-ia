import unicodedata

import config
from pipeline import paso_03_text_normalization as paso


def test_unifica_saltos_de_linea(tmp_path, monkeypatch):
    monkeypatch.setattr(config, "LIBROS_SUBIDOS_DIR", tmp_path)
    resultado = paso.ejecutar("Línea1\r\nLínea2\r\n", "libro-1")
    texto = (tmp_path / "libro-1" / "extracted" / "canonical.txt").read_text(encoding="utf-8")
    assert "\r" not in texto
    assert resultado.metricas["line_endings_normalized"] > 0


def test_colapsa_espacios_duplicados(tmp_path, monkeypatch):
    monkeypatch.setattr(config, "LIBROS_SUBIDOS_DIR", tmp_path)
    resultado = paso.ejecutar("Hola    mundo   cruel.", "libro-1")
    texto = (tmp_path / "libro-1" / "extracted" / "canonical.txt").read_text(encoding="utf-8")
    assert "Hola mundo cruel." in texto
    assert resultado.metricas["duplicate_spaces_collapsed"] >= 2


def test_une_lineas_sin_puntuacion_final(tmp_path, monkeypatch):
    monkeypatch.setattr(config, "LIBROS_SUBIDOS_DIR", tmp_path)
    crudo = "Elena caminó por la playa\ny miró el horizonte.\n\nMateo esperaba en el muelle."
    resultado = paso.ejecutar(crudo, "libro-1")
    texto = (tmp_path / "libro-1" / "extracted" / "canonical.txt").read_text(encoding="utf-8")
    assert "Elena caminó por la playa y miró el horizonte." in texto
    assert resultado.paragraph_count == 2
    assert resultado.metricas["wrapped_lines_joined"] >= 1


def test_no_une_lineas_que_terminan_en_puntuacion(tmp_path, monkeypatch):
    monkeypatch.setattr(config, "LIBROS_SUBIDOS_DIR", tmp_path)
    crudo = "Hola.\nAdiós."
    paso.ejecutar(crudo, "libro-1")
    texto = (tmp_path / "libro-1" / "extracted" / "canonical.txt").read_text(encoding="utf-8")
    assert "Hola.\nAdiós." in texto


def test_repara_palabra_dividida_por_guion(tmp_path, monkeypatch):
    monkeypatch.setattr(config, "LIBROS_SUBIDOS_DIR", tmp_path)
    crudo = "El faro esta-\nba encendido esa noche."
    paso.ejecutar(crudo, "libro-1")
    texto = (tmp_path / "libro-1" / "extracted" / "canonical.txt").read_text(encoding="utf-8")
    assert "estaba encendido esa noche." in texto
    assert "esta-" not in texto


def test_reduce_saltos_excesivos(tmp_path, monkeypatch):
    monkeypatch.setattr(config, "LIBROS_SUBIDOS_DIR", tmp_path)
    crudo = "Primero.\n\n\n\nSegundo."
    resultado = paso.ejecutar(crudo, "libro-1")
    texto = (tmp_path / "libro-1" / "extracted" / "canonical.txt").read_text(encoding="utf-8")
    assert "\n\n\n" not in texto
    assert resultado.metricas["blank_lines_removed"] >= 1


def test_normaliza_unicode_a_nfc(tmp_path, monkeypatch):
    monkeypatch.setattr(config, "LIBROS_SUBIDOS_DIR", tmp_path)
    descompuesto = "cafe" + "́"  # "e" + acento combinante -> "café" descompuesto
    resultado = paso.ejecutar(f"Tomamos un {descompuesto} por la tarde, muy largo.", "libro-1")
    texto = (tmp_path / "libro-1" / "extracted" / "canonical.txt").read_text(encoding="utf-8")
    assert texto == unicodedata.normalize("NFC", texto)
    assert "́" not in texto
    assert resultado.metricas["unicode_form"] == "NFC"


def test_metricas_y_conteos_presentes(tmp_path, monkeypatch):
    monkeypatch.setattr(config, "LIBROS_SUBIDOS_DIR", tmp_path)
    resultado = paso.ejecutar("Capítulo I\n\nElena llegó al faro.", "libro-1")
    assert resultado.character_count > 0
    assert resultado.word_count > 0
    assert resultado.paragraph_count == 2
    assert resultado.canonical_text_hash
    for clave in (
        "raw_character_count", "canonical_character_count", "canonical_text_hash",
        "unicode_form", "line_endings_normalized", "control_characters_removed",
        "duplicate_spaces_collapsed", "blank_lines_removed", "wrapped_lines_joined",
        "external_sections_removed", "output_path",
    ):
        assert clave in resultado.metricas
