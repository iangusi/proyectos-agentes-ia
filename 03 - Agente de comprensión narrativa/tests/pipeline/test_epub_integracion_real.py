"""Prueba de integración local del soporte EPUB: corre paso_01 → paso_02 → paso_03 → paso_04
(deterministas, sin red) contra el EPUB real de data/libros_prueba/, para verificar que la
extracción de texto y la segmentación de capítulos funcionan bien sobre un libro real y grande —
sin tocar Supabase/Qdrant/Gemini (paso_05 en adelante). No es la prueba "total" del pipeline de 16
pasos, deliberadamente: correrla consumiría cuota de Gemini y tomaría minutos.
"""
from pathlib import Path

import pytest

import config
from pipeline import (
    paso_01_file_validation,
    paso_02_text_extraction,
    paso_03_text_normalization,
    paso_04_chapter_detection,
    paso_04b_chapter_detection_llm,
)

_RUTA_DUNE = config.LIBROS_PRUEBA_DIR / "1DUNE-libro original de 1965-Frank Herbert.epub"

pytestmark = pytest.mark.skipif(not _RUTA_DUNE.exists(), reason="fixture EPUB real no está en el repo")


@pytest.fixture(autouse=True)
def _prohibir_llamada_llm(monkeypatch):
    """Red de seguridad: si algo hiciera que la heurística determinista se vea insuficiente, este
    test debe fallar en vez de disparar una llamada real a Gemini (que consume cuota)."""
    def _fallar_si_se_llama(*args, **kwargs):
        raise AssertionError("no debía invocarse el fallback LLM en esta prueba local")

    monkeypatch.setattr(paso_04b_chapter_detection_llm, "detectar_con_llm", _fallar_si_se_llama)


def test_validacion_epub_real(tmp_path):
    resultado = paso_01_file_validation.ejecutar(_RUTA_DUNE, _RUTA_DUNE.name)
    assert resultado.valid is True
    assert resultado.detected_type == "application/epub+zip"
    assert resultado.character_estimate is not None and resultado.character_estimate > 1_000_000


def test_extraccion_y_segmentacion_de_capitulos_epub_real(tmp_path, monkeypatch):
    monkeypatch.setattr(config, "LIBROS_SUBIDOS_DIR", tmp_path)

    resultado_extraccion = paso_02_text_extraction.ejecutar(_RUTA_DUNE, "dune-test")
    assert resultado_extraccion.character_count > 1_000_000
    assert resultado_extraccion.word_estimate > 200_000

    texto_raw = (tmp_path / resultado_extraccion.raw_text_path).read_text(encoding="utf-8")
    resultado_normalizacion = paso_03_text_normalization.ejecutar(texto_raw, "dune-test")
    texto_canonico = (tmp_path / resultado_normalizacion.canonical_text_path).read_text(encoding="utf-8")

    capitulos = paso_04_chapter_detection.ejecutar(texto_canonico)

    # No debe caer en el fallback de "todo el libro es un único capítulo" ni requerir el LLM: la
    # corrida numerada "Capítulo 1"..."Capítulo N" (recuperada vía el atributo `title` de los <h2>
    # decorativos del EPUB, ver pipeline/_epub_utils.py) es señal fuerte y suficiente por sí sola.
    assert not paso_04b_chapter_detection_llm.debe_reintentar(capitulos, texto_canonico)
    assert 40 <= len(capitulos) <= 80

    titulos_capitulo = [c.display_title for c in capitulos if c.display_title.startswith("Capítulo")]
    assert len(titulos_capitulo) >= 40, "la mayoría de los capítulos reales deben reconocerse por la palabra clave 'Capítulo'"
    assert titulos_capitulo[0] == "Capítulo 1"

    # Los capítulos reales (no las entradas cortas de apéndice/epígrafe) tienen contenido sustancial.
    capitulos_reales = [c for c in capitulos if c.display_title.startswith("Capítulo")]
    assert all(c.word_count > 500 for c in capitulos_reales[:10])

    # El orden de lectura se preserva: cada capítulo empieza después de que termina el anterior.
    for anterior, siguiente in zip(capitulos, capitulos[1:]):
        assert anterior.end_offset == siguiente.start_offset
        assert anterior.start_offset < anterior.end_offset
