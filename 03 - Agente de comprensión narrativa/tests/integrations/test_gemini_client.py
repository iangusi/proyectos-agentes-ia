"""Tests contra clientes Gemini falsos inyectados directamente en gemini_client._clientes, igual
que el patrón de tests/integrations/test_gemini_client.py del proyecto 02: nunca se golpea la red
real ni se necesitan credenciales para correr esta suite.
"""
from types import SimpleNamespace

import pytest
from google.genai import errors as genai_errors
from pydantic import BaseModel

import config
from integrations import gemini_client
from integrations.errores import ErrorCuotaAgotada, ErrorGemini


def _server_error(codigo=503, mensaje="unavailable"):
    return genai_errors.ServerError(codigo, {"error": {"message": mensaje, "status": "UNAVAILABLE"}})


def _quota_error(mensaje="quota exceeded"):
    return genai_errors.ClientError(429, {"error": {"message": mensaje, "status": "RESOURCE_EXHAUSTED"}})


class _EsquemaSaludo(BaseModel):
    mensaje: str


class _ModelsFalso:
    def __init__(self, respuesta_texto=None, excepcion=None, embedding=None, secuencia_excepciones=None, secuencia_textos=None):
        self._respuesta_texto = respuesta_texto
        self._excepcion = excepcion
        self._embedding = embedding
        self._secuencia_excepciones = list(secuencia_excepciones or [])
        self._secuencia_textos = list(secuencia_textos) if secuencia_textos is not None else None
        self.llamadas_generate_content = []
        self.llamadas_embed_content = []

    def _quizas_lanzar(self):
        if self._secuencia_excepciones:
            raise self._secuencia_excepciones.pop(0)
        if self._excepcion:
            raise self._excepcion

    def generate_content(self, **kwargs):
        self.llamadas_generate_content.append(kwargs)
        self._quizas_lanzar()
        texto = self._secuencia_textos.pop(0) if self._secuencia_textos is not None else self._respuesta_texto
        return SimpleNamespace(text=texto, candidates=[SimpleNamespace(finish_reason="MAX_TOKENS", safety_ratings=None)], prompt_feedback=None)

    def embed_content(self, **kwargs):
        self.llamadas_embed_content.append(kwargs)
        self._quizas_lanzar()
        return SimpleNamespace(embeddings=[SimpleNamespace(values=self._embedding)])


class _ClienteFalso:
    def __init__(self, **kwargs):
        self.models = _ModelsFalso(**kwargs)


@pytest.fixture(autouse=True)
def _reset_clientes():
    gemini_client._clientes = []
    gemini_client._indice_actual = 0
    yield
    gemini_client._clientes = []
    gemini_client._indice_actual = 0


def _usar_un_cliente(falso: _ClienteFalso) -> None:
    gemini_client._clientes = [falso]


def test_generar_structured_devuelve_instancia_validada():
    _usar_un_cliente(_ClienteFalso(respuesta_texto='{"mensaje": "hola"}'))
    resultado = gemini_client.generar_structured("di hola", _EsquemaSaludo)
    assert isinstance(resultado, _EsquemaSaludo)
    assert resultado.mensaje == "hola"


def test_generar_structured_pasa_el_schema_correcto():
    falso = _ClienteFalso(respuesta_texto='{"mensaje": "hola"}')
    _usar_un_cliente(falso)
    gemini_client.generar_structured("di hola", _EsquemaSaludo)
    kwargs = falso.models.llamadas_generate_content[0]
    assert kwargs["config"].response_schema is _EsquemaSaludo
    assert kwargs["config"].response_mime_type == "application/json"


def test_generar_structured_envia_temperatura_y_tope_de_tokens_cuando_se_piden():
    falso = _ClienteFalso(respuesta_texto='{"mensaje": "hola"}')
    _usar_un_cliente(falso)
    gemini_client.generar_structured("di hola", _EsquemaSaludo, temperature=0.6, max_output_tokens=4096)
    configuracion = falso.models.llamadas_generate_content[0]["config"]
    assert configuracion.temperature == 0.6
    assert configuracion.max_output_tokens == 4096


def test_generar_structured_los_omite_cuando_no_se_piden():
    """Sin argumentos explícitos se conservan los defaults del SDK: los llamadores que no
    necesitan controlar la generación (p. ej. la detección de escenas) no cambian de conducta."""
    falso = _ClienteFalso(respuesta_texto='{"mensaje": "hola"}')
    _usar_un_cliente(falso)
    gemini_client.generar_structured("di hola", _EsquemaSaludo)
    configuracion = falso.models.llamadas_generate_content[0]["config"]
    assert configuracion.temperature is None
    assert configuracion.max_output_tokens is None


def test_generar_structured_traduce_excepcion_a_error_gemini():
    _usar_un_cliente(_ClienteFalso(excepcion=RuntimeError("boom")))
    with pytest.raises(ErrorGemini):
        gemini_client.generar_structured("di hola", _EsquemaSaludo)


def test_generar_structured_respuesta_invalida_no_matchea_schema():
    _usar_un_cliente(_ClienteFalso(respuesta_texto='{"campo_incorrecto": 1}'))
    with pytest.raises(Exception):
        gemini_client.generar_structured("di hola", _EsquemaSaludo)


def test_generar_embedding_devuelve_lista_de_floats():
    _usar_un_cliente(_ClienteFalso(embedding=[0.1, 0.2, 0.3]))
    resultado = gemini_client.generar_embedding("un texto cualquiera")
    assert resultado == [0.1, 0.2, 0.3]


def test_generar_embedding_usa_task_type_correcto():
    falso = _ClienteFalso(embedding=[0.1, 0.2])
    _usar_un_cliente(falso)
    gemini_client.generar_embedding("consulta del chat", task_type="RETRIEVAL_QUERY")
    kwargs = falso.models.llamadas_embed_content[0]
    assert kwargs["config"].task_type == "RETRIEVAL_QUERY"
    assert kwargs["config"].output_dimensionality == 768


def test_generar_embedding_traduce_excepcion_a_error_gemini():
    _usar_un_cliente(_ClienteFalso(excepcion=RuntimeError("boom")))
    with pytest.raises(ErrorGemini):
        gemini_client.generar_embedding("texto")


def test_reintenta_ante_server_error_transitorio_y_eventualmente_tiene_exito(monkeypatch):
    monkeypatch.setattr(gemini_client.time, "sleep", lambda segundos: None)
    monkeypatch.setattr(config, "MAX_INTENTOS_LLM", 3)
    falso = _ClienteFalso(
        respuesta_texto='{"mensaje": "hola"}',
        secuencia_excepciones=[_server_error(503), _server_error(504)],
    )
    _usar_un_cliente(falso)

    resultado = gemini_client.generar_structured("di hola", _EsquemaSaludo)

    assert resultado.mensaje == "hola"
    assert len(falso.models.llamadas_generate_content) == 3  # 2 fallos + 1 éxito


def test_agota_reintentos_de_server_error_y_lanza_error_gemini(monkeypatch):
    monkeypatch.setattr(gemini_client.time, "sleep", lambda segundos: None)
    monkeypatch.setattr(config, "MAX_INTENTOS_LLM", 3)
    falso = _ClienteFalso(excepcion=_server_error(503))
    _usar_un_cliente(falso)

    with pytest.raises(ErrorGemini):
        gemini_client.generar_structured("di hola", _EsquemaSaludo)

    assert len(falso.models.llamadas_generate_content) == 3  # se agotaron los intentos


def test_reintenta_ante_respuesta_vacia_y_eventualmente_tiene_exito(monkeypatch):
    monkeypatch.setattr(gemini_client.time, "sleep", lambda segundos: None)
    monkeypatch.setattr(config, "MAX_INTENTOS_LLM", 3)
    falso = _ClienteFalso(secuencia_textos=[None, "", '{"mensaje": "hola"}'])
    _usar_un_cliente(falso)

    resultado = gemini_client.generar_structured("di hola", _EsquemaSaludo)

    assert resultado.mensaje == "hola"
    assert len(falso.models.llamadas_generate_content) == 3  # 2 respuestas vacías + 1 con texto


def test_agota_reintentos_de_respuesta_vacia_y_lanza_error_gemini_con_finish_reason(monkeypatch):
    monkeypatch.setattr(gemini_client.time, "sleep", lambda segundos: None)
    monkeypatch.setattr(config, "MAX_INTENTOS_LLM", 3)
    falso = _ClienteFalso(respuesta_texto=None)
    _usar_un_cliente(falso)

    with pytest.raises(ErrorGemini, match="MAX_TOKENS"):
        gemini_client.generar_structured("di hola", _EsquemaSaludo)

    assert len(falso.models.llamadas_generate_content) == 3  # se agotaron los intentos


def test_respuesta_vacia_no_rota_de_key(monkeypatch):
    """A diferencia de la cuota, una respuesta vacía no es un problema de la key: no debe rotar."""
    monkeypatch.setattr(gemini_client.time, "sleep", lambda segundos: None)
    monkeypatch.setattr(config, "MAX_INTENTOS_LLM", 2)
    falso_1 = _ClienteFalso(respuesta_texto=None)
    falso_2 = _ClienteFalso(respuesta_texto='{"mensaje": "hola"}')
    gemini_client._clientes = [falso_1, falso_2]

    with pytest.raises(ErrorGemini):
        gemini_client.generar_structured("di hola", _EsquemaSaludo)

    assert len(falso_1.models.llamadas_generate_content) == 2  # agotó sus propios reintentos
    assert len(falso_2.models.llamadas_generate_content) == 0  # nunca se probó la otra key


def test_envia_thinking_config_solo_cuando_se_pide_max_output_tokens(monkeypatch):
    monkeypatch.setattr(config, "THINKING_BUDGET_TOKENS", 2048)
    falso = _ClienteFalso(respuesta_texto='{"mensaje": "hola"}')
    _usar_un_cliente(falso)

    gemini_client.generar_structured("di hola", _EsquemaSaludo, max_output_tokens=4096)
    configuracion = falso.models.llamadas_generate_content[0]["config"]
    assert configuracion.thinking_config.thinking_budget == 2048

    falso.models.llamadas_generate_content.clear()
    gemini_client.generar_structured("di hola", _EsquemaSaludo)
    configuracion = falso.models.llamadas_generate_content[0]["config"]
    assert configuracion.thinking_config is None


def test_no_reintenta_ante_error_de_cliente_no_transitorio(monkeypatch):
    monkeypatch.setattr(gemini_client.time, "sleep", lambda segundos: None)
    falso = _ClienteFalso(excepcion=RuntimeError("prompt inválido"))
    _usar_un_cliente(falso)

    with pytest.raises(ErrorGemini):
        gemini_client.generar_structured("di hola", _EsquemaSaludo)

    assert len(falso.models.llamadas_generate_content) == 1  # ni un reintento


def test_repara_mojibake_en_la_respuesta_de_gemini():
    texto_mojibake = "Do" + chr(0xC3) + chr(0xB1) + "a Casilda"  # "Doña Casilda" mal codificado
    _usar_un_cliente(_ClienteFalso(respuesta_texto='{"mensaje": "' + texto_mojibake + '"}'))
    resultado = gemini_client.generar_structured("di algo", _EsquemaSaludo)
    assert resultado.mensaje == "Doña Casilda"


def test_no_altera_texto_correctamente_codificado():
    _usar_un_cliente(_ClienteFalso(respuesta_texto='{"mensaje": "Doña Casilda"}'))
    resultado = gemini_client.generar_structured("di algo", _EsquemaSaludo)
    assert resultado.mensaje == "Doña Casilda"


def test_rota_a_la_siguiente_clave_cuando_una_se_queda_sin_cuota(monkeypatch):
    monkeypatch.setattr(gemini_client.time, "sleep", lambda segundos: None)
    falso_1 = _ClienteFalso(excepcion=_quota_error())
    falso_2 = _ClienteFalso(respuesta_texto='{"mensaje": "hola"}')
    gemini_client._clientes = [falso_1, falso_2]

    resultado = gemini_client.generar_structured("di hola", _EsquemaSaludo)

    assert resultado.mensaje == "hola"
    assert len(falso_1.models.llamadas_generate_content) == 1
    assert len(falso_2.models.llamadas_generate_content) == 1


def test_siguiente_llamada_continua_desde_la_clave_que_funciono(monkeypatch):
    """Una vez rotada, no vuelve a probar la clave agotada en cada llamada nueva — empieza
    directo en la que sí respondió la vez anterior."""
    monkeypatch.setattr(gemini_client.time, "sleep", lambda segundos: None)
    falso_1 = _ClienteFalso(excepcion=_quota_error())
    falso_2 = _ClienteFalso(respuesta_texto='{"mensaje": "hola"}')
    gemini_client._clientes = [falso_1, falso_2]

    gemini_client.generar_structured("primera", _EsquemaSaludo)
    gemini_client.generar_structured("segunda", _EsquemaSaludo)

    assert len(falso_1.models.llamadas_generate_content) == 1  # solo se probó una vez
    assert len(falso_2.models.llamadas_generate_content) == 2


def test_espera_y_reintenta_el_ciclo_completo_si_todas_las_claves_estan_sin_cuota(monkeypatch):
    esperas_registradas = []
    monkeypatch.setattr(gemini_client.time, "sleep", lambda segundos: esperas_registradas.append(segundos))
    monkeypatch.setattr(config, "ESPERA_CUOTA_AGOTADA_SEGUNDOS", 5)

    falso_1 = _ClienteFalso(secuencia_excepciones=[_quota_error(), _quota_error()], respuesta_texto='{"mensaje": "recuperado"}')
    falso_2 = _ClienteFalso(excepcion=_quota_error())
    gemini_client._clientes = [falso_1, falso_2]

    resultado = gemini_client.generar_structured("di hola", _EsquemaSaludo)

    assert resultado.mensaje == "recuperado"
    assert esperas_registradas == [5, 5]  # dos ciclos completos agotados antes de recuperarse
    assert len(falso_1.models.llamadas_generate_content) == 3  # 2 fallos (uno por ciclo) + 1 éxito
    assert len(falso_2.models.llamadas_generate_content) == 2  # sin cuota en ambos ciclos previos


def test_agota_ciclos_de_espera_y_lanza_error_cuota_agotada(monkeypatch):
    esperas_registradas = []
    monkeypatch.setattr(gemini_client.time, "sleep", lambda segundos: esperas_registradas.append(segundos))
    monkeypatch.setattr(config, "ESPERA_CUOTA_AGOTADA_SEGUNDOS", 5)
    monkeypatch.setattr(config, "MAX_CICLOS_ESPERA_CUOTA", 2)

    falso_1 = _ClienteFalso(excepcion=_quota_error())
    falso_2 = _ClienteFalso(excepcion=_quota_error())
    gemini_client._clientes = [falso_1, falso_2]

    with pytest.raises(ErrorCuotaAgotada):
        gemini_client.generar_structured("di hola", _EsquemaSaludo)

    assert esperas_registradas == [5]  # un solo sleep: se abandona en el segundo ciclo
