"""Configuración central del proyecto: variables de entorno, rutas y constantes de negocio."""
from pathlib import Path

from dotenv import load_dotenv
import os

load_dotenv()

BASE_DIR = Path(__file__).resolve().parent
SEED_DIR = BASE_DIR / "documentación y planeación"
PDF_OUTPUT_DIR = BASE_DIR / "pdfs_generados"

# --- Almacenamiento ---
REPO_BACKEND = os.environ.get("REPO_BACKEND", "fake")  # "fake" | "sheets"

# --- Gemini (Interactions API) ---
GEMINI_API_KEY = os.environ.get("GEMINI_API_KEY", "")
MODEL_ID = os.environ.get("MODEL_ID", "gemini-3.6-flash")
MAX_LLM_ITERACIONES = 10

# --- Timeouts de integraciones externas (segundos) ---
TIMEOUT_GEMINI_SEGUNDOS = float(os.environ.get("TIMEOUT_GEMINI_SEGUNDOS", "20"))
TIMEOUT_SHEETS_SEGUNDOS = float(os.environ.get("TIMEOUT_SHEETS_SEGUNDOS", "15"))

# Tiempo máximo que un turno espera el lock por teléfono (services/orchestrator serializa mensajes
# simultáneos del mismo número; ver orchestrator/bloqueo_conversacion.py).
TIMEOUT_LOCK_CONVERSACION_SEGUNDOS = float(os.environ.get("TIMEOUT_LOCK_CONVERSACION_SEGUNDOS", "60"))

LOG_LEVEL = os.environ.get("LOG_LEVEL", "INFO")

# --- Google Sheets ---
GOOGLE_SHEETS_ID = os.environ.get("GOOGLE_SHEETS_ID", "")
GOOGLE_SHEETS_CREDENTIALS_PATH = os.environ.get("GOOGLE_SHEETS_CREDENTIALS_PATH", "credentials/google_service_account.json")


# --- Google Maps Routes API ---
GOOGLE_MAPS_API_KEY = os.environ.get("GOOGLE_MAPS_API_KEY", "")
DIRECCION_TIENDA = os.environ.get(
    "DIRECCION_TIENDA",
    "Av. Universidad 1000, Santa Cruz Atoyac, Benito Juárez, 03310, Ciudad de México",
)

# --- WhatsApp Cloud API ---
WHATSAPP_TOKEN = os.environ.get("WHATSAPP_TOKEN", "")
WHATSAPP_PHONE_NUMBER_ID = os.environ.get("WHATSAPP_PHONE_NUMBER_ID", "")
WHATSAPP_VERIFY_TOKEN = os.environ.get("WHATSAPP_VERIFY_TOKEN", "")
WHATSAPP_API_VERSION = os.environ.get("WHATSAPP_API_VERSION", "v21.0")

# --- Reglas de negocio (Información del negocio, ver documentación y planeación/) ---
VIGENCIA_COTIZACION_DIAS = 7
UMBRAL_DESCUENTO_AUTOMATICO = 20500.0
PORCENTAJE_DESCUENTO_AUTOMATICO = 0.10

# Tarifas de entrega por distancia (km_max, costo_mxn). INFO-014 del negocio.
TARIFAS_ENTREGA = [(5, 80.0), (10, 130.0), (20, 220.0)]
# INFO-013 matiza 20-30km como "sujeto a criterio" y solo escala pasados 30km; se usa el umbral
# más conservador de 20km que exige el documento de planeación (sección 12). Ajustar aquí si se
# decide adoptar el matiz de 30km del JSON de negocio.
DISTANCIA_MAX_KM_SIN_ESCALAMIENTO = 20

ULTIMOS_MENSAJES_RECUPERACION = 4
HISTORIAL_PUBLICO_MAX_MENSAJES = 12
