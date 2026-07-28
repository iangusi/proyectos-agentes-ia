"""Línea de tiempo global: eventos agrupados en 'lanes' por lugar, filtrados por progreso."""
from typing import Literal, Optional

from domain import tablas
from services import progreso_service
from storage.base_repo import RepositorioBase


def _clave_orden(orden: str):
    if orden == "historia":
        def clave(evento: dict):
            tiene_fecha = evento.get("tiempo_historia_estimado") is not None
            return (0, evento["tiempo_historia_estimado"]) if tiene_fecha else (1, evento.get("orden_narrativo") or 0)
        return clave

    def clave(evento: dict):
        return (evento.get("orden_narrativo") or 0,)
    return clave


def obtener_linea_global(
    repo: RepositorioBase, book_id: str, ultimo_capitulo_permitido: int, orden: Literal["narrativo", "historia"] = "narrativo"
) -> dict:
    capitulos = {c["id"]: c["sequence_number"] for c in repo.listar(tablas.CHAPTERS, book_id=book_id)}
    eventos = repo.listar(tablas.EVENTS, book_id=book_id)
    for evento in eventos:
        evento["chapter_number"] = capitulos.get(evento.get("chapter_id"))
    eventos_visibles = progreso_service.filtrar_por_capitulo(eventos, "chapter_number", ultimo_capitulo_permitido)

    titulos_capitulo = {c["id"]: c.get("display_title") for c in repo.listar(tablas.CHAPTERS, book_id=book_id)}

    ids_eventos_visibles = {e["id"] for e in eventos_visibles}
    personajes_por_id = {p["id"]: p["canonical_name"] for p in repo.listar(tablas.CHARACTERS, book_id=book_id)}
    personajes_por_evento: dict[str, list[str]] = {}
    participantes_por_evento: dict[str, list[dict]] = {}
    for participante in repo.listar(tablas.EVENT_PARTICIPANTS):
        if participante["event_id"] in ids_eventos_visibles:
            nombre = personajes_por_id.get(participante["character_id"], "?")
            personajes_por_evento.setdefault(participante["event_id"], []).append(nombre)
            participantes_por_evento.setdefault(participante["event_id"], []).append(
                {"personaje_id": participante["character_id"], "nombre": nombre, "rol": participante.get("role")}
            )

    lugares_por_id = {l["id"]: l["canonical_name"] for l in repo.listar(tablas.LOCATIONS, book_id=book_id)}

    tamano_grupo: dict[str, int] = {}
    for evento in eventos_visibles:
        gid = evento.get("parallel_group_id")
        if gid:
            tamano_grupo[gid] = tamano_grupo.get(gid, 0) + 1
    ids_por_grupo: dict[str, list[str]] = {}
    for evento in eventos_visibles:
        gid = evento.get("parallel_group_id")
        if gid and tamano_grupo.get(gid, 0) >= 2:
            ids_por_grupo.setdefault(gid, []).append(evento["id"])

    lanes: dict[Optional[str], dict] = {}
    for evento in sorted(eventos_visibles, key=_clave_orden(orden)):
        location_id = evento.get("location_id")
        lane = lanes.setdefault(
            location_id,
            {"location_id": location_id, "location_name": lugares_por_id.get(location_id, "Sin lugar"), "events": []},
        )
        gid = evento.get("parallel_group_id")
        paralelos = [eid for eid in ids_por_grupo.get(gid, []) if eid != evento["id"]] if gid else []
        lane["events"].append(
            {
                "event_id": evento["id"],
                "orden_narrativo": evento.get("orden_narrativo"),
                "chapter_number": evento.get("chapter_number"),
                "chapter_title": titulos_capitulo.get(evento.get("chapter_id")),
                "scene_id": evento.get("scene_id"),
                "title": evento.get("title"),
                # El relato del evento: sin él la línea de tiempo es una fila de títulos sueltos y
                # no explica nada a quien no ha leído el libro. Va solo, sin apartados de causa y
                # consecuencia, porque el relato ya las cuenta hiladas.
                "relato": evento.get("description"),
                "location_name": lugares_por_id.get(location_id, "Sin lugar"),
                "characters": personajes_por_evento.get(evento["id"], []),
                "participantes": participantes_por_evento.get(evento["id"], []),
                "importance": evento.get("importance"),
                "time_relation_type": evento.get("time_relation_type"),
                "tiempo_historia_estimado": evento.get("tiempo_historia_estimado"),
                "parallel_with": paralelos,
            }
        )

    return {"book_id": book_id, "ultimo_capitulo_permitido": ultimo_capitulo_permitido, "lanes": list(lanes.values())}
