import uuid

import streamlit as st

import storage
from gemini_client import NOMBRE_MODELO, consultar_llm

st.set_page_config(page_title="La Espiga Dorada - Asistente", page_icon="🥐")

storage.sembrar_faq_si_vacia()

if "id_conversacion" not in st.session_state:
    st.session_state.id_conversacion = str(uuid.uuid4())
    st.session_state.mensajes = []

if "faq_destacada" not in st.session_state:
    faq = storage.cargar_faq()
    top3 = storage.top_n_faq(faq)
    st.session_state.faq_destacada = storage.elegir_faq_destacada(top3)


def elegir_otra_faq():
    faq = storage.cargar_faq()
    top3 = storage.top_n_faq(faq)
    st.session_state.faq_destacada = storage.elegir_faq_destacada(top3)


def calificar_faq(intencion: str):
    valor = st.session_state[f"rating_faq_{intencion}"]
    storage.registrar_calificacion_faq_destacada(st.session_state.id_conversacion, intencion, valor)


def calificar_mensaje(id_mensaje: str):
    valor = st.session_state[f"rating_msg_{id_mensaje}"]
    storage.actualizar_satisfaccion(st.session_state.id_conversacion, id_mensaje, valor)


st.title("🥐 Panadería La Espiga Dorada")
st.caption("Asistente virtual — pregúntame sobre horarios, ubicación, servicios o contacto.")

st.subheader("💡 Pregunta frecuente")
entrada_faq = st.session_state.faq_destacada["preguntas"][0]
intencion_faq = st.session_state.faq_destacada["intención"]
with st.container(border=True):
    st.markdown(f"**{entrada_faq['pregunta']}**")
    st.write(entrada_faq["respuesta"])
    st.slider(
        "¿Qué tan útil te resultó esta pregunta frecuente?",
        min_value=0,
        max_value=5,
        value=5,
        step=1,
        key=f"rating_faq_{intencion_faq}",
        on_change=calificar_faq,
        args=(intencion_faq,),
    )
    st.button("🔄 Mostrar otra pregunta frecuente", on_click=elegir_otra_faq)

st.divider()
st.subheader("💬 Chat")

for mensaje in st.session_state.mensajes:
    with st.chat_message("user"):
        st.write(mensaje["contenido"])
    with st.chat_message("assistant"):
        st.write(mensaje["respuesta_generada"])
        st.slider(
            "Satisfacción con esta respuesta",
            min_value=0,
            max_value=5,
            value=5,
            step=1,
            key=f"rating_msg_{mensaje['id_mensaje']}",
            on_change=calificar_mensaje,
            args=(mensaje["id_mensaje"],),
        )

texto_usuario = st.chat_input("Escribe tu pregunta...")

if texto_usuario:
    conocimiento = storage.cargar_conocimiento_negocio()
    historial_reciente = st.session_state.mensajes[-2:]

    respuesta_llm, tiempo_ms, hubo_error, detalle_error = consultar_llm(
        texto_usuario, conocimiento, historial_reciente
    )

    mensaje = storage.agregar_mensaje(
        id_conversacion=st.session_state.id_conversacion,
        contenido=texto_usuario,
        respuesta_llm=respuesta_llm,
        tiempo_respuesta_ms=tiempo_ms,
        modelo_utilizado=NOMBRE_MODELO,
        error=hubo_error,
        detalle_error=detalle_error,
    )
    st.session_state.mensajes.append(mensaje)
    st.rerun()
