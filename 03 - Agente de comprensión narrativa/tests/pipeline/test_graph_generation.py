from domain import tablas
from pipeline import paso_16_graph_generation as paso


def test_sin_datos_no_hay_nodos_ni_aislados(repo):
    resultado = paso.ejecutar(repo, "libro-vacio")
    assert resultado.nodes_created == 0
    assert resultado.isolated_nodes == 0
    assert resultado.duplicated_names == 0


def test_personaje_sin_ninguna_conexion_es_aislado(repo):
    book_id = "libro-1"
    repo.insertar(tablas.CHARACTERS, "id", {"book_id": book_id, "canonical_name": "Personaje Solitario"})
    resultado = paso.ejecutar(repo, book_id)
    assert resultado.nodes_created == 1
    assert resultado.isolated_nodes == 1


def test_personaje_conectado_por_relacion_no_es_aislado(repo):
    book_id = "libro-1"
    elena = repo.insertar(tablas.CHARACTERS, "id", {"book_id": book_id, "canonical_name": "Elena"})
    ismael = repo.insertar(tablas.CHARACTERS, "id", {"book_id": book_id, "canonical_name": "Ismael"})
    repo.insertar(tablas.RELATIONSHIPS, "id", {"book_id": book_id, "source_character_id": elena["id"], "target_character_id": ismael["id"], "relationship_type": "conoce"})

    resultado = paso.ejecutar(repo, book_id)
    assert resultado.nodes_created == 2
    assert resultado.isolated_nodes == 0
    assert resultado.edges_created == 1


def test_personaje_conectado_solo_por_participacion_en_evento_no_es_aislado(repo):
    book_id = "libro-1"
    cap = repo.insertar(tablas.CHAPTERS, "id", {"book_id": book_id, "sequence_number": 0, "display_title": "Cap", "chapter_type": "chapter", "content_text": "x", "start_offset": 0, "end_offset": 1})
    personaje = repo.insertar(tablas.CHARACTERS, "id", {"book_id": book_id, "canonical_name": "Elena"})
    evento = repo.insertar(tablas.EVENTS, "id", {"book_id": book_id, "chapter_id": cap["id"], "title": "Evento", "evidence_text": "ev", "importance": 1, "time_relation_type": "desconocido"})
    repo.insertar(tablas.EVENT_PARTICIPANTS, "id", {"event_id": evento["id"], "character_id": personaje["id"], "role": "protagonista"})

    resultado = paso.ejecutar(repo, book_id)
    assert resultado.isolated_nodes == 0
    assert resultado.edges_created == 1


def test_no_mezcla_eventos_de_otro_libro(repo):
    otro_cap = repo.insertar(tablas.CHAPTERS, "id", {"book_id": "otro-libro", "sequence_number": 0, "display_title": "Cap", "chapter_type": "chapter", "content_text": "x", "start_offset": 0, "end_offset": 1})
    otro_personaje = repo.insertar(tablas.CHARACTERS, "id", {"book_id": "otro-libro", "canonical_name": "Ajeno"})
    otro_evento = repo.insertar(tablas.EVENTS, "id", {"book_id": "otro-libro", "chapter_id": otro_cap["id"], "title": "Evento ajeno", "evidence_text": "ev", "importance": 1, "time_relation_type": "desconocido"})
    repo.insertar(tablas.EVENT_PARTICIPANTS, "id", {"event_id": otro_evento["id"], "character_id": otro_personaje["id"], "role": "protagonista"})

    resultado = paso.ejecutar(repo, "libro-1")
    assert resultado.nodes_created == 0
    assert resultado.edges_created == 0
