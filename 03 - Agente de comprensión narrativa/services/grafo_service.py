"""Ensambla el grafo de relaciones al vuelo desde las tablas relacionales — nunca se persiste
una estructura de grafo separada (ver pipeline/paso_16_graph_generation.py), porque el filtro de
spoilers depende del progreso del lector y cambia en cada consulta.
"""
from domain import tablas
from storage.base_repo import RepositorioBase


def obtener_grafo(repo: RepositorioBase, book_id: str, ultimo_capitulo_permitido: int) -> dict:
    capitulos = {c["id"]: c["sequence_number"] for c in repo.listar(tablas.CHAPTERS, book_id=book_id)}

    nodes = []
    ids_personajes_visibles: set[str] = set()
    for personaje in repo.listar(tablas.CHARACTERS, book_id=book_id):
        primera_aparicion = capitulos.get(personaje.get("first_appearance_chapter_id"))
        if primera_aparicion is not None and primera_aparicion > ultimo_capitulo_permitido:
            continue
        nodes.append({"id": personaje["id"], "type": "character", "label": personaje["canonical_name"]})
        ids_personajes_visibles.add(personaje["id"])

    for lugar in repo.listar(tablas.LOCATIONS, book_id=book_id):
        nodes.append({"id": lugar["id"], "type": "location", "label": lugar["canonical_name"]})

    ids_eventos_visibles: set[str] = set()
    ubicacion_por_evento: dict[str, str] = {}
    for evento in repo.listar(tablas.EVENTS, book_id=book_id):
        numero_capitulo = capitulos.get(evento.get("chapter_id"))
        if numero_capitulo is None or numero_capitulo > ultimo_capitulo_permitido:
            continue
        nodes.append({"id": evento["id"], "type": "event", "label": evento["title"]})
        ids_eventos_visibles.add(evento["id"])
        if evento.get("location_id"):
            ubicacion_por_evento[evento["id"]] = evento["location_id"]

    edges = []
    for relacion in repo.listar(tablas.RELATIONSHIPS, book_id=book_id):
        if relacion.get("valid_from_chapter") is not None and relacion["valid_from_chapter"] > ultimo_capitulo_permitido:
            continue
        if relacion["source_character_id"] not in ids_personajes_visibles or relacion["target_character_id"] not in ids_personajes_visibles:
            continue
        edges.append(
            {
                "source": relacion["source_character_id"],
                "target": relacion["target_character_id"],
                "relation": relacion["relationship_type"],
                "weight": relacion.get("weight"),
            }
        )

    for participante in repo.listar(tablas.EVENT_PARTICIPANTS):
        if participante["event_id"] not in ids_eventos_visibles or participante["character_id"] not in ids_personajes_visibles:
            continue
        edges.append(
            {"source": participante["character_id"], "target": participante["event_id"], "relation": participante["role"], "weight": 1.0}
        )

    for evento_id, location_id in ubicacion_por_evento.items():
        edges.append({"source": location_id, "target": evento_id, "relation": "sucede_en", "weight": 1.0})

    return {"book_id": book_id, "nodes": nodes, "edges": edges}
