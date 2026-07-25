from types import SimpleNamespace

import pytest

from integrations import gemini_client
from integrations.errores import ErrorGemini


class _ClienteFalso:
    def __init__(self, interaction=None, excepcion=None):
        self._interaction = interaction
        self._excepcion = excepcion
        self.ultima_llamada = None
        self.interactions = self

    def create(self, **kwargs):
        self.ultima_llamada = kwargs
        if self._excepcion:
            raise self._excepcion
        return self._interaction


@pytest.fixture(autouse=True)
def _limpiar_singleton():
    gemini_client._client = None
    yield
    gemini_client._client = None


def _paso(tipo, name=None, arguments=None, id_=None):
    return SimpleNamespace(type=tipo, name=name, arguments=arguments, id=id_)


def test_crear_interaccion_sin_function_call_devuelve_texto_final():
    interaction = SimpleNamespace(id="int-1", output_text="Hola, ¿en qué puedo ayudarte?", steps=[_paso("model_output")])
    gemini_client._client = _ClienteFalso(interaction=interaction)

    resultado = gemini_client.crear_interaccion(input="hola", tools=[], system_instruction="rol")

    assert resultado.id == "int-1"
    assert resultado.output_text == "Hola, ¿en qué puedo ayudarte?"
    assert resultado.pasos_function_call == []


def test_crear_interaccion_extrae_function_calls():
    interaction = SimpleNamespace(
        id="int-2",
        output_text=None,
        steps=[_paso("function_call", name="buscar_productos", arguments={"categoria": "Laptop"}, id_="call-1")],
    )
    gemini_client._client = _ClienteFalso(interaction=interaction)

    resultado = gemini_client.crear_interaccion(input="quiero una laptop", tools=[{"type": "function"}], system_instruction="rol")

    assert resultado.pasos_function_call == [{"name": "buscar_productos", "arguments": {"categoria": "Laptop"}, "call_id": "call-1"}]


def test_crear_interaccion_propaga_previous_interaction_id_y_redeclara_tools():
    interaction = SimpleNamespace(id="int-3", output_text="ok", steps=[])
    cliente = _ClienteFalso(interaction=interaction)
    gemini_client._client = cliente

    gemini_client.crear_interaccion(
        input="continuar", tools=[{"type": "function", "name": "x"}],
        system_instruction="rol", previous_interaction_id="int-2",
    )

    assert cliente.ultima_llamada["previous_interaction_id"] == "int-2"
    assert cliente.ultima_llamada["tools"] == [{"type": "function", "name": "x"}]
    assert cliente.ultima_llamada["system_instruction"] == "rol"


def test_crear_interaccion_traduce_excepcion_del_sdk_a_error_gemini():
    gemini_client._client = _ClienteFalso(excepcion=RuntimeError("timeout de red"))

    with pytest.raises(ErrorGemini):
        gemini_client.crear_interaccion(input="hola", tools=[], system_instruction="rol")
