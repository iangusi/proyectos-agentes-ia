"""Implementación real de RepositorioBase contra Supabase (PostgREST vía supabase-py).

Usa la secret key (service_role), nunca la publishable, porque el backend hace bypass de RLS
intencional para sus procesos internos — no hay sesión de usuario final en este prototipo.
"""
import threading
from typing import Any, Optional

import config
from integrations.errores import ErrorSupabase
from storage.base_repo import RepositorioBase

# Un cliente POR HILO, no uno global compartido.
#
# FastAPI ejecuta cada endpoint síncrono en un hilo del threadpool, así que dos peticiones
# concurrentes (p. ej. la página de personaje, que pide ficha y cronología a la vez) usaban el
# mismo cliente al mismo tiempo. El cliente de supabase-py habla HTTP/2 sobre una única conexión
# cuya máquina de estados no es segura entre hilos: en Windows eso reventaba con
# `WinError 10035 - No se puede completar de forma inmediata una operación de desbloqueo de socket`,
# que el manejador de errores convertía en un 503 aparentemente aleatorio. Verificado en vivo.
#
# threading.local() da a cada hilo su propia conexión y elimina el problema de raíz sin
# serializar las peticiones con un lock (que las pondría en cola sin necesidad).
_local = threading.local()


def _get_cliente():
    cliente: Optional[Any] = getattr(_local, "cliente", None)
    if cliente is None:
        try:
            from supabase import create_client

            cliente = create_client(config.SUPABASE_URL, config.SUPABASE_SECRET_KEY)
            _local.cliente = cliente
        except Exception as e:
            raise ErrorSupabase(f"No se pudo inicializar el cliente de Supabase: {e}") from e
    return cliente


class SupabaseRepositorio(RepositorioBase):
    def __init__(self, cliente: Optional[Any] = None) -> None:
        self._cliente_inyectado = cliente

    def _cliente(self):
        return self._cliente_inyectado if self._cliente_inyectado is not None else _get_cliente()

    def listar(self, tabla: str, **filtros: Any) -> list[dict]:
        try:
            query = self._cliente().table(tabla).select("*")
            for k, v in filtros.items():
                if v is not None:
                    query = query.eq(k, v)
            resultado = query.execute()
            return list(resultado.data or [])
        except ErrorSupabase:
            raise
        except Exception as e:
            raise ErrorSupabase(f"Fallo al listar '{tabla}': {e}") from e

    def obtener_por_id(self, tabla: str, campo_id: str, valor: Any) -> Optional[dict]:
        filas = self.listar(tabla, **{campo_id: valor})
        return filas[0] if filas else None

    def insertar(self, tabla: str, campo_id: str, registro: dict, prefijo: Optional[str] = None) -> dict:
        try:
            nuevo = dict(registro)
            if not nuevo.get(campo_id):
                nuevo.pop(campo_id, None)  # deja que Postgres genere el default (gen_random_uuid())
            resultado = self._cliente().table(tabla).insert(nuevo).execute()
            if not resultado.data:
                raise ErrorSupabase(f"Insert en '{tabla}' no devolvió fila")
            return resultado.data[0]
        except ErrorSupabase:
            raise
        except Exception as e:
            raise ErrorSupabase(f"Fallo al insertar en '{tabla}': {e}") from e

    def actualizar(self, tabla: str, campo_id: str, valor: Any, cambios: dict) -> Optional[dict]:
        try:
            cambios_reales = {k: v for k, v in cambios.items() if v is not None}
            if not cambios_reales:
                return self.obtener_por_id(tabla, campo_id, valor)
            resultado = self._cliente().table(tabla).update(cambios_reales).eq(campo_id, valor).execute()
            return resultado.data[0] if resultado.data else None
        except ErrorSupabase:
            raise
        except Exception as e:
            raise ErrorSupabase(f"Fallo al actualizar '{tabla}': {e}") from e

    def eliminar_por_filtro(self, tabla: str, **filtros: Any) -> int:
        try:
            query = self._cliente().table(tabla).delete()
            for k, v in filtros.items():
                if v is None:
                    continue
                query = query.in_(k, list(v)) if isinstance(v, (list, tuple, set)) else query.eq(k, v)
            resultado = query.execute()
            return len(resultado.data or [])
        except ErrorSupabase:
            raise
        except Exception as e:
            raise ErrorSupabase(f"Fallo al eliminar de '{tabla}': {e}") from e
