"""Alta y seguimiento de clientes/prospectos por número de WhatsApp."""
from domain import tablas
from domain.enums import TipoCliente
from services import fechas_utils
from storage.base_repo import RepositorioBase


def obtener_o_crear_por_telefono(repo: RepositorioBase, telefono: str) -> dict:
    existente = repo.obtener_por_id(tablas.CLIENTES, "telefono", telefono)
    if existente:
        return repo.actualizar(
            tablas.CLIENTES, "id_cliente", existente["id_cliente"], {"fecha_ultimo_contacto": fechas_utils.hoy_str()}
        )
    hoy = fechas_utils.hoy_str()
    return repo.insertar(tablas.CLIENTES, "id_cliente", {
        "telefono": telefono,
        "nombre": None,
        "tipo": TipoCliente.PROSPECTO.value,
        "fecha_primer_contacto": hoy,
        "fecha_ultimo_contacto": hoy,
    })


def marcar_como_cliente(repo: RepositorioBase, id_cliente: str) -> dict:
    return repo.actualizar(tablas.CLIENTES, "id_cliente", id_cliente, {"tipo": TipoCliente.CLIENTE.value})


def actualizar_fecha_ultimo_contacto(repo: RepositorioBase, id_cliente: str) -> dict:
    return repo.actualizar(tablas.CLIENTES, "id_cliente", id_cliente, {"fecha_ultimo_contacto": fechas_utils.hoy_str()})


def buscar(repo: RepositorioBase, telefono: str = None, nombre: str = None) -> list[dict]:
    """Usado por el modo administrador: coincidencia exacta de teléfono o subcadena de nombre."""
    if telefono:
        resultado = repo.obtener_por_id(tablas.CLIENTES, "telefono", telefono)
        return [resultado] if resultado else []
    if nombre:
        nombre_buscado = nombre.strip().lower()
        return [c for c in repo.listar(tablas.CLIENTES) if nombre_buscado in (c.get("nombre") or "").lower()]
    return repo.listar(tablas.CLIENTES)
