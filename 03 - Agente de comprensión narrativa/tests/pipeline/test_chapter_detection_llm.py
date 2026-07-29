from llm.schemas_extraccion import AnalisisLimitesCapitulo, LimiteCapitulo
from pipeline import paso_04_chapter_detection
from pipeline import paso_04b_chapter_detection_llm as paso


def test_debe_reintentar_solo_si_hay_a_lo_sumo_un_capitulo_y_supera_umbral():
    corto = [paso_04_chapter_detection.CapituloDetectado(0, "Capítulo único", "chapter", 0, 10, 5)]
    assert paso.debe_reintentar(corto, "palabra " * 100) is False

    largo = [paso_04_chapter_detection.CapituloDetectado(0, "Capítulo único", "chapter", 0, 10, 3000)]
    assert paso.debe_reintentar(largo, "palabra " * 3000) is True

    dos_capitulos_largo = [
        paso_04_chapter_detection.CapituloDetectado(0, "Capítulo I", "chapter", 0, 10, 1500),
        paso_04_chapter_detection.CapituloDetectado(1, "Capítulo II", "chapter", 10, 20, 1500),
    ]
    assert paso.debe_reintentar(dos_capitulos_largo, "palabra " * 3000) is False


def test_detectar_con_llm_usa_los_limites_devueltos(monkeypatch):
    texto = (
        "Marcador Uno\n\n" + ("Prosa del primer bloque. " * 20) + "\n\n"
        "Marcador Dos\n\n" + ("Prosa del segundo bloque. " * 20)
    )

    def _falso_generar_structured(prompt, schema, **opciones):
        assert schema is AnalisisLimitesCapitulo
        return AnalisisLimitesCapitulo(limites=[
            LimiteCapitulo(indice_candidato=0, confianza=0.9),
            LimiteCapitulo(indice_candidato=1, confianza=0.9),
        ])

    monkeypatch.setattr(paso.gemini_client, "generar_structured", _falso_generar_structured)

    resultado = paso.detectar_con_llm(texto)
    assert [c.display_title for c in resultado] == ["Marcador Uno", "Marcador Dos"]
    assert resultado[0].start_offset == 0
    assert resultado[-1].end_offset == len(texto)


def test_detectar_con_llm_ignora_limites_de_baja_confianza(monkeypatch):
    texto = "Marcador Uno\n\n" + ("Prosa del bloque. " * 20)

    monkeypatch.setattr(
        paso.gemini_client, "generar_structured",
        lambda prompt, schema: AnalisisLimitesCapitulo(limites=[LimiteCapitulo(indice_candidato=0, confianza=0.1)]),
    )

    resultado = paso.detectar_con_llm(texto)
    assert len(resultado) == 1
    assert resultado[0].display_title == "Capítulo único"
    assert resultado[0].end_offset == len(texto)


def test_detectar_con_llm_sin_limites_conserva_capitulo_unico(monkeypatch):
    texto = "Marcador Uno\n\n" + ("Prosa del bloque. " * 20)
    monkeypatch.setattr(paso.gemini_client, "generar_structured", lambda prompt, schema: AnalisisLimitesCapitulo(limites=[]))
    resultado = paso.detectar_con_llm(texto)
    assert len(resultado) == 1
    assert resultado[0].display_title == "Capítulo único"


def test_detectar_con_llm_ante_fallo_conserva_capitulo_unico(monkeypatch):
    texto = "Marcador Uno\n\n" + ("Prosa del bloque. " * 20)

    def _lanza(*args, **kwargs):
        raise RuntimeError("boom")

    monkeypatch.setattr(paso.gemini_client, "generar_structured", _lanza)
    resultado = paso.detectar_con_llm(texto)
    assert len(resultado) == 1
    assert resultado[0].display_title == "Capítulo único"


def test_detectar_con_llm_sin_candidatos_no_llama_al_llm(monkeypatch):
    texto = "Prosa continua sin ninguna línea corta aislada que pueda ser un encabezado de capítulo."

    def _lanza(*args, **kwargs):
        raise AssertionError("no debería llamarse al LLM sin candidatos")

    monkeypatch.setattr(paso.gemini_client, "generar_structured", _lanza)
    resultado = paso.detectar_con_llm(texto)
    assert len(resultado) == 1
    assert resultado[0].display_title == "Capítulo único"
