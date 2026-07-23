"""Servicio de acceso y mutación de eventos, incluida la detección de traslapes."""
from typing import Optional

import config
from storage import json_store as store
from services import fechas_utils, usuarios_service


def listar(**filtros) -> list[dict]:
    return store.listar(config.EVENTOS_PATH, **filtros)


def obtener(id_evento: int) -> Optional[dict]:
    return store.obtener_por_id(config.EVENTOS_PATH, "id_evento", id_evento)


def usuarios_de_evento(id_evento: int) -> list[int]:
    vinculos = store.listar(config.USUARIO_EVENTO_PATH, id_evento=id_evento)
    return [v["id_usuario"] for v in vinculos]


def eventos_de_usuario(id_usuario: int) -> list[int]:
    vinculos = store.listar(config.USUARIO_EVENTO_PATH, id_usuario=id_usuario)
    return [v["id_evento"] for v in vinculos]


def detectar_traslape(
    fecha: str,
    hora: str,
    duracion_minutos: int,
    usuarios: list[int],
    excluir_id_evento: Optional[int] = None,
) -> Optional[dict]:
    """Busca, entre los eventos de la misma fecha, uno cuyo horario se solape Y comparta al
    menos un usuario con el nuevo evento. Devuelve {"error": ...} si hay traslape, None si no.
    """
    inicio = fechas_utils.a_minutos(hora)
    fin = inicio + duracion_minutos
    usuarios_set = set(usuarios)
    for evento in store.listar(config.EVENTOS_PATH, fecha=fecha):
        if excluir_id_evento is not None and evento["id_evento"] == excluir_id_evento:
            continue
        inicio2 = fechas_utils.a_minutos(evento["hora"])
        fin2 = inicio2 + evento["duracion"]
        if not (inicio < fin2 and inicio2 < fin):
            continue
        usuarios_evento2 = set(usuarios_de_evento(evento["id_evento"]))
        interseccion = usuarios_set & usuarios_evento2
        if interseccion:
            nombres = usuarios_service.obtener_nombres(interseccion)
            return {
                "error": (
                    f"Traslape con la reunión '{evento['titulo']}' de usuarios {nombres}, "
                    f"hora: {evento['hora']}, duración: {evento['duracion']} min"
                )
            }
    return None


def crear(
    titulo: str,
    usuarios: list[int],
    fecha: str,
    hora: str,
    duracion_minutos: int,
    ubicacion: str,
    descripcion: str,
) -> dict:
    traslape = detectar_traslape(fecha, hora, duracion_minutos, usuarios)
    if traslape:
        return traslape
    registro = store.insertar(config.EVENTOS_PATH, "id_evento", {
        "titulo": titulo,
        "fecha": fecha,
        "hora": hora,
        "duracion": duracion_minutos,
        "ubicacion": ubicacion,
        "descripcion": descripcion,
    })
    for id_usuario in usuarios:
        store.agregar_vinculo(config.USUARIO_EVENTO_PATH, {"id_usuario": id_usuario, "id_evento": registro["id_evento"]})
    return registro


def actualizar(
    id_evento: int,
    titulo: Optional[str] = None,
    usuarios: Optional[list[int]] = None,
    fecha: Optional[str] = None,
    hora: Optional[str] = None,
    duracion_minutos: Optional[int] = None,
    ubicacion: Optional[str] = None,
    descripcion: Optional[str] = None,
) -> dict:
    actual = obtener(id_evento)
    if actual is None:
        return {"error": f"No se encontró el evento con id {id_evento}."}

    toca_horario = fecha is not None or hora is not None or duracion_minutos is not None or usuarios is not None
    if toca_horario:
        fecha_final = fecha if fecha is not None else actual["fecha"]
        hora_final = hora if hora is not None else actual["hora"]
        duracion_final = duracion_minutos if duracion_minutos is not None else actual["duracion"]
        usuarios_final = usuarios if usuarios is not None else usuarios_de_evento(id_evento)
        traslape = detectar_traslape(fecha_final, hora_final, duracion_final, usuarios_final, excluir_id_evento=id_evento)
        if traslape:
            return traslape

    actualizado = store.actualizar(config.EVENTOS_PATH, "id_evento", id_evento, {
        "titulo": titulo,
        "fecha": fecha,
        "hora": hora,
        "duracion": duracion_minutos,
        "ubicacion": ubicacion,
        "descripcion": descripcion,
    })
    if usuarios is not None:
        store.eliminar_vinculos(config.USUARIO_EVENTO_PATH, id_evento=id_evento)
        for id_usuario in usuarios:
            store.agregar_vinculo(config.USUARIO_EVENTO_PATH, {"id_usuario": id_usuario, "id_evento": id_evento})
    return actualizado


def eliminar(id_evento: int) -> bool:
    eliminado = store.eliminar(config.EVENTOS_PATH, "id_evento", id_evento)
    if eliminado:
        store.eliminar_vinculos(config.USUARIO_EVENTO_PATH, id_evento=id_evento)
    return eliminado
