"""Interfaz común de repositorio, implementada por FakeRepositorio y SupabaseRepositorio.

El esquema completo (ver storage/schema.sql) es append-only o de transición de estado: ningún
método de escritura borra filas, salvo `eliminar_por_filtro` (única excepción deliberada, para
poder eliminar un libro completo — ver storage/borrado_libro.py).
"""
from abc import ABC, abstractmethod
from typing import Any, Optional


class ErrorRepositorio(Exception):
    """Fallo de conexión o de la API al leer/escribir el almacenamiento estructurado."""


class RepositorioBase(ABC):
    @abstractmethod
    def listar(self, tabla: str, **filtros: Any) -> list[dict]:
        """Filas de `tabla` que igualan (AND, exacto) cada filtro distinto de None. Sin filtros: todas."""

    @abstractmethod
    def obtener_por_id(self, tabla: str, campo_id: str, valor: Any) -> Optional[dict]:
        """Primera fila con `campo_id == valor`, o None si no existe."""

    @abstractmethod
    def insertar(self, tabla: str, campo_id: str, registro: dict, prefijo: Optional[str] = None) -> dict:
        """Inserta `registro`. Si registro[campo_id] ya viene poblado se respeta tal cual; si no,
        se autogenera un UUID. Devuelve la fila completa ya con el id resuelto.

        `prefijo` no se usa en este proyecto (toda tabla usa UUID vía gen_random_uuid()/uuid4);
        se conserva solo por compatibilidad de firma con el patrón de repositorio del curso.
        """

    @abstractmethod
    def actualizar(self, tabla: str, campo_id: str, valor: Any, cambios: dict) -> Optional[dict]:
        """Aplica solo las claves de `cambios` distintas de None sobre la fila con campo_id == valor.
        Devuelve la fila actualizada, o None si no existe.

        None en un valor de `cambios` significa "no tocar este campo". Para limpiar explícitamente
        un campo se pasa cadena vacía "" en vez de None.
        """

    @abstractmethod
    def eliminar_por_filtro(self, tabla: str, **filtros: Any) -> int:
        """Borra filas de `tabla` que igualan (AND) cada filtro distinto de None; un valor
        lista/tupla/set significa "IN (...)". Devuelve cuántas filas se borraron.

        Único método de escritura que sí borra — excepción deliberada al invariante "ningún
        DELETE" del resto del esquema (ver storage/schema.sql y storage/borrado_libro.py, que es
        su único consumidor: eliminar un libro completo es la única operación del proyecto que
        necesita borrado real).
        """
