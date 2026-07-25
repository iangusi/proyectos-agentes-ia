"""Consulta del catálogo de productos y servicios (siempre activos)."""
from typing import Optional

from domain import tablas
from storage.base_repo import RepositorioBase


def _coincide_texto(registro: dict, texto: str) -> bool:
    texto = texto.strip().lower()
    return texto in (registro.get("nombre") or "").lower() or texto in (registro.get("descripcion") or "").lower()


def buscar_productos(
    repo: RepositorioBase, categoria: str = None, texto: str = None, disponibilidad: str = None
) -> list[dict]:
    productos = repo.listar(tablas.PRODUCTOS, categoria=categoria, disponibilidad=disponibilidad, activo=True)
    if texto:
        productos = [p for p in productos if _coincide_texto(p, texto)]
    return productos


def obtener_producto(repo: RepositorioBase, id_producto: str) -> Optional[dict]:
    producto = repo.obtener_por_id(tablas.PRODUCTOS, "id_producto", id_producto)
    if producto and producto.get("activo"):
        return producto
    return None


def comparar_productos(repo: RepositorioBase, ids: list[str]) -> dict:
    encontrados = []
    no_encontrados = []
    for id_producto in ids:
        producto = obtener_producto(repo, id_producto)
        if producto:
            encontrados.append(producto)
        else:
            no_encontrados.append(id_producto)
    return {"productos": encontrados, "no_encontrados": no_encontrados}


def consultar_servicios(repo: RepositorioBase, texto: str = None) -> list[dict]:
    servicios = repo.listar(tablas.SERVICIOS, activo=True)
    if texto:
        servicios = [s for s in servicios if _coincide_texto(s, texto)]
    return servicios


def obtener_servicio(repo: RepositorioBase, id_servicio: str) -> Optional[dict]:
    servicio = repo.obtener_por_id(tablas.SERVICIOS, "id_servicio", id_servicio)
    if servicio and servicio.get("activo"):
        return servicio
    return None
