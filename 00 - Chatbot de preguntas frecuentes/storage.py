import json
import random
import uuid
from datetime import datetime
from pathlib import Path

import streamlit as st

from gemini_client import evaluar_decision_faq
from schemas import Intencion, RespuestaLLM

DIR_BASE = Path(__file__).parent
RUTA_CONOCIMIENTO = DIR_BASE / "conocimiento_negocio.json"
RUTA_HISTORIAL = DIR_BASE / "historial_conversaciones.json"
RUTA_FAQ = DIR_BASE / "preguntas_frecuentes.json"

INTENCIONES_DESTACABLES = [
    Intencion.CONSULTAR_HORARIO.value,
    Intencion.CONSULTAR_UBICACION.value,
    Intencion.CONSULTAR_SERVICIO.value,
    Intencion.CONSULTAR_CONTACTO.value,
    Intencion.SOLICITAR_ATENCION_HUMANA.value,
]

RESPUESTAS_CANONICAS_INICIALES = {
    Intencion.CONSULTAR_HORARIO.value: (
        "Abrimos de lunes a sábado de 07:00 a 20:00 y domingo de 08:00 a 14:00. "
        "En días festivos el horario puede variar, te recomendamos confirmar por WhatsApp."
    ),
    Intencion.CONSULTAR_UBICACION.value: (
        "Estamos en Avenida de los Panaderos 245, Col. Del Valle Centro, Benito Juárez, CDMX, "
        "a una cuadra del Parque de las Delicias, junto a una farmacia."
    ),
    Intencion.CONSULTAR_SERVICIO.value: (
        "Ofrecemos pan dulce, pan salado, pasteles, pan integral y productos sin azúcar. "
        "Hacemos pasteles personalizados (con 3 días de anticipación) y servicio a domicilio."
    ),
    Intencion.CONSULTAR_CONTACTO.value: (
        "Puedes escribirnos al WhatsApp/teléfono 55 0000 4826 o encontrarnos como "
        "@laespigadorada_demo en Instagram."
    ),
    Intencion.SOLICITAR_ATENCION_HUMANA.value: (
        "Con gusto te comunico con una persona del equipo. Puedes escribirnos por WhatsApp o "
        "llamarnos al 55 0000 4826."
    ),
}

PREGUNTAS_CANONICAS = {
    Intencion.CONSULTAR_HORARIO.value: "¿Cuál es el horario de atención?",
    Intencion.CONSULTAR_UBICACION.value: "¿Dónde están ubicados?",
    Intencion.CONSULTAR_SERVICIO.value: "¿Qué servicios y productos ofrecen?",
    Intencion.CONSULTAR_CONTACTO.value: "¿Cómo puedo comunicarme con ustedes?",
    Intencion.SOLICITAR_ATENCION_HUMANA.value: "¿Puedo hablar con una persona?",
}


def cargar_json(ruta: Path) -> dict:
    with open(ruta, "r", encoding="utf-8") as f:
        return json.load(f)


def guardar_json(ruta: Path, datos: dict) -> None:
    with open(ruta, "w", encoding="utf-8") as f:
        json.dump(datos, f, ensure_ascii=False, indent=2)


@st.cache_data
def cargar_conocimiento_negocio() -> dict:
    return cargar_json(RUTA_CONOCIMIENTO)


def cargar_historial() -> dict:
    return cargar_json(RUTA_HISTORIAL)


def guardar_historial(historial: dict) -> None:
    guardar_json(RUTA_HISTORIAL, historial)


def cargar_faq() -> dict:
    return cargar_json(RUTA_FAQ)


def guardar_faq(faq: dict) -> None:
    guardar_json(RUTA_FAQ, faq)


def sembrar_faq_si_vacia() -> None:
    faq = cargar_faq()
    intenciones = faq.get("intenciones", [])
    ya_sembrada = any(i.get("intención") in PREGUNTAS_CANONICAS for i in intenciones)
    if ya_sembrada:
        return
    faq["intenciones"] = [
        {
            "intención": intencion,
            "preguntas": [
                {
                    "pregunta": pregunta,
                    "contador": 0,
                    "respuesta": RESPUESTAS_CANONICAS_INICIALES[intencion],
                    "fuentes_utilizadas": [],
                }
            ],
        }
        for intencion, pregunta in PREGUNTAS_CANONICAS.items()
    ]
    guardar_faq(faq)


def nueva_conversacion() -> dict:
    return {
        "id_conversacion": str(uuid.uuid4()),
        "fecha": datetime.now().isoformat(),
        "mensajes": [],
        "resultado_conversacion": {
            "resuelta": False,
            "escalada_a_humano": False,
            "satisfaccion_general": None,
        },
    }


def _obtener_o_crear_conversacion(historial: dict, id_conversacion: str) -> dict:
    for conv in historial["conversaciones"]:
        if conv["id_conversacion"] == id_conversacion:
            return conv
    conv = nueva_conversacion()
    conv["id_conversacion"] = id_conversacion
    historial["conversaciones"].append(conv)
    return conv


def agregar_mensaje(
    id_conversacion: str,
    contenido: str,
    respuesta_llm: RespuestaLLM,
    tiempo_respuesta_ms: int,
    modelo_utilizado: str,
    error: bool = False,
    detalle_error: str = "",
) -> dict:
    historial = cargar_historial()
    conv = _obtener_o_crear_conversacion(historial, id_conversacion)

    mensaje = {
        "id_mensaje": str(uuid.uuid4()),
        "hora": datetime.now().isoformat(),
        "contenido": contenido,
        "intencion_detectada": respuesta_llm.intencion_detectada.value,
        "confianza_intencion": respuesta_llm.confianza_intencion,
        "contexto_utilizado": [m["contenido"] for m in conv["mensajes"][-2:]],
        "fuentes_consultadas": respuesta_llm.fuentes_consultadas,
        "respuesta_generada": respuesta_llm.respuesta_generada,
        "respuesta_validada": not respuesta_llm.requiere_atencion_humana,
        "informacion_faltante": respuesta_llm.informacion_faltante,
        "requiere_atencion_humana": respuesta_llm.requiere_atencion_humana,
        "satisfaccion": 5,
        "auditoria": {
            "modelo_utilizado": modelo_utilizado,
            "version_prompt": "v2",
            "tiempo_respuesta_ms": tiempo_respuesta_ms,
            "error": error,
            "detalle_error": detalle_error,
        },
    }
    procesar_mensaje_en_faq(mensaje)
    conv["mensajes"].append(mensaje)
    guardar_historial(historial)
    return mensaje


def registrar_calificacion_faq_destacada(id_conversacion: str, intencion: str, valor: int) -> str:
    historial = cargar_historial()
    conv = _obtener_o_crear_conversacion(historial, id_conversacion)

    mensaje = {
        "id_mensaje": str(uuid.uuid4()),
        "hora": datetime.now().isoformat(),
        "contenido": PREGUNTAS_CANONICAS[intencion],
        "intencion_detectada": intencion,
        "confianza_intencion": 1.0,
        "contexto_utilizado": [],
        "fuentes_consultadas": [],
        "respuesta_generada": PREGUNTAS_CANONICAS[intencion],
        "respuesta_validada": True,
        "informacion_faltante": [],
        "requiere_atencion_humana": False,
        "satisfaccion": valor,
        "auditoria": {
            "modelo_utilizado": "faq_destacada_estatica",
            "version_prompt": "v1",
            "tiempo_respuesta_ms": 0,
            "error": False,
            "detalle_error": "",
        },
    }
    conv["mensajes"].append(mensaje)
    guardar_historial(historial)
    return mensaje["id_mensaje"]


def actualizar_satisfaccion(id_conversacion: str, id_mensaje: str, nuevo_valor: int) -> None:
    historial = cargar_historial()
    for conv in historial["conversaciones"]:
        if conv["id_conversacion"] != id_conversacion:
            continue
        for mensaje in conv["mensajes"]:
            if mensaje["id_mensaje"] == id_mensaje:
                mensaje["satisfaccion"] = nuevo_valor
                guardar_historial(historial)
                return


def procesar_mensaje_en_faq(mensaje: dict) -> None:
    intencion = mensaje["intencion_detectada"]
    if intencion not in INTENCIONES_DESTACABLES:
        return

    faq = cargar_faq()
    entrada = next((e for e in faq["intenciones"] if e["intención"] == intencion), None)
    if entrada is None:
        entrada = {"intención": intencion, "preguntas": []}
        faq["intenciones"].append(entrada)

    existentes = [(p["pregunta"], p["respuesta"]) for p in entrada["preguntas"]]
    decision = evaluar_decision_faq(mensaje["contenido"], mensaje["respuesta_generada"], existentes)

    if (
        not decision.es_nueva
        and decision.indice_coincidencia is not None
        and 0 <= decision.indice_coincidencia < len(entrada["preguntas"])
    ):
        cluster = entrada["preguntas"][decision.indice_coincidencia]
        cluster["contador"] += 1
        if decision.actualizar_respuesta:
            cluster["respuesta"] = mensaje["respuesta_generada"]
            cluster["fuentes_utilizadas"] = mensaje["fuentes_consultadas"]
    else:
        entrada["preguntas"].append(
            {
                "pregunta": mensaje["contenido"],
                "contador": 1,
                "respuesta": mensaje["respuesta_generada"],
                "fuentes_utilizadas": mensaje["fuentes_consultadas"],
            }
        )
    entrada["preguntas"].sort(key=lambda p: p["contador"], reverse=True)
    guardar_faq(faq)


def top_n_faq(faq: dict, n: int = 3) -> list[dict]:
    destacables = [
        entrada
        for entrada in faq["intenciones"]
        if entrada["intención"] in INTENCIONES_DESTACABLES
    ]
    destacables.sort(key=lambda e: e["preguntas"][0]["contador"], reverse=True)
    return destacables[:n]


def elegir_faq_destacada(top3: list[dict]) -> dict:
    return random.choice(top3)
