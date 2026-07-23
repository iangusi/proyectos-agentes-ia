"""Interfaz de chat del Gestor de Agenda (Streamlit)."""
import streamlit as st

from orchestrator import orchestrator
from orchestrator.operaciones_repo import obtener_activa
from services import usuarios_service

st.set_page_config(page_title="Gestor de Agenda", page_icon="🗓️")
st.title("🗓️ Gestor de Agenda")

usuarios = usuarios_service.listar()
if not usuarios:
    st.error("No hay usuarios registrados en data/usuarios.json.")
    st.stop()

opciones = {f"{u['nombre']} — {u['puesto']}": u["id_usuario"] for u in usuarios}
etiqueta = st.sidebar.selectbox("Usuario activo", list(opciones.keys()))
id_usuario = opciones[etiqueta]

op_activa = obtener_activa(id_usuario)
if op_activa and op_activa.requiere_confirmacion and not op_activa.confirmada:
    st.caption("Esperando tu confirmación…")

for m in orchestrator.historial_de_usuario(id_usuario):
    rol_ui = "user" if m["rol"] == "usuario" else "assistant"
    with st.chat_message(rol_ui):
        st.markdown(m["texto"])

texto = st.chat_input("Escribe tu mensaje...")
if texto:
    with st.spinner("Pensando..."):
        try:
            orchestrator.manejar_mensaje(id_usuario, texto)
            st.rerun()
        except Exception as e:
            st.error(f"Ocurrió un error inesperado: {e}")
