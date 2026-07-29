"""Implementación en memoria de RepositorioBase, usada en tests y en REPO_BACKEND=fake."""
import threading
import uuid
from typing import Any, Optional

from domain import tablas
from storage.base_repo import RepositorioBase


class FakeRepositorio(RepositorioBase):
    def __init__(self) -> None:
        self._datos: dict[str, list[dict]] = {t: [] for t in tablas.TODAS}
        self._lock = threading.Lock()

    def reset(self) -> None:
        """No forma parte de RepositorioBase: solo para limpiar el estado entre tests."""
        with self._lock:
            self._datos = {t: [] for t in tablas.TODAS}

    def listar(self, tabla: str, **filtros: Any) -> list[dict]:
        with self._lock:
            filas = self._datos.setdefault(tabla, [])
            filtros_activos = {k: v for k, v in filtros.items() if v is not None}
            return [
                dict(fila)
                for fila in filas
                if all(fila.get(k) == v for k, v in filtros_activos.items())
            ]

    def obtener_por_id(self, tabla: str, campo_id: str, valor: Any) -> Optional[dict]:
        filas = self.listar(tabla, **{campo_id: valor})
        return filas[0] if filas else None

    def insertar(self, tabla: str, campo_id: str, registro: dict, prefijo: Optional[str] = None) -> dict:
        with self._lock:
            nuevo = dict(registro)
            if not nuevo.get(campo_id):
                nuevo[campo_id] = str(uuid.uuid4())
            self._datos.setdefault(tabla, []).append(nuevo)
            return dict(nuevo)

    def actualizar(self, tabla: str, campo_id: str, valor: Any, cambios: dict) -> Optional[dict]:
        with self._lock:
            filas = self._datos.setdefault(tabla, [])
            for fila in filas:
                if fila.get(campo_id) == valor:
                    for k, v in cambios.items():
                        if v is not None:
                            fila[k] = v
                    return dict(fila)
            return None

    def eliminar_por_filtro(self, tabla: str, **filtros: Any) -> int:
        with self._lock:
            filas = self._datos.setdefault(tabla, [])
            filtros_activos = {k: v for k, v in filtros.items() if v is not None}

            def _coincide(fila: dict) -> bool:
                for k, v in filtros_activos.items():
                    if isinstance(v, (list, tuple, set)):
                        if fila.get(k) not in v:
                            return False
                    elif fila.get(k) != v:
                        return False
                return True

            restantes = [f for f in filas if not _coincide(f)]
            self._datos[tabla] = restantes
            return len(filas) - len(restantes)
