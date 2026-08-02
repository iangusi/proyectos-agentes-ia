"""Siembra el Google Sheet del proyecto con datos falsos de Clientes, Usuarios y Tikets.

Uso (desde la raíz del proyecto "04 - Priorización de atención a clientes"):
    python -m seed.sembrar_sheets
"""
import time
from typing import Any, Callable, TypeVar

import gspread

from seed import config
from seed.generar_datos import generar_clientes, generar_tickets, generar_usuarios

T = TypeVar("T")

_MAX_REINTENTOS = 5
_ESPERA_BASE_SEGUNDOS = 2.0


def _con_reintentos(operacion: Callable[[], T]) -> T:
    for intento in range(_MAX_REINTENTOS):
        try:
            return operacion()
        except gspread.exceptions.APIError as e:
            es_cuota = e.response.status_code == 429
            if not es_cuota or intento == _MAX_REINTENTOS - 1:
                raise
            espera = _ESPERA_BASE_SEGUNDOS * (2 ** intento)
            print(f"Cuota de Sheets excedida, reintentando en {espera:.1f}s...")
            time.sleep(espera)
    raise RuntimeError("No debería llegar aquí")


def _escribir_hoja(spreadsheet: Any, nombre: str, filas: list[dict]) -> None:
    columnas = list(filas[0].keys())
    valores = [columnas] + [[fila[c] for c in columnas] for fila in filas]

    def _operacion():
        try:
            worksheet = spreadsheet.worksheet(nombre)
        except gspread.exceptions.WorksheetNotFound:
            worksheet = spreadsheet.add_worksheet(title=nombre, rows=len(valores), cols=len(columnas))
        worksheet.clear()
        worksheet.update(values=valores, range_name="A1")

    _con_reintentos(_operacion)
    print(f"  {nombre}: {len(filas)} filas escritas")


def sembrar() -> None:
    print(f"Conectando a Google Sheets (spreadsheet {config.SPREADSHEET_ID})...")
    cliente_gspread = gspread.service_account(filename=config.CREDENTIALS_PATH)
    spreadsheet = cliente_gspread.open_by_key(config.SPREADSHEET_ID)

    clientes = generar_clientes(n=25)
    usuarios = generar_usuarios(clientes)
    tickets = generar_tickets(clientes)

    print("Escribiendo hojas...")
    _escribir_hoja(spreadsheet, "Clientes", clientes)
    _escribir_hoja(spreadsheet, "Usuarios", usuarios)
    _escribir_hoja(spreadsheet, "Tikets", tickets)

    print("Listo.")


if __name__ == "__main__":
    sembrar()
