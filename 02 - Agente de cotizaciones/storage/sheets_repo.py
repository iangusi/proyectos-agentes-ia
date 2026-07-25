"""Repositorio real sobre Google Sheets, vía gspread + cuenta de servicio.

Cada tabla es una pestaña (worksheet) cuyo encabezado son las columnas de `storage.esquemas`.
Todas las llamadas a la API de Sheets quedan envueltas para traducir cualquier fallo de red o de
la API a ErrorRepositorio: el resto del backend nunca debe depender de excepciones de gspread.
"""
import logging
import threading
import time
from contextlib import contextmanager
from typing import Any, Callable, Optional, TypeVar

import config
from storage import esquemas, ids
from storage.base_repo import ErrorRepositorio, RepositorioBase

logger = logging.getLogger(__name__)

_MAX_REINTENTOS = 5
_ESPERA_BASE_SEGUNDOS = 2.0
_TIMEOUT_LOCK_SEGUNDOS = 90.0  # cubre el peor caso: ~62s de backoff por cuota + una llamada HTTP con timeout

T = TypeVar("T")


def _serializar_valor(valor: Any) -> str:
    if valor is None:
        return ""
    if isinstance(valor, bool):
        return "TRUE" if valor else "FALSE"
    return str(valor)


def _es_error_cuota(e: Exception) -> bool:
    try:
        import gspread
        if isinstance(e, gspread.exceptions.APIError):
            return e.response.status_code == 429
    except Exception:
        pass
    return "429" in str(e) or "Quota exceeded" in str(e)


def _con_reintentos(operacion: Callable[[], T]) -> T:
    intento = 0
    while True:
        try:
            return operacion()
        except Exception as e:
            if not _es_error_cuota(e) or intento >= _MAX_REINTENTOS - 1:
                raise
            espera = _ESPERA_BASE_SEGUNDOS * (2 ** intento)
            logger.warning("Cuota de Sheets excedida, reintentando en %.1fs (intento %d/%d)", espera, intento + 1, _MAX_REINTENTOS)
            time.sleep(espera)
            intento += 1


class SheetsRepositorio(RepositorioBase):
    def __init__(self, spreadsheet_id: str, credentials_path: str, cliente_gspread: Any = None):
        self._spreadsheet_id = spreadsheet_id
        self._credentials_path = credentials_path
        self._cliente = cliente_gspread
        self._worksheets: dict[str, Any] = {}
        self._locks: dict[str, threading.Lock] = {}
        self._locks_guard = threading.Lock()

    def _lock_de(self, tabla: str) -> threading.Lock:
        with self._locks_guard:
            if tabla not in self._locks:
                self._locks[tabla] = threading.Lock()
            return self._locks[tabla]

    @contextmanager
    def _adquirir_lock(self, tabla: str):
        lock = self._lock_de(tabla)
        if not lock.acquire(timeout=_TIMEOUT_LOCK_SEGUNDOS):
            raise ErrorRepositorio(f"No se pudo adquirir el lock de escritura para '{tabla}' tras {_TIMEOUT_LOCK_SEGUNDOS}s.")
        try:
            yield
        finally:
            lock.release()

    def _obtener_cliente(self):
        if self._cliente is None:
            try:
                import gspread
                self._cliente = gspread.service_account(filename=self._credentials_path)
                self._cliente.set_timeout(config.TIMEOUT_SHEETS_SEGUNDOS)
            except Exception as e:
                raise ErrorRepositorio(f"No se pudo autenticar con Google Sheets: {e}") from e
        return self._cliente

    def _worksheet(self, tabla: str):
        if tabla in self._worksheets:
            return self._worksheets[tabla]
        try:
            cliente = self._obtener_cliente()
            hoja = cliente.open_by_key(self._spreadsheet_id)
            try:
                ws = hoja.worksheet(tabla)
            except Exception:
                columnas = esquemas.COLUMNAS.get(tabla, [])
                ws = hoja.add_worksheet(title=tabla, rows=1000, cols=max(len(columnas), 1))
                if columnas:
                    ws.append_row(columnas)
        except ErrorRepositorio:
            raise
        except Exception as e:
            raise ErrorRepositorio(f"No se pudo abrir la pestaña '{tabla}' en Google Sheets: {e}") from e
        self._worksheets[tabla] = ws
        return ws

    def _leer_filas(self, tabla: str) -> list[dict]:
        try:
            ws = self._worksheet(tabla)
            registros = _con_reintentos(ws.get_all_records)
        except ErrorRepositorio:
            raise
        except Exception as e:
            raise ErrorRepositorio(f"No se pudo leer la pestaña '{tabla}' de Google Sheets: {e}") from e
        return [esquemas.castear_registro(tabla, r) for r in registros]

    def listar(self, tabla: str, **filtros: Any) -> list[dict]:
        registros = self._leer_filas(tabla)
        filtros_activos = {k: v for k, v in filtros.items() if v is not None}
        if not filtros_activos:
            return registros
        return [r for r in registros if all(r.get(k) == v for k, v in filtros_activos.items())]

    def obtener_por_id(self, tabla: str, campo_id: str, valor: Any) -> Optional[dict]:
        for r in self.listar(tabla, **{campo_id: valor}):
            return r
        return None

    def insertar(self, tabla: str, campo_id: str, registro: dict, prefijo: Optional[str] = None) -> dict:
        with self._adquirir_lock(tabla):
            registros_actuales = self._leer_filas(tabla)
            columnas = esquemas.COLUMNAS.get(tabla, list(registro.keys()))
            nuevo = dict(registro)
            nuevo[campo_id] = ids.generar_id(registros_actuales, campo_id, tabla, nuevo.get(campo_id))
            fila = [_serializar_valor(nuevo.get(col)) for col in columnas]
            try:
                ws = self._worksheet(tabla)
                _con_reintentos(lambda: ws.append_row(fila))
            except ErrorRepositorio:
                raise
            except Exception as e:
                raise ErrorRepositorio(f"No se pudo insertar en '{tabla}': {e}") from e
            return {col: nuevo.get(col) for col in columnas}

    def actualizar(self, tabla: str, campo_id: str, valor: Any, cambios: dict) -> Optional[dict]:
        with self._adquirir_lock(tabla):
            try:
                ws = self._worksheet(tabla)
                valores = _con_reintentos(ws.get_all_values)
            except ErrorRepositorio:
                raise
            except Exception as e:
                raise ErrorRepositorio(f"No se pudo leer '{tabla}' para actualizar: {e}") from e

            if not valores:
                return None
            encabezado = valores[0]
            columnas = esquemas.COLUMNAS.get(tabla, encabezado)
            if campo_id not in encabezado:
                raise ErrorRepositorio(f"La columna '{campo_id}' no existe en la pestaña '{tabla}'.")
            indice_id = encabezado.index(campo_id)

            for num_fila, fila_valores in enumerate(valores[1:], start=2):
                valor_actual = fila_valores[indice_id] if indice_id < len(fila_valores) else ""
                if valor_actual != str(valor):
                    continue
                registro_actual = {
                    col: (fila_valores[i] if i < len(fila_valores) else "")
                    for i, col in enumerate(encabezado)
                }
                for k, v in cambios.items():
                    if v is not None:
                        registro_actual[k] = _serializar_valor(v) if not isinstance(v, str) else v
                fila_nueva = [registro_actual.get(col, "") for col in columnas]
                try:
                    _con_reintentos(lambda: ws.update(f"A{num_fila}", [fila_nueva]))
                except Exception as e:
                    raise ErrorRepositorio(f"No se pudo actualizar la fila en '{tabla}': {e}") from e
                return esquemas.castear_registro(tabla, dict(zip(columnas, fila_nueva)))
            return None
