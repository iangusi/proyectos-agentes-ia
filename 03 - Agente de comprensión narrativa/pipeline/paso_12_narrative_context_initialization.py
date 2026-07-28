"""Paso 12: crea (una sola vez por libro) el estado narrativo inicial que alimenta el análisis
secuencial de escenas. Si ya existe (libro con capítulos agregados incrementalmente), lo reutiliza
tal cual — no se reinicia el estado global al agregar capítulos nuevos.
"""
from dataclasses import dataclass

from domain import tablas
from storage.base_repo import RepositorioBase

ESTADO_GLOBAL_INICIAL = {
    "characters": [],
    "locations": [],
    "organizations": [],
    "objects": [],
    "relationships": [],
    "important_events": [],
}
ESTADO_CAPITULO_INICIAL = {"summary": "", "active_characters": [], "active_locations": [], "open_events": []}
MEMORIA_ESCENA_INICIAL = {"previous_scene_summary": None, "previous_scene_entities": [], "previous_scene_events": []}


@dataclass
class ContextoInicial:
    narrative_state_id: str
    global_state: dict
    chapter_state: dict
    scene_memory: dict
    last_processed_scene_id: str | None


def ejecutar(repo: RepositorioBase, book_id: str) -> ContextoInicial:
    existente = repo.listar(tablas.NARRATIVE_STATE, book_id=book_id)
    if existente:
        fila = existente[0]
        return ContextoInicial(
            narrative_state_id=fila["id"],
            global_state=fila["global_state"],
            chapter_state=fila["chapter_state"],
            scene_memory=fila["scene_memory"],
            last_processed_scene_id=fila.get("last_processed_scene_id"),
        )

    fila = repo.insertar(
        tablas.NARRATIVE_STATE,
        "id",
        {
            "book_id": book_id,
            "global_state": dict(ESTADO_GLOBAL_INICIAL),
            "chapter_state": dict(ESTADO_CAPITULO_INICIAL),
            "scene_memory": dict(MEMORIA_ESCENA_INICIAL),
        },
    )
    return ContextoInicial(
        narrative_state_id=fila["id"],
        global_state=fila["global_state"],
        chapter_state=fila["chapter_state"],
        scene_memory=fila["scene_memory"],
        last_processed_scene_id=None,
    )
