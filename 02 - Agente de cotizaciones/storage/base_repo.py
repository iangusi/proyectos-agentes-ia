"""Interfaz común de repositorio, implementada por FakeRepositorio y SheetsRepositorio.

Ningún método de escritura borra filas: las reglas de negocio siempre transicionan estados
(p. ej. "cancelada", "resuelto") o crean nuevas versiones, nunca eliminan históricos.
"""
from abc import ABC, abstractmethod
from typing import Any, Optional


class ErrorRepositorio(Exception):
    """Fallo de conexión o de la API al leer/escribir el almacenamiento (p. ej. Google Sheets)."""


class RepositorioBase(ABC):
    @abstractmethod
    def listar(self, tabla: str, **filtros: Any) -> list[dict]:
        """Filas de `tabla` que igualan (AND, exacto) cada filtro distinto de None. Sin filtros: todas."""

    @abstractmethod
    def obtener_por_id(self, tabla: str, campo_id: str, valor: Any) -> Optional[dict]:
        """Primera fila con `campo_id == valor`, o None si no existe."""

    @abstractmethod
    def insertar(self, tabla: str, campo_id: str, registro: dict, prefijo: Optional[str] = None) -> dict:
        """Inserta `registro`. Si registro[campo_id] ya viene poblado (ids fijos de semilla) se
        respeta tal cual; si no, se autogenera un id con el `prefijo` dado. Devuelve la fila completa."""

    @abstractmethod
    def actualizar(self, tabla: str, campo_id: str, valor: Any, cambios: dict) -> Optional[dict]:
        """Aplica solo las claves de `cambios` distintas de None sobre la fila con campo_id == valor.
        Devuelve la fila actualizada, o None si no existe.

        None en un valor de `cambios` significa "no tocar este campo" (permite pasar solo lo que
        cambió). Para limpiar explícitamente un campo (p. ej. previous_interaction_id al
        reactivar), se pasa cadena vacía "" en vez de None: los servicios que leen esos campos
        deben tratar "" como equivalente a "sin valor"."""
