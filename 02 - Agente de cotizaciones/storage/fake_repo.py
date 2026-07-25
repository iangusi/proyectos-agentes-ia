"""Repositorio en memoria: mismo contrato que SheetsRepositorio, usado en tests y en desarrollo
local sin credenciales (REPO_BACKEND=fake). Sembrado con los JSON de ejemplo del negocio.
"""
import json
import threading
from typing import Any, Optional

import config
from domain import tablas
from storage import ids
from storage.base_repo import RepositorioBase


class FakeRepositorio(RepositorioBase):
    def __init__(self, seed: bool = True):
        self._datos: dict[str, list[dict]] = {t: [] for t in tablas.TODAS}
        self._lock = threading.Lock()
        if seed:
            self._sembrar()

    def reset(self, seed: bool = True) -> None:
        with self._lock:
            self._datos = {t: [] for t in tablas.TODAS}
        if seed:
            self._sembrar()

    def _sembrar(self) -> None:
        self._sembrar_desde_json(tablas.PRODUCTOS, "productos.json", "id_producto")
        self._sembrar_desde_json(tablas.INFORMACION_NEGOCIO, "Información del negocio.json", "id_informacion")
        self._sembrar_servicios()

    def _sembrar_desde_json(self, tabla: str, archivo: str, campo_id: str) -> None:
        ruta = config.SEED_DIR / archivo
        if not ruta.exists():
            return
        with open(ruta, "r", encoding="utf-8") as f:
            registros = json.load(f)
        with self._lock:
            self._datos[tabla] = list(registros)

    def _sembrar_servicios(self) -> None:
        ruta = config.SEED_DIR / "servicios.json"
        if not ruta.exists():
            return
        with open(ruta, "r", encoding="utf-8") as f:
            registros = json.load(f)
        with self._lock:
            existentes: list[dict] = []
            for registro in registros:
                nuevo = dict(registro)
                nuevo["id_servicio"] = ids.generar_id(existentes, "id_servicio", tablas.SERVICIOS)
                existentes.append(nuevo)
            self._datos[tablas.SERVICIOS] = existentes

    def listar(self, tabla: str, **filtros: Any) -> list[dict]:
        with self._lock:
            registros = list(self._datos.get(tabla, []))
        filtros_activos = {k: v for k, v in filtros.items() if v is not None}
        if not filtros_activos:
            return registros
        return [r for r in registros if all(r.get(k) == v for k, v in filtros_activos.items())]

    def obtener_por_id(self, tabla: str, campo_id: str, valor: Any) -> Optional[dict]:
        for r in self.listar(tabla):
            if r.get(campo_id) == valor:
                return r
        return None

    def insertar(self, tabla: str, campo_id: str, registro: dict, prefijo: Optional[str] = None) -> dict:
        with self._lock:
            registros = self._datos.setdefault(tabla, [])
            nuevo = dict(registro)
            nuevo[campo_id] = ids.generar_id(registros, campo_id, tabla, nuevo.get(campo_id))
            registros.append(nuevo)
            return dict(nuevo)

    def actualizar(self, tabla: str, campo_id: str, valor: Any, cambios: dict) -> Optional[dict]:
        with self._lock:
            registros = self._datos.get(tabla, [])
            for r in registros:
                if r.get(campo_id) == valor:
                    for k, v in cambios.items():
                        if v is not None:
                            r[k] = v
                    return dict(r)
            return None
