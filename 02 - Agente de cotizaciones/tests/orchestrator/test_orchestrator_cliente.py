import json
import threading
import time

import config
from domain import tablas
from integrations.errores import ErrorGemini, ErrorWhatsApp
from orchestrator import bloqueo_conversacion, orchestrator
from services import casos_service, clientes_service, conversaciones_service
from tests.conftest import respuesta_final, respuesta_function_call


def _conversacion_de(repo, telefono):
    return conversaciones_service.buscar(repo, telefono=telefono)[0]


def test_pausado_no_llama_a_gemini_y_retorna_none(repo, mock_gemini):
    telefono = "5215500000100"
    cliente = clientes_service.obtener_o_crear_por_telefono(repo, telefono)
    conv = conversaciones_service.obtener_o_crear(repo, telefono, "cliente", cliente["id_cliente"])
    conversaciones_service.actualizar_estado_agente(repo, conv["id_conversacion"], "pausado")

    resultado = orchestrator.procesar_mensaje_entrante(repo, telefono, "hola")

    assert resultado is None
    assert mock_gemini.llamadas == []


def test_respuesta_final_directa_persiste_previous_interaction_id(repo, mock_gemini):
    telefono = "5215500000101"
    mock_gemini.programar(respuesta_final("int-1", "¡Hola! ¿En qué puedo ayudarte?"))

    resultado = orchestrator.procesar_mensaje_entrante(repo, telefono, "hola")

    assert resultado == "¡Hola! ¿En qué puedo ayudarte?"
    assert len(mock_gemini.llamadas) == 1
    assert _conversacion_de(repo, telefono)["previous_interaction_id"] == "int-1"


def test_primer_mensaje_arma_paquete_de_recuperacion(repo, mock_gemini):
    telefono = "5215500000102"
    mock_gemini.programar(respuesta_final("int-1", "hola"))
    orchestrator.procesar_mensaje_entrante(repo, telefono, "hola")

    primera_llamada = json.loads(mock_gemini.llamadas[0]["input"])
    assert "contexto_recuperacion" in primera_llamada

    mock_gemini.programar(respuesta_final("int-2", "de nuevo"))
    orchestrator.procesar_mensaje_entrante(repo, telefono, "otra pregunta")
    segunda_llamada = json.loads(mock_gemini.llamadas[1]["input"])
    assert "contexto" in segunda_llamada
    assert "contexto_recuperacion" not in segunda_llamada
    assert mock_gemini.llamadas[1]["previous_interaction_id"] == "int-1"


def test_function_call_de_lectura_encadenada(repo, mock_gemini):
    telefono = "5215500000103"
    mock_gemini.programar(
        respuesta_function_call("int-1", "buscar_productos", {"categoria": "router"}, "call-1"),
        respuesta_final("int-2", "Tenemos un router Wi-Fi 6 disponible."),
    )

    resultado = orchestrator.procesar_mensaje_entrante(repo, telefono, "quiero un router")

    assert resultado == "Tenemos un router Wi-Fi 6 disponible."
    assert len(mock_gemini.llamadas) == 2
    segundo_input = mock_gemini.llamadas[1]["input"]
    assert segundo_input[0]["type"] == "function_result"
    assert segundo_input[0]["name"] == "buscar_productos"
    contenido = json.loads(segundo_input[0]["result"][0]["text"])
    assert len(contenido["productos"]) == 1


def test_generar_pdf_envio_por_whatsapp_fallando_no_crashea(repo, mock_gemini, monkeypatch):
    def _falla_whatsapp(telefono, ruta, nombre):
        raise ErrorWhatsApp("credenciales inválidas")

    monkeypatch.setattr("services.cotizaciones_service.whatsapp_client.enviar_documento", _falla_whatsapp)

    telefono = "5215500000104"
    mock_gemini.programar(
        respuesta_function_call("int-1", "crear_cotizacion", {}, "c1"),
        respuesta_function_call(
            "int-2", "agregar_o_eliminar_conceptos",
            {"accion": "agregar", "tipo_item": "producto", "id_item": "PROD-102", "cantidad": 1}, "c2",
        ),
        respuesta_function_call("int-3", "generar_pdf", {}, "c3"),
        respuesta_final("int-4", "Aquí tienes tu cotización en PDF."),
    )

    resultado = orchestrator.procesar_mensaje_entrante(repo, telefono, "quiero cotizar algo")

    assert resultado == "Aquí tienes tu cotización en PDF."
    cuarto_input = mock_gemini.llamadas[3]["input"]
    contenido = json.loads(cuarto_input[0]["result"][0]["text"])
    assert contenido["documento_enviado"] is False
    assert "aviso" in contenido


def test_solicitar_confirmacion_pausa_agente_y_crea_caso(repo, mock_gemini):
    telefono = "5215500000105"
    mock_gemini.programar(
        respuesta_function_call("int-1", "crear_cotizacion", {}, "c1"),
        respuesta_function_call("int-2", "solicitar_confirmacion_cotizacion", {}, "c2"),
        respuesta_final("int-3", "Un asesor confirmará tu pedido en breve."),
    )

    resultado = orchestrator.procesar_mensaje_entrante(repo, telefono, "acepto la cotización")

    assert resultado == "Un asesor confirmará tu pedido en breve."
    assert _conversacion_de(repo, telefono)["estado_agente"] == "pausado"
    casos = casos_service.listar_casos(repo)
    assert any(c["tipo"] == "confirmacion" for c in casos)


def test_escalar_a_humano_crea_caso_y_pausa(repo, mock_gemini):
    telefono = "5215500000106"
    mock_gemini.programar(
        respuesta_function_call(
            "int-1", "escalar_a_humano",
            {"tipo": "queja", "motivo": "Producto llegó dañado", "resumen": "Cliente reporta producto dañado"},
            "c1",
        ),
        respuesta_final("int-2", "Un miembro de nuestro equipo te contactará pronto."),
    )

    resultado = orchestrator.procesar_mensaje_entrante(repo, telefono, "mi producto llegó dañado")

    assert resultado == "Un miembro de nuestro equipo te contactará pronto."
    assert _conversacion_de(repo, telefono)["estado_agente"] == "pausado"
    casos = casos_service.listar_casos(repo)
    assert any(c["tipo"] == "queja" for c in casos)


def test_max_iteraciones_escala_automaticamente(repo, mock_gemini):
    telefono = "5215500000107"
    for i in range(config.MAX_LLM_ITERACIONES):
        mock_gemini.programar(respuesta_function_call(f"int-{i}", "consultar_empresa", {}, f"call-{i}"))

    resultado = orchestrator.procesar_mensaje_entrante(repo, telefono, "pregunta que dispara un loop")

    assert resultado == orchestrator._MENSAJE_MAX_ITERACIONES
    assert len(mock_gemini.llamadas) == config.MAX_LLM_ITERACIONES
    assert _conversacion_de(repo, telefono)["estado_agente"] == "pausado"
    auditoria = repo.listar(tablas.AUDITORIA, id_conversacion=_conversacion_de(repo, telefono)["id_conversacion"])
    assert any(a["tipo_evento"] == "error" and a["error"] == "max_iteraciones" for a in auditoria)


def test_error_gemini_no_se_propaga_y_devuelve_mensaje_seguro(repo, mock_gemini):
    telefono = "5215500000108"
    mock_gemini.programar(ErrorGemini("timeout de red"))

    resultado = orchestrator.procesar_mensaje_entrante(repo, telefono, "hola")

    assert resultado == orchestrator._MENSAJE_ERROR_TECNICO
    auditoria = repo.listar(tablas.AUDITORIA, id_conversacion=_conversacion_de(repo, telefono)["id_conversacion"])
    assert any(a["tipo_evento"] == "error" for a in auditoria)


def test_dos_mensajes_simultaneos_del_mismo_telefono_no_se_pisan(repo, monkeypatch):
    """Simula lo que pasa en producción cuando WhatsApp manda dos webhooks casi a la vez para el
    mismo número (dos hilos del thread-pool de BackgroundTasks): sin el lock por teléfono, ambos
    leerían previous_interaction_id=None al mismo tiempo y se crearía una fila de conversación
    duplicada; con el lock, quedan serializados y el segundo turno ve el estado que dejó el primero."""
    telefono = "5215500000109"
    respuestas = [respuesta_final("int-1", "respuesta 1"), respuesta_final("int-2", "respuesta 2")]
    previous_ids_recibidos = []
    lock_registro = threading.Lock()

    def _gemini_falso(input, tools, system_instruction, previous_interaction_id=None):
        with lock_registro:
            previous_ids_recibidos.append(previous_interaction_id)
        time.sleep(0.05)  # ensancha la ventana de carrera si el lock no sirviera
        return respuestas.pop(0)

    monkeypatch.setattr("integrations.gemini_client.crear_interaccion", _gemini_falso)

    resultados = [None, None]

    def trabajo(indice, texto):
        resultados[indice] = orchestrator.procesar_mensaje_entrante(repo, telefono, texto)

    h1 = threading.Thread(target=trabajo, args=(0, "mensaje 1"))
    h2 = threading.Thread(target=trabajo, args=(1, "mensaje 2"))
    h1.start()
    h2.start()
    h1.join(timeout=5)
    h2.join(timeout=5)

    assert set(resultados) == {"respuesta 1", "respuesta 2"}
    assert len(conversaciones_service.buscar(repo, telefono=telefono)) == 1
    # Como quedaron serializados, el segundo turno en ejecutarse ya vio el previous_interaction_id
    # que dejó el primero (nunca None dos veces).
    assert previous_ids_recibidos == [None, "int-1"]
    assert _conversacion_de(repo, telefono)["previous_interaction_id"] == "int-2"


def test_si_no_se_puede_adquirir_el_lock_devuelve_mensaje_seguro_sin_bloquear(repo, monkeypatch):
    monkeypatch.setattr(config, "TIMEOUT_LOCK_CONVERSACION_SEGUNDOS", 0.05)
    telefono = "5215500000110"
    liberar = threading.Event()

    def mantener_lock_ocupado():
        with bloqueo_conversacion.turno_exclusivo(telefono):
            liberar.wait(timeout=2)

    hilo = threading.Thread(target=mantener_lock_ocupado)
    hilo.start()
    time.sleep(0.05)  # da tiempo a que el hilo tome el lock antes de intentar el turno real

    resultado = orchestrator.procesar_mensaje_entrante(repo, telefono, "hola")

    assert resultado == orchestrator._MENSAJE_ERROR_TECNICO
    liberar.set()
    hilo.join(timeout=2)
