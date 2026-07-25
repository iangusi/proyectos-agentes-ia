import pytest

import config
from integrations.gemini_client import ResultadoInteraccion
from storage.fake_repo import FakeRepositorio


@pytest.fixture
def repo():
    """Repositorio en memoria limpio, sembrado con productos/servicios/información del negocio."""
    return FakeRepositorio(seed=True)


@pytest.fixture(autouse=True)
def _pdf_output_dir_temporal(tmp_path, monkeypatch):
    """generar_pdf/solicitar_confirmacion escriben un PDF real en disco; sin esto, cualquier test
    que dispare ese camino (incluso sin probarlo directamente) ensuciaría pdfs_generados/ real."""
    monkeypatch.setattr(config, "PDF_OUTPUT_DIR", tmp_path)


@pytest.fixture
def admin_activo(repo):
    return repo.insertar("Administradores", "id_administrador", {
        "nombre": "Diana Empresaria", "telefono": "5215511111111", "activo": True,
    })


@pytest.fixture
def cliente_demo(repo):
    return repo.insertar("Clientes", "id_cliente", {
        "telefono": "5215522222222", "nombre": "Ana Pérez", "tipo": "prospecto",
        "fecha_primer_contacto": "01/07/2026", "fecha_ultimo_contacto": "01/07/2026",
    })


class ControladorGeminiFalso:
    """Reemplaza integrations.gemini_client.crear_interaccion por una secuencia programable de
    respuestas (o excepciones), y registra cada llamada para poder inspeccionarla en el test."""

    def __init__(self):
        self.respuestas = []
        self.llamadas = []

    def programar(self, *respuestas):
        self.respuestas.extend(respuestas)

    def __call__(self, input, tools, system_instruction, previous_interaction_id=None):
        self.llamadas.append({
            "input": input, "tools": tools,
            "system_instruction": system_instruction, "previous_interaction_id": previous_interaction_id,
        })
        if not self.respuestas:
            raise AssertionError("mock_gemini: no hay más respuestas programadas")
        siguiente = self.respuestas.pop(0)
        if isinstance(siguiente, BaseException):
            raise siguiente
        return siguiente


@pytest.fixture
def mock_gemini(monkeypatch):
    controlador = ControladorGeminiFalso()
    monkeypatch.setattr("integrations.gemini_client.crear_interaccion", controlador)
    return controlador


def respuesta_final(id_interaccion: str, texto: str) -> ResultadoInteraccion:
    return ResultadoInteraccion(id=id_interaccion, output_text=texto, pasos_function_call=[])


def respuesta_function_call(id_interaccion: str, nombre: str, argumentos: dict, call_id: str) -> ResultadoInteraccion:
    return ResultadoInteraccion(
        id=id_interaccion, output_text=None,
        pasos_function_call=[{"name": nombre, "arguments": argumentos, "call_id": call_id}],
    )
