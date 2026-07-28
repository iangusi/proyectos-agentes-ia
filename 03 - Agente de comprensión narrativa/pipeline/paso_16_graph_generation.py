"""Paso 16: valida invariantes del grafo narrativo (nodos aislados, nombres duplicados).

No persiste ninguna estructura de grafo nueva — services/grafo_service.py (Fase 6) ensambla el
grafo al vuelo desde characters/locations/events/relationships/event_participants en el momento
de cada consulta, porque el filtro de spoilers depende del progreso del lector y cambia por
consulta; persistir un grafo materializado solo duplicaría datos que ya viven en esas tablas.
"""
from dataclasses import dataclass

from domain import tablas
from storage.base_repo import RepositorioBase


@dataclass
class ResultadoGraphValidation:
    nodes_created: int
    edges_created: int
    isolated_nodes: int
    duplicated_names: int


def ejecutar(repo: RepositorioBase, book_id: str) -> ResultadoGraphValidation:
    personajes = repo.listar(tablas.CHARACTERS, book_id=book_id)
    lugares = repo.listar(tablas.LOCATIONS, book_id=book_id)
    eventos = repo.listar(tablas.EVENTS, book_id=book_id)
    relaciones = repo.listar(tablas.RELATIONSHIPS, book_id=book_id)

    ids_eventos_libro = {e["id"] for e in eventos}
    # event_participants no tiene book_id propio; se filtra en Python por los ids de eventos del
    # libro. Aceptable a la escala de un libro (cientos de filas), no se paraliza con un JOIN
    # real porque RepositorioBase no expone joins (ver storage/base_repo.py).
    participantes_libro = [p for p in repo.listar(tablas.EVENT_PARTICIPANTS) if p["event_id"] in ids_eventos_libro]

    nodos_personaje = {p["id"] for p in personajes}
    nodos_lugar = {l["id"] for l in lugares}
    nodos_evento = ids_eventos_libro

    conectados: set[str] = set()
    for relacion in relaciones:
        conectados.add(relacion["source_character_id"])
        conectados.add(relacion["target_character_id"])
    for participante in participantes_libro:
        conectados.add(participante["character_id"])
        conectados.add(participante["event_id"])
    for evento in eventos:
        if evento.get("location_id"):
            conectados.add(evento["location_id"])

    total_nodos = nodos_personaje | nodos_lugar | nodos_evento
    aislados = total_nodos - conectados

    nombres = [p["canonical_name"] for p in personajes]
    duplicados = len(nombres) - len(set(nombres))

    return ResultadoGraphValidation(
        nodes_created=len(total_nodos),
        edges_created=len(relaciones) + len(participantes_libro),
        isolated_nodes=len(aislados),
        duplicated_names=duplicados,
    )
