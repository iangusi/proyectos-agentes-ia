"""Conexión a Google Sheets: lectura y escritura de hojas, con reintento ante error de cuota.

Mismo patrón que seed/sembrar_sheets.py, generalizado para también poder leer hojas
(seed solo escribía).
"""
import time
from typing import Any, Callable, TypeVar

import gspread

from priorizador import config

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


class ClienteSheets:
    def __init__(self) -> None:
        cliente_gspread = gspread.service_account(filename=config.CREDENTIALS_PATH)
        self._spreadsheet = cliente_gspread.open_by_key(config.SPREADSHEET_ID)

    def leer_hoja(self, nombre: str) -> list[dict]:
        def _operacion():
            worksheet = self._spreadsheet.worksheet(nombre)
            # UNFORMATTED_VALUE evita que get_all_records() lea el número ya renderizado
            # según el locale del Sheet (p.ej. "0,3" en es_ES) y lo malinterprete como
            # entero (la coma se confunde con separador de miles al re-parsear a número).
            return worksheet.get_all_records(value_render_option="UNFORMATTED_VALUE")

        return _con_reintentos(_operacion)

    def hoja_existe(self, nombre: str) -> bool:
        try:
            self._spreadsheet.worksheet(nombre)
            return True
        except gspread.exceptions.WorksheetNotFound:
            return False

    def escribir_hoja(self, nombre: str, filas: list[dict]) -> None:
        columnas = list(filas[0].keys())
        valores = [columnas] + [[fila[c] for c in columnas] for fila in filas]

        def _operacion():
            try:
                worksheet = self._spreadsheet.worksheet(nombre)
            except gspread.exceptions.WorksheetNotFound:
                worksheet = self._spreadsheet.add_worksheet(title=nombre, rows=len(valores), cols=len(columnas))
            worksheet.clear()
            worksheet.update(values=valores, range_name="A1")

        _con_reintentos(_operacion)
