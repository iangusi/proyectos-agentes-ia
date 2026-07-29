"""Borrado completo de un libro: cubre que desaparece todo lo derivado (incluida books) y que un
segundo libro en la misma base no sufre ninguna fuga, sobre todo en las condiciones IN
(chapter_id/scene_id/event_id) que agrupan varias tablas."""
from domain import tablas
from storage import borrado_libro
from storage.vector_base_repo import PuntoVectorial


def _construir_libro(repo, vector_repo, book_id: str, sufijo: str) -> None:
    repo.insertar(tablas.BOOKS, "id", {"id": book_id, "title": f"Libro {sufijo}", "processing_status": "ready"})
    chapter_id = f"cap-{sufijo}"
    scene_id = f"esc-{sufijo}"
    event_id = f"evt-{sufijo}"
    character_id = f"per-{sufijo}"
    chunk_id = f"chunk-{sufijo}"

    repo.insertar(tablas.CHAPTERS, "id", {"id": chapter_id, "book_id": book_id, "sequence_number": 0})
    repo.insertar(tablas.SCENES, "id", {"id": scene_id, "chapter_id": chapter_id, "sequence_number": 0})
    repo.insertar(tablas.CHUNKS, "id", {"id": chunk_id, "scene_id": scene_id, "sequence_number": 0})
    repo.insertar(tablas.CHARACTERS, "id", {"id": character_id, "book_id": book_id, "canonical_name": f"Personaje {sufijo}"})
    repo.insertar(tablas.EVENTS, "id", {"id": event_id, "book_id": book_id, "title": f"Evento {sufijo}"})
    repo.insertar(tablas.EVENT_PARTICIPANTS, "id", {"event_id": event_id, "character_id": character_id})
    repo.insertar(tablas.RELATIONSHIPS, "id", {"book_id": book_id, "character_a_id": character_id})
    repo.insertar(tablas.CHAPTER_SUMMARIES, "id", {"book_id": book_id, "chapter_id": chapter_id})
    repo.insertar(tablas.CHARACTER_PERSONALITY_SNAPSHOTS, "id", {"character_id": character_id, "chapter_id": chapter_id})
    repo.insertar(tablas.RELATIONSHIP_SNAPSHOTS, "id", {"chapter_id": chapter_id})
    repo.insertar(tablas.NARRATIVE_STATE, "id", {"book_id": book_id})
    repo.insertar(tablas.NARRATIVE_STATE_CHECKPOINTS, "id", {"book_id": book_id, "scene_id": scene_id})
    repo.insertar(tablas.PROCESSING_STEPS, "id", {"book_id": book_id, "step_name": "text_extraction"})
    repo.insertar(tablas.ENTITY_ALIASES, "id", {"book_id": book_id})
    repo.insertar(tablas.LOCATIONS, "id", {"book_id": book_id})
    repo.insertar(tablas.ORGANIZATIONS, "id", {"book_id": book_id})
    repo.insertar(tablas.OBJECTS, "id", {"book_id": book_id})
    repo.insertar(tablas.READER_PROGRESS, "id", {"book_id": book_id})
    vector_repo.upsert_chunks([PuntoVectorial(chunk_id=chunk_id, vector=[0.1, 0.2], payload={"book_id": book_id})])


def test_eliminar_libro_completo_borra_todo_y_no_afecta_al_otro_libro(repo, vector_repo):
    _construir_libro(repo, vector_repo, "libro-a", "a")
    _construir_libro(repo, vector_repo, "libro-b", "b")

    borrado_libro.eliminar_libro_completo(repo, vector_repo, "libro-a")

    for tabla in tablas.TODAS:
        filas_restantes = repo.listar(tabla)
        assert all(f.get("book_id") != "libro-a" and f.get("id") != "libro-a" for f in filas_restantes), tabla

    assert repo.listar(tablas.CHAPTERS, chapter_id="cap-a") == []
    assert repo.listar(tablas.SCENES, chapter_id="cap-a") == []
    assert repo.listar(tablas.CHUNKS, scene_id="esc-a") == []
    assert repo.obtener_por_id(tablas.BOOKS, "id", "libro-a") is None

    assert repo.obtener_por_id(tablas.BOOKS, "id", "libro-b") is not None
    assert len(repo.listar(tablas.CHAPTERS, book_id="libro-b")) == 1
    assert len(repo.listar(tablas.CHARACTERS, book_id="libro-b")) == 1
    assert len(repo.listar(tablas.EVENT_PARTICIPANTS, event_id="evt-b")) == 1
    assert len(repo.listar(tablas.CHARACTER_PERSONALITY_SNAPSHOTS, chapter_id="cap-b")) == 1

    assert vector_repo.eliminar_por_libro("libro-a") == 0  # ya no quedaba nada que borrar
    assert vector_repo.eliminar_por_libro("libro-b") == 1  # el otro libro sigue intacto
