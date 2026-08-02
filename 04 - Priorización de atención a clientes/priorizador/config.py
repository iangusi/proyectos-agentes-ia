"""Configuración del priorizador: carga el .env de la raíz del proyecto (no el de priorizador/)."""
from pathlib import Path

from dotenv import load_dotenv
import os

RAIZ_PROYECTO = Path(__file__).resolve().parent.parent

load_dotenv(RAIZ_PROYECTO / ".env")

SPREADSHEET_ID = os.environ["GOOGLE_SHEETS_ID"]
CREDENTIALS_PATH = str(RAIZ_PROYECTO / os.environ["GOOGLE_SHEETS_CREDENTIALS_PATH"])
