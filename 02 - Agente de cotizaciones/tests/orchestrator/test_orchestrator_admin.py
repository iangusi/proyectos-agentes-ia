import json

from orchestrator import orchestrator
from services import clientes_service, conversaciones_service
from tests.conftest import respuesta_final, respuesta_function_call


def _crear_conversacion_cliente(repo, telefono):
    cliente = clientes_service.obtener_o_crear_por_telefono(repo, telefono)
    return conversaciones_service.obtener_o_crear(repo, telefono, "cliente", cliente["id_cliente"])


def test_lectura_no_requiere_confirmacion(repo, admin_activo, mock_gemini):
    mock_gemini.programar(
        respuesta_function_call("int-1", "buscar_cliente", {"telefono": "5215500000200"}, "c1"),
        respuesta_final("int-2", "No encontré ese cliente."),
    )

    resultado = orchestrator.procesar_mensaje_entrante(repo, admin_activo["telefono"], "busca al cliente 5215500000200")

    assert resultado == "No encontré ese cliente."
    assert len(mock_gemini.llamadas) == 2


def test_escritura_se_detiene_esperando_confirmacion(repo, admin_activo, mock_gemini):
    conv_cliente = _crear_conversacion_cliente(repo, "5215500000201")
    mock_gemini.programar(
        respuesta_function_call(
            "int-1", "pausar_agente", {"id_conversacion": conv_cliente["id_conversacion"], "motivo": "revisión"}, "c1"
        ),
    )

    resultado = orchestrator.procesar_mensaje_entrante(repo, admin_activo["telefono"], "pausa esa conversación")

    assert "¿Confirmar la siguiente operación?" in resultado
    assert len(mock_gemini.llamadas) == 1
    conv_sin_cambios = conversaciones_service.obtener(repo, conv_cliente["id_conversacion"])
    assert conv_sin_cambios["estado_agente"] == "activo"


def test_confirmacion_afirmativa_ejecuta_la_herramienta(repo, admin_activo, mock_gemini):
    conv_cliente = _crear_conversacion_cliente(repo, "5215500000202")
    mock_gemini.programar(
        respuesta_function_call("int-1", "pausar_agente", {"id_conversacion": conv_cliente["id_conversacion"]}, "c1"),
    )
    orchestrator.procesar_mensaje_entrante(repo, admin_activo["telefono"], "pausa esa conversación")

    mock_gemini.programar(respuesta_final("int-2", "Listo, pausé al agente."))
    resultado = orchestrator.procesar_mensaje_entrante(repo, admin_activo["telefono"], "sí, confirmo")

    assert resultado == "Listo, pausé al agente."
    conv_actualizada = conversaciones_service.obtener(repo, conv_cliente["id_conversacion"])
    assert conv_actualizada["estado_agente"] == "pausado"
    assert mock_gemini.llamadas[1]["previous_interaction_id"] == "int-1"
    assert mock_gemini.llamadas[1]["input"][0]["type"] == "function_result"


def test_confirmacion_negativa_descarta_sin_ejecutar(repo, admin_activo, mock_gemini):
    conv_cliente = _crear_conversacion_cliente(repo, "5215500000203")
    mock_gemini.programar(
        respuesta_function_call("int-1", "pausar_agente", {"id_conversacion": conv_cliente["id_conversacion"]}, "c1"),
    )
    orchestrator.procesar_mensaje_entrante(repo, admin_activo["telefono"], "pausa esa conversación")

    mock_gemini.programar(respuesta_final("int-2", "Entendido, no hago cambios."))
    resultado = orchestrator.procesar_mensaje_entrante(repo, admin_activo["telefono"], "no, mejor no")

    assert resultado == "Entendido, no hago cambios."
    conv_sin_cambios = conversaciones_service.obtener(repo, conv_cliente["id_conversacion"])
    assert conv_sin_cambios["estado_agente"] == "activo"
    segundo_input = mock_gemini.llamadas[1]["input"]
    contenido = json.loads(segundo_input[0]["result"][0]["text"])
    assert "no_confirmada" in contenido


def test_reactivar_agente_limpia_previous_interaction_id_sin_mensaje_automatico(repo, admin_activo, mock_gemini):
    conv_cliente = _crear_conversacion_cliente(repo, "5215500000204")
    conversaciones_service.actualizar_previous_interaction_id(repo, conv_cliente["id_conversacion"], "int-viejo")
    conversaciones_service.actualizar_estado_agente(repo, conv_cliente["id_conversacion"], "pausado")

    mock_gemini.programar(
        respuesta_function_call(
            "int-1", "reactivar_agente",
            {"id_conversacion": conv_cliente["id_conversacion"], "nota": "Ya se resolvió el pago"}, "c1",
        ),
    )
    pregunta = orchestrator.procesar_mensaje_entrante(repo, admin_activo["telefono"], "reactiva esa conversación")
    assert "¿Confirmar" in pregunta

    mock_gemini.programar(respuesta_final("int-2", "Listo, reactivé al agente."))
    resultado = orchestrator.procesar_mensaje_entrante(repo, admin_activo["telefono"], "sí")

    assert resultado == "Listo, reactivé al agente."
    conv_actualizada = conversaciones_service.obtener(repo, conv_cliente["id_conversacion"])
    assert conv_actualizada["estado_agente"] == "activo"
    assert conv_actualizada["previous_interaction_id"] == ""
