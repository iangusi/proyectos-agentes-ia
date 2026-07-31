import pytest

from llm.schemas_extraccion import AnalisisLimitesEscena, LimiteEscena
from pipeline import paso_06b_scene_detection_llm as paso
from pipeline.paso_06_scene_detection import EscenaDetectada


def _escena_unica(texto: str) -> EscenaDetectada:
    return EscenaDetectada(
        sequence_number=0, title=None, content_text=texto, start_offset=0, end_offset=len(texto),
        detection_method="single_scene", boundary_confidence=1.0,
    )


def test_debe_subdividir_segun_solo_el_umbral_de_palabras():
    corta = _escena_unica("Elena caminó por la playa.")
    assert paso.debe_subdividir(corta) is False

    larga = _escena_unica("palabra " * 1000)
    assert paso.debe_subdividir(larga) is True


def test_debe_subdividir_tambien_para_escenas_de_separador_explicito():
    """Una escena ya delimitada por separadores explícitos puede ser igual de larga que una
    SINGLE_SCENE, y también necesita subdividirse antes de paso_13 (ver runner.py)."""
    larga_por_separador = EscenaDetectada(
        sequence_number=0, title=None, content_text="palabra " * 1000, start_offset=0,
        end_offset=8000, detection_method="separator", boundary_confidence=1.0,
    )
    assert paso.debe_subdividir(larga_por_separador) is True


def test_dividir_con_llm_usa_los_limites_devueltos(monkeypatch):
    parrafos = [f"Párrafo {i} de la escena." for i in range(4)]
    texto = "\n\n".join(parrafos)
    escena = _escena_unica(texto)

    def _falso_generar_structured(prompt, schema, **opciones):
        assert schema is AnalisisLimitesEscena
        return AnalisisLimitesEscena(limites=[LimiteEscena(posicion_parrafo=2, confianza=0.9)])

    monkeypatch.setattr(paso.gemini_client, "generar_structured", _falso_generar_structured)

    resultado = paso.dividir_con_llm(escena)
    assert len(resultado) == 2
    assert resultado[0].content_text == "\n\n".join(parrafos[:2])
    assert resultado[1].content_text == "\n\n".join(parrafos[2:])
    assert all(e.detection_method == "llm" for e in resultado)


def test_dividir_con_llm_ignora_limites_de_baja_confianza(monkeypatch):
    texto = "\n\n".join(f"Párrafo {i}." for i in range(4))
    escena = _escena_unica(texto)

    monkeypatch.setattr(
        paso.gemini_client, "generar_structured",
        lambda prompt, schema: AnalisisLimitesEscena(limites=[LimiteEscena(posicion_parrafo=2, confianza=0.1)]),
    )

    resultado = paso.dividir_con_llm(escena)
    assert len(resultado) == 1
    assert resultado[0].content_text == texto


def test_dividir_con_llm_sin_limites_conserva_escena_original(monkeypatch):
    texto = "\n\n".join(f"Párrafo {i}." for i in range(3))
    escena = _escena_unica(texto)
    monkeypatch.setattr(paso.gemini_client, "generar_structured", lambda prompt, schema: AnalisisLimitesEscena(limites=[]))
    resultado = paso.dividir_con_llm(escena)
    assert resultado == [escena]


def test_dividir_con_llm_ante_fallo_conserva_escena_original(monkeypatch):
    texto = "\n\n".join(f"Párrafo {i}." for i in range(3))
    escena = _escena_unica(texto)

    def _lanza(*args, **kwargs):
        raise RuntimeError("boom")

    monkeypatch.setattr(paso.gemini_client, "generar_structured", _lanza)
    resultado = paso.dividir_con_llm(escena)
    assert resultado == [escena]
