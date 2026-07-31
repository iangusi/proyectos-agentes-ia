"""Configuración central del proyecto: variables de entorno, rutas y constantes de negocio."""
from pathlib import Path

from dotenv import load_dotenv
import os

load_dotenv()

BASE_DIR = Path(__file__).resolve().parent
DATA_DIR = BASE_DIR / "data"
LIBROS_SUBIDOS_DIR = DATA_DIR / "libros_subidos"
LIBROS_PRUEBA_DIR = DATA_DIR / "libros_prueba"

# --- Almacenamiento estructurado ---
REPO_BACKEND = os.environ.get("REPO_BACKEND", "fake")  # "fake" | "supabase"

SUPABASE_URL = os.environ.get("SUPABASE_URL", "")
SUPABASE_PUBLISHABLE_KEY = os.environ.get("SUPABASE_PUBLISHABLE_KEY", "")
SUPABASE_SECRET_KEY = os.environ.get("SUPABASE_SECRET_KEY", "")
SUPABASE_JWKS_URL = os.environ.get("SUPABASE_JWKS_URL", "")
SUPABASE_DB_URL = os.environ.get("SUPABASE_DB_URL", "")  # solo para scripts/aplicar_schema.py

# --- Almacenamiento vectorial ---
VECTOR_BACKEND = os.environ.get("VECTOR_BACKEND", "fake")  # "fake" | "qdrant"

QDRANT_APY_KEY = os.environ.get("QDRANT_APY_KEY", "")
QDRANT_CLUSTER_ENDPOINT = os.environ.get("QDRANT_CLUSTER_ENDPOINT", "")
QDRANT_COLLECTION_NAME = os.environ.get("QDRANT_COLLECTION_NAME", "narrativa_chunks")

# --- Gemini (salida estructurada + embeddings) ---
def _cargar_google_api_keys() -> list[str]:
    """Soporta rotación entre varias cuentas: GOOGLE_API_KEY_1, _2, _3... (en ese orden). Si no
    hay ninguna numerada, cae a la variable simple GOOGLE_API_KEY para proyectos de una sola
    cuenta."""
    claves = []
    i = 1
    while True:
        clave = os.environ.get(f"GOOGLE_API_KEY_{i}")
        if not clave:
            break
        claves.append(clave)
        i += 1
    if claves:
        return claves
    clave_unica = os.environ.get("GOOGLE_API_KEY", "")
    return [clave_unica] if clave_unica else []


GOOGLE_API_KEYS = _cargar_google_api_keys()
ESPERA_CUOTA_AGOTADA_SEGUNDOS = int(os.environ.get("ESPERA_CUOTA_AGOTADA_SEGUNDOS", "60"))
# Tras este número de ciclos completos sin que ninguna key recupere cuota, _llamar_con_rotacion se
# rinde (ErrorCuotaAgotada) en vez de esperar para siempre: el paso queda 'failed' y el libro
# reintentable manualmente, sin bloquear el BackgroundTask indefinidamente.
MAX_CICLOS_ESPERA_CUOTA = int(os.environ.get("MAX_CICLOS_ESPERA_CUOTA", "4"))
MODEL_ID = os.environ.get("MODEL_ID", "gemini-3.5-flash")
EMBEDDING_MODEL = os.environ.get("EMBEDDING_MODEL", "gemini-embedding-001")
EMBEDDING_DIMENSIONS = int(os.environ.get("EMBEDDING_DIMENSIONS", "768"))

# --- Parámetros de generación ---
# Sin estos, el SDK usa sus defaults y el modelo tiende a emitir lo MÍNIMO que satisface el
# response_schema: títulos sueltos en vez de explicaciones. La extracción de hechos va con
# temperatura baja (queremos fidelidad al texto); la síntesis y el chat, que redactan prosa
# para un humano, con temperatura media.
TEMPERATURA_EXTRACCION = float(os.environ.get("TEMPERATURA_EXTRACCION", "0.25"))
TEMPERATURA_SINTESIS = float(os.environ.get("TEMPERATURA_SINTESIS", "0.6"))
TEMPERATURA_CHAT = float(os.environ.get("TEMPERATURA_CHAT", "0.6"))
MAX_OUTPUT_TOKENS = int(os.environ.get("MAX_OUTPUT_TOKENS", "8192"))
# Los modelos Gemini 3 piensan internamente antes de responder, con presupuesto AUTOMÁTICO por
# defecto (puede consumir el MAX_OUTPUT_TOKENS entero sin dejar nada para el JSON de salida,
# devolviendo respuesta.text=None). Se acota explícitamente para garantizar que siempre quede
# espacio para la salida real (ver integrations/gemini_client.py::generar_structured).
THINKING_BUDGET_TOKENS = int(os.environ.get("THINKING_BUDGET_TOKENS", "2048"))

# --- Timeouts de integraciones externas (segundos) ---
# 120s (no 30) porque las salidas largas de la síntesis por capítulo tardan bastante más.
TIMEOUT_GEMINI_SEGUNDOS = float(os.environ.get("TIMEOUT_GEMINI_SEGUNDOS", "120"))
TIMEOUT_SUPABASE_SEGUNDOS = float(os.environ.get("TIMEOUT_SUPABASE_SEGUNDOS", "15"))
TIMEOUT_QDRANT_SEGUNDOS = float(os.environ.get("TIMEOUT_QDRANT_SEGUNDOS", "15"))

LOG_LEVEL = os.environ.get("LOG_LEVEL", "INFO")

# --- API / frontend ---
FRONTEND_ORIGIN = os.environ.get("FRONTEND_ORIGIN", "http://localhost:5173")

# --- Reglas de negocio del pipeline de ingesta (Planeación.txt) ---
FORMATOS_SOPORTADOS = ("text/plain",)
MAX_UPLOAD_MB = int(os.environ.get("MAX_UPLOAD_MB", "10"))
MAX_UPLOAD_BYTES = MAX_UPLOAD_MB * 1024 * 1024
MIN_CARACTERES_VALIDOS = 200

CHUNK_TOKENS_OBJETIVO = 700
CHUNK_TOKENS_MAX = 800
CHUNK_TOKENS_MIN_ESCENA = 0  # una escena más corta que el objetivo produce un solo chunk
CHUNK_OVERLAP_TOKENS = 100

ESCENA_PALABRAS_MINIMAS = 100  # escenas más cortas se fusionan con la adyacente

# Paso 14b: una llamada LLM extra por capítulo que redacta el recap para el lector + los dossiers
# de personaje. Desactivable porque duplica el coste en libros de muchos capítulos cortos.
SINTESIS_CAPITULO_ACTIVA = os.environ.get("SINTESIS_CAPITULO_ACTIVA", "1") not in ("0", "false", "False")
# Cuántos resúmenes de capítulo completos (los más recientes) entran en el contexto del chat; del
# resto solo va el "qué cambió", que es una línea.
CHAT_RESUMENES_COMPLETOS = int(os.environ.get("CHAT_RESUMENES_COMPLETOS", "3"))
CHAT_MAX_TURNOS_HISTORIAL = int(os.environ.get("CHAT_MAX_TURNOS_HISTORIAL", "6"))

# Paso 14b: cuántos capítulos anteriores entran con su resumen_breve completo al contexto de la
# síntesis; el resto de la historia se resume en un único resumen_acumulado de tamaño acotado (ver
# pipeline/paso_14b_chapter_synthesis.py::_contexto_capitulos_anteriores) — sin esta ventana, el
# contexto crece sin límite capítulo a capítulo en libros largos.
VENTANA_CAPITULOS_SINTESIS = int(os.environ.get("VENTANA_CAPITULOS_SINTESIS", "8"))
# Personajes con snapshot en al menos este número de capítulos distintos se consideran
# recurrentes/principales y entran igual al contexto de síntesis aunque lleven tiempo sin aparecer.
UMBRAL_APARICIONES_PERSONAJE_PRINCIPAL = int(os.environ.get("UMBRAL_APARICIONES_PERSONAJE_PRINCIPAL", "3"))

MAX_INTENTOS_LLM = 3
