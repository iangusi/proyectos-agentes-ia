from domain import tablas
from services import grafo_service


def _capitulo(repo, book_id, seq):
    return repo.insertar(tablas.CHAPTERS, "id", {"book_id": book_id, "sequence_number": seq, "display_title": f"Cap {seq}", "chapter_type": "chapter", "content_text": "x", "start_offset": 0, "end_offset": 1})


def test_grafo_incluye_personajes_lugares_y_eventos_visibles(repo):
    book_id = "libro-1"
    cap1 = _capitulo(repo, book_id, 1)
    elena = repo.insertar(tablas.CHARACTERS, "id", {"book_id": book_id, "canonical_name": "Elena", "first_appearance_chapter_id": cap1["id"]})
    repo.insertar(tablas.LOCATIONS, "id", {"book_id": book_id, "canonical_name": "Isla Gaviota"})
    repo.insertar(tablas.EVENTS, "id", {"book_id": book_id, "chapter_id": cap1["id"], "title": "Evento 1", "evidence_text": "ev", "importance": 1, "time_relation_type": "desconocido"})

    grafo = grafo_service.obtener_grafo(repo, book_id, ultimo_capitulo_permitido=1)
    tipos = {n["type"] for n in grafo["nodes"]}
    assert tipos == {"character", "location", "event"}


def test_grafo_oculta_personajes_y_eventos_futuros(repo):
    book_id = "libro-1"
    cap1 = _capitulo(repo, book_id, 1)
    cap5 = _capitulo(repo, book_id, 5)
    repo.insertar(tablas.CHARACTERS, "id", {"book_id": book_id, "canonical_name": "Elena", "first_appearance_chapter_id": cap1["id"]})
    repo.insertar(tablas.CHARACTERS, "id", {"book_id": book_id, "canonical_name": "Futuro", "first_appearance_chapter_id": cap5["id"]})
    repo.insertar(tablas.EVENTS, "id", {"book_id": book_id, "chapter_id": cap5["id"], "title": "Evento futuro", "evidence_text": "ev", "importance": 1, "time_relation_type": "desconocido"})

    grafo = grafo_service.obtener_grafo(repo, book_id, ultimo_capitulo_permitido=1)
    etiquetas = {n["label"] for n in grafo["nodes"]}
    assert "Futuro" not in etiquetas
    assert "Evento futuro" not in etiquetas


def test_grafo_arista_de_relacion_entre_personajes_visibles(repo):
    book_id = "libro-1"
    cap1 = _capitulo(repo, book_id, 1)
    elena = repo.insertar(tablas.CHARACTERS, "id", {"book_id": book_id, "canonical_name": "Elena", "first_appearance_chapter_id": cap1["id"]})
    ismael = repo.insertar(tablas.CHARACTERS, "id", {"book_id": book_id, "canonical_name": "Ismael", "first_appearance_chapter_id": cap1["id"]})
    repo.insertar(tablas.RELATIONSHIPS, "id", {"book_id": book_id, "source_character_id": elena["id"], "target_character_id": ismael["id"], "relationship_type": "conoce", "valid_from_chapter": 1})

    grafo = grafo_service.obtener_grafo(repo, book_id, ultimo_capitulo_permitido=1)
    assert len(grafo["edges"]) == 1
    assert grafo["edges"][0]["relation"] == "conoce"


def test_grafo_no_conecta_relacion_con_personaje_futuro(repo):
    book_id = "libro-1"
    cap1 = _capitulo(repo, book_id, 1)
    cap5 = _capitulo(repo, book_id, 5)
    elena = repo.insertar(tablas.CHARACTERS, "id", {"book_id": book_id, "canonical_name": "Elena", "first_appearance_chapter_id": cap1["id"]})
    futuro = repo.insertar(tablas.CHARACTERS, "id", {"book_id": book_id, "canonical_name": "Futuro", "first_appearance_chapter_id": cap5["id"]})
    repo.insertar(tablas.RELATIONSHIPS, "id", {"book_id": book_id, "source_character_id": elena["id"], "target_character_id": futuro["id"], "relationship_type": "alianza", "valid_from_chapter": 1})

    grafo = grafo_service.obtener_grafo(repo, book_id, ultimo_capitulo_permitido=1)
    assert grafo["edges"] == []


def test_grafo_arista_de_participacion_en_evento(repo):
    book_id = "libro-1"
    cap1 = _capitulo(repo, book_id, 1)
    elena = repo.insertar(tablas.CHARACTERS, "id", {"book_id": book_id, "canonical_name": "Elena", "first_appearance_chapter_id": cap1["id"]})
    evento = repo.insertar(tablas.EVENTS, "id", {"book_id": book_id, "chapter_id": cap1["id"], "title": "Evento 1", "evidence_text": "ev", "importance": 1, "time_relation_type": "desconocido"})
    repo.insertar(tablas.EVENT_PARTICIPANTS, "id", {"event_id": evento["id"], "character_id": elena["id"], "role": "protagonista"})

    grafo = grafo_service.obtener_grafo(repo, book_id, ultimo_capitulo_permitido=1)
    aristas_participacion = [e for e in grafo["edges"] if e["relation"] == "protagonista"]
    assert len(aristas_participacion) == 1
    assert aristas_participacion[0]["source"] == elena["id"]
    assert aristas_participacion[0]["target"] == evento["id"]


def test_grafo_arista_de_evento_con_su_lugar(repo):
    book_id = "libro-1"
    cap1 = _capitulo(repo, book_id, 1)
    lugar = repo.insertar(tablas.LOCATIONS, "id", {"book_id": book_id, "canonical_name": "Isla Gaviota"})
    evento = repo.insertar(tablas.EVENTS, "id", {"book_id": book_id, "chapter_id": cap1["id"], "location_id": lugar["id"], "title": "Evento 1", "evidence_text": "ev", "importance": 1, "time_relation_type": "desconocido"})

    grafo = grafo_service.obtener_grafo(repo, book_id, ultimo_capitulo_permitido=1)
    aristas_lugar = [e for e in grafo["edges"] if e["relation"] == "sucede_en"]
    assert len(aristas_lugar) == 1
    assert aristas_lugar[0]["source"] == lugar["id"]
    assert aristas_lugar[0]["target"] == evento["id"]


def test_grafo_no_conecta_lugar_de_evento_futuro(repo):
    book_id = "libro-1"
    cap1 = _capitulo(repo, book_id, 1)
    cap5 = _capitulo(repo, book_id, 5)
    lugar = repo.insertar(tablas.LOCATIONS, "id", {"book_id": book_id, "canonical_name": "Isla Gaviota"})
    repo.insertar(tablas.EVENTS, "id", {"book_id": book_id, "chapter_id": cap5["id"], "location_id": lugar["id"], "title": "Evento futuro", "evidence_text": "ev", "importance": 1, "time_relation_type": "desconocido"})

    grafo = grafo_service.obtener_grafo(repo, book_id, ultimo_capitulo_permitido=1)
    assert [e for e in grafo["edges"] if e["relation"] == "sucede_en"] == []
