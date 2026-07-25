"""Casos y escalamientos: creación, consulta y cierre, con enlace a la conversación relacionada."""
from typing import Optional

from domain import tablas
from domain.enums import EstadoCaso
from services import conversaciones_service, fechas_utils
from storage.base_repo import RepositorioBase


def crear_caso(
    repo: RepositorioBase,
    id_cliente: Optional[str],
    id_conversacion: str,
    id_cotizacion: Optional[str],
    tipo: str,
    motivo: str,
    resumen: str,
) -> dict:
    ahora = fechas_utils.ahora_str()
    caso = repo.insertar(tablas.CASOS, "id_caso", {
        "id_cliente": id_cliente,
        "id_conversacion": id_conversacion,
        "id_cotizacion": id_cotizacion,
        "tipo": tipo,
        "motivo": motivo,
        "resumen": resumen,
        "estado": EstadoCaso.ABIERTO.value,
        "fecha_escalamiento": ahora,
        "ultima_actualizacion": ahora,
        "nota_reactivacion": None,
    })
    conversaciones_service.actualizar_activos(repo, id_conversacion, id_caso_activo=caso["id_caso"])
    return caso


def obtener(repo: RepositorioBase, id_caso: str) -> Optional[dict]:
    return repo.obtener_por_id(tablas.CASOS, "id_caso", id_caso)


def marcar_caso(repo: RepositorioBase, id_caso: str, estado: str, nota: Optional[str] = None) -> Optional[dict]:
    caso = obtener(repo, id_caso)
    if caso is None:
        return None
    cambios = {"estado": estado, "ultima_actualizacion": fechas_utils.ahora_str()}
    if nota is not None:
        cambios["nota_reactivacion"] = nota
    actualizado = repo.actualizar(tablas.CASOS, "id_caso", id_caso, cambios)
    if estado == EstadoCaso.RESUELTO.value:
        conversaciones_service.actualizar_activos(repo, caso["id_conversacion"], id_caso_activo="")
    return actualizado


def listar_casos(repo: RepositorioBase, id_cliente: str = None, estado: str = None) -> list[dict]:
    return repo.listar(tablas.CASOS, id_cliente=id_cliente, estado=estado)


def anotar_reactivacion(repo: RepositorioBase, id_caso: str, nota: str) -> Optional[dict]:
    """Guarda quién reactivó y su nota sin tocar el estado del caso (se mantiene tal cual)."""
    return repo.actualizar(
        tablas.CASOS, "id_caso", id_caso, {"nota_reactivacion": nota, "ultima_actualizacion": fechas_utils.ahora_str()}
    )
