"""Configuración central del proyecto: variables de entorno, rutas de datos y constantes."""
from pathlib import Path

from dotenv import load_dotenv
import os

load_dotenv()

GEMINI_API_KEY = os.environ.get("GEMINI_API_KEY", "")
MODEL_ID = "gemini-3.5-flash-lite"

BASE_DIR = Path(__file__).resolve().parent
DATA_DIR = BASE_DIR / "data"

USUARIOS_PATH = DATA_DIR / "usuarios.json"
EQUIPOS_PATH = DATA_DIR / "equipos.json"
USUARIO_EQUIPO_PATH = DATA_DIR / "usuario_equipo.json"
DEADLINES_PATH = DATA_DIR / "deadlines.json"
USUARIO_DEADLINE_PATH = DATA_DIR / "usuario_deadline.json"
EVENTOS_PATH = DATA_DIR / "eventos.json"
USUARIO_EVENTO_PATH = DATA_DIR / "usuario_evento.json"
OPERACIONES_ACTIVAS_PATH = DATA_DIR / "operaciones_activas.json"
HISTORIAL_PUBLICO_PATH = DATA_DIR / "historial_publico.json"
HISTORIAL_COMPLETO_PATH = DATA_DIR / "historial_completo.json"

HISTORIAL_PUBLICO_MAX_MENSAJES = 12
MAX_LLM_ITERACIONES = 6

FORMATO_FECHA = "%d/%m/%Y"
