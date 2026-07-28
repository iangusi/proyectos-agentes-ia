import pytest

from domain import tablas
from services import personajes_service


def _capitulo(repo, book_id, seq):
    return repo.insertar(tablas.CHAPTERS, "id", {"book_id": book_id, "sequence_number": seq, "display_title": f"Cap {seq}", "chapter_type": "chapter", "content_text": "x", "start_offset": 0, "end_offset": 1})


def test_listar_personajes_oculta_los_que_aun_no_han_aparecido(repo):
    book_id = "libro-1"
    cap1 = _capitulo(repo, book_id, 1)
    cap5 = _capitulo(repo, book_id, 5)
    repo.insertar(tablas.CHARACTERS, "id", {"book_id": book_id, "canonical_name": "Elena", "first_appearance_chapter_id": cap1["id"]})
    repo.insertar(tablas.CHARACTERS, "id", {"book_id": book_id, "canonical_name": "Personaje futuro", "first_appearance_chapter_id": cap5["id"]})

    resultado = personajes_service.listar_personajes(repo, book_id, ultimo_capitulo_permitido=2)
    nombres = {p["canonical_name"] for p in resultado}
    assert nombres == {"Elena"}


def test_obtener_ficha_incluye_aliases_relaciones_eventos_y_evolucion(repo):
    book_id = "libro-1"
    cap1 = _capitulo(repo, book_id, 1)
    elena = repo.insertar(tablas.CHARACTERS, "id", {"book_id": book_id, "canonical_name": "Elena Duarte", "description": "hija del farero", "first_appearance_chapter_id": cap1["id"]})
    ismael = repo.insertar(tablas.CHARACTERS, "id", {"book_id": book_id, "canonical_name": "Ismael Roca"})
    repo.insertar(tablas.ENTITY_ALIASES, "id", {"book_id": book_id, "entity_type": "character", "entity_id": elena["id"], "alias": "Elena Duarte", "is_canonical": True})
    repo.insertar(tablas.ENTITY_ALIASES, "id", {"book_id": book_id, "entity_type": "character", "entity_id": elena["id"], "alias": "la joven", "is_canonical": False})
    repo.insertar(tablas.RELATIONSHIPS, "id", {"book_id": book_id, "source_character_id": elena["id"], "target_character_id": ismael["id"], "relationship_type": "conoce", "valid_from_chapter": 1})
    evento = repo.insertar(tablas.EVENTS, "id", {"book_id": book_id, "chapter_id": cap1["id"], "title": "Elena llega al faro", "evidence_text": "ev", "importance": 3, "time_relation_type": "desconocido", "orden_narrativo": 1})
    repo.insertar(tablas.EVENT_PARTICIPANTS, "id", {"event_id": evento["id"], "character_id": elena["id"], "role": "protagonista"})
    repo.insertar(tablas.CHARACTER_PERSONALITY_SNAPSHOTS, "id", {"character_id": elena["id"], "chapter_id": cap1["id"], "summary": "valiente", "traits": [{"trait": "valiente", "evidence_text": "ev"}]})

    ficha = personajes_service.obtener_ficha(repo, book_id, elena["id"], ultimo_capitulo_permitido=1)

    assert ficha["canonical_name"] == "Elena Duarte"
    assert ficha["aliases"] == ["la joven"]
    assert len(ficha["relaciones"]) == 1
    assert ficha["relaciones"][0]["personaje_nombre"] == "Ismael Roca"
    assert len(ficha["eventos_principales"]) == 1
    assert ficha["eventos_principales"][0]["title"] == "Elena llega al faro"
    assert len(ficha["evolucion_personalidad"]) == 1
    assert ficha["evolucion_personalidad"][0]["chapter_number"] == 1


def test_obtener_ficha_de_personaje_aun_no_aparecido_lanza_error(repo):
    book_id = "libro-1"
    cap5 = _capitulo(repo, book_id, 5)
    personaje = repo.insertar(tablas.CHARACTERS, "id", {"book_id": book_id, "canonical_name": "Personaje futuro", "first_appearance_chapter_id": cap5["id"]})
    with pytest.raises(ValueError):
        personajes_service.obtener_ficha(repo, book_id, personaje["id"], ultimo_capitulo_permitido=1)


def test_obtener_ficha_filtra_relacion_futura(repo):
    book_id = "libro-1"
    cap1 = _capitulo(repo, book_id, 1)
    elena = repo.insertar(tablas.CHARACTERS, "id", {"book_id": book_id, "canonical_name": "Elena", "first_appearance_chapter_id": cap1["id"]})
    ismael = repo.insertar(tablas.CHARACTERS, "id", {"book_id": book_id, "canonical_name": "Ismael"})
    repo.insertar(tablas.RELATIONSHIPS, "id", {"book_id": book_id, "source_character_id": elena["id"], "target_character_id": ismael["id"], "relationship_type": "alianza", "valid_from_chapter": 5})

    ficha = personajes_service.obtener_ficha(repo, book_id, elena["id"], ultimo_capitulo_permitido=1)
    assert ficha["relaciones"] == []


def test_obtener_ficha_personaje_de_otro_libro_lanza_error(repo):
    otro = repo.insertar(tablas.CHARACTERS, "id", {"book_id": "otro-libro", "canonical_name": "Ajeno"})
    with pytest.raises(ValueError):
        personajes_service.obtener_ficha(repo, "libro-1", otro["id"], ultimo_capitulo_permitido=5)


def test_description_no_filtra_una_revelacion_de_capitulo_futuro(repo):
    """Regresión de un bug real encontrado en la Fase 9 (verificación en vivo): el chat llegó a
    revelar que un personaje era "hijo del capitán" con el progreso fijado antes de ese capítulo,
    porque antes se leía characters.description directo (mutable, siempre el último valor
    conocido). Ahora description/status_text se reconstruyen desde los snapshots por capítulo."""
    book_id = "libro-1"
    cap1 = _capitulo(repo, book_id, 1)
    cap2 = _capitulo(repo, book_id, 2)
    ismael = repo.insertar(tablas.CHARACTERS, "id", {
        "book_id": book_id, "canonical_name": "Ismael Roca", "first_appearance_chapter_id": cap1["id"],
        "description": "hijo del capitán que abandonó a la tripulación",  # caché "última verdad" — nunca se debe leer directo
    })
    repo.insertar(tablas.CHARACTER_PERSONALITY_SNAPSHOTS, "id", {
        "character_id": ismael["id"], "chapter_id": cap1["id"], "summary": "s1", "traits": [],
        "description": "forastero misterioso que llega en barco",
    })
    repo.insertar(tablas.CHARACTER_PERSONALITY_SNAPSHOTS, "id", {
        "character_id": ismael["id"], "chapter_id": cap2["id"], "summary": "s2", "traits": [],
        "description": "hijo del capitán que abandonó a la tripulación",
    })

    ficha_temprana = personajes_service.obtener_ficha(repo, book_id, ismael["id"], ultimo_capitulo_permitido=1)
    assert ficha_temprana["description"] == "forastero misterioso que llega en barco"
    assert "capitán" not in ficha_temprana["description"]

    ficha_completa = personajes_service.obtener_ficha(repo, book_id, ismael["id"], ultimo_capitulo_permitido=2)
    assert ficha_completa["description"] == "hijo del capitán que abandonó a la tripulación"


def test_dossier_se_reconstruye_hasta_el_capitulo_leido(repo):
    """retrato/motivacion/arco/rol los escribe el paso 14b por capítulo y se leen con el mismo
    forward-scan que description: hasta el cap. 1 debe verse el retrato del cap. 1, no el del 2."""
    book_id = "libro-1"
    cap1 = _capitulo(repo, book_id, 1)
    cap2 = _capitulo(repo, book_id, 2)
    ismael = repo.insertar(tablas.CHARACTERS, "id", {"book_id": book_id, "canonical_name": "Ismael Roca", "first_appearance_chapter_id": cap1["id"]})
    repo.insertar(tablas.CHARACTER_PERSONALITY_SNAPSHOTS, "id", {
        "character_id": ismael["id"], "chapter_id": cap1["id"], "summary": "s1", "traits": [],
        "retrato": "Un forastero del que nadie sabe nada.", "motivacion": "No se explica aún qué busca.",
        "arco": "Acaba de llegar.", "rol": "Catalizador: su llegada altera el pueblo.",
    })
    repo.insertar(tablas.CHARACTER_PERSONALITY_SNAPSHOTS, "id", {
        "character_id": ismael["id"], "chapter_id": cap2["id"], "summary": "s2", "traits": [],
        "retrato": "El hijo del capitán que abandonó a la tripulación.", "motivacion": "Vengar a su padre.",
        "arco": "Revela su origen.", "rol": "Antagonista.",
    })

    temprana = personajes_service.obtener_ficha(repo, book_id, ismael["id"], ultimo_capitulo_permitido=1)
    assert temprana["retrato"] == "Un forastero del que nadie sabe nada."
    assert "capitán" not in temprana["retrato"]
    assert temprana["rol"].startswith("Catalizador")

    completa = personajes_service.obtener_ficha(repo, book_id, ismael["id"], ultimo_capitulo_permitido=2)
    assert completa["retrato"] == "El hijo del capitán que abandonó a la tripulación."
    assert completa["motivacion"] == "Vengar a su padre."


def test_explicacion_de_relacion_no_filtra_una_revelacion_de_capitulo_futuro(repo):
    """Hermano de test_description_no_filtra_una_revelacion_de_capitulo_futuro, para el mismo bug
    en relationships.description: esa columna es una caché que el pipeline sobreescribe con lo
    último aprendido, así que una relación nacida en el cap. 1 cuya descripción se reescribe en el
    cap. 4 filtraría el cap. 4 a un lector que va por el 2. La fuente segura es el forward-scan de
    relationship_snapshots."""
    book_id = "libro-1"
    cap1 = _capitulo(repo, book_id, 1)
    cap4 = _capitulo(repo, book_id, 4)
    elena = repo.insertar(tablas.CHARACTERS, "id", {"book_id": book_id, "canonical_name": "Elena", "first_appearance_chapter_id": cap1["id"]})
    ismael = repo.insertar(tablas.CHARACTERS, "id", {"book_id": book_id, "canonical_name": "Ismael"})
    relacion = repo.insertar(tablas.RELATIONSHIPS, "id", {
        "book_id": book_id, "source_character_id": elena["id"], "target_character_id": ismael["id"],
        "relationship_type": "conoce", "valid_from_chapter": 1,
        "description": "Ismael es su hermanastro",  # caché "última verdad" — nunca se lee directo
    })
    repo.insertar(tablas.RELATIONSHIP_SNAPSHOTS, "id", {
        "relationship_id": relacion["id"], "chapter_id": cap1["id"],
        "explicacion": "Se conocen del muelle; Elena solo sabe que llegó en barco.",
    })
    repo.insertar(tablas.RELATIONSHIP_SNAPSHOTS, "id", {
        "relationship_id": relacion["id"], "chapter_id": cap4["id"],
        "explicacion": "Ismael es su hermanastro, algo que ella descubre en este capítulo.",
    })

    temprana = personajes_service.obtener_ficha(repo, book_id, elena["id"], ultimo_capitulo_permitido=2)
    assert temprana["relaciones"][0]["descripcion"] == "Se conocen del muelle; Elena solo sabe que llegó en barco."
    assert "hermanastro" not in temprana["relaciones"][0]["descripcion"]

    completa = personajes_service.obtener_ficha(repo, book_id, elena["id"], ultimo_capitulo_permitido=4)
    assert "hermanastro" in completa["relaciones"][0]["descripcion"]


def test_obtener_cronologia_ordena_y_filtra_spoilers(repo):
    book_id = "libro-1"
    cap1 = _capitulo(repo, book_id, 1)
    cap2 = _capitulo(repo, book_id, 2)
    cap3 = _capitulo(repo, book_id, 3)
    personaje = repo.insertar(tablas.CHARACTERS, "id", {"book_id": book_id, "canonical_name": "Elena"})
    lugar = repo.insertar(tablas.LOCATIONS, "id", {"book_id": book_id, "canonical_name": "Isla Gaviota"})

    evento_2 = repo.insertar(tablas.EVENTS, "id", {"book_id": book_id, "chapter_id": cap2["id"], "title": "Segundo evento", "evidence_text": "ev", "importance": 1, "time_relation_type": "desconocido", "orden_narrativo": 2, "location_id": lugar["id"]})
    evento_1 = repo.insertar(tablas.EVENTS, "id", {"book_id": book_id, "chapter_id": cap1["id"], "title": "Primer evento", "evidence_text": "ev", "importance": 1, "time_relation_type": "desconocido", "orden_narrativo": 1})
    evento_spoiler = repo.insertar(tablas.EVENTS, "id", {"book_id": book_id, "chapter_id": cap3["id"], "title": "Evento futuro", "evidence_text": "ev", "importance": 1, "time_relation_type": "desconocido", "orden_narrativo": 3})

    repo.insertar(tablas.EVENT_PARTICIPANTS, "id", {"event_id": evento_1["id"], "character_id": personaje["id"], "role": "protagonista"})
    repo.insertar(tablas.EVENT_PARTICIPANTS, "id", {"event_id": evento_2["id"], "character_id": personaje["id"], "role": "testigo"})
    repo.insertar(tablas.EVENT_PARTICIPANTS, "id", {"event_id": evento_spoiler["id"], "character_id": personaje["id"], "role": "protagonista"})

    cronologia = personajes_service.obtener_cronologia(repo, book_id, personaje["id"], ultimo_capitulo_permitido=2)

    assert [e["event"] for e in cronologia["timeline"]] == ["Primer evento", "Segundo evento"]
    assert cronologia["timeline"][1]["location"] == "Isla Gaviota"
    assert cronologia["timeline"][1]["role"] == "testigo"


def test_cronologia_expone_el_relato_del_evento(repo):
    """El título solo no explica nada a quien no ha leído el libro: la cronología debe llevar
    también el relato que ya guarda la tabla events."""
    book_id = "libro-1"
    cap1 = _capitulo(repo, book_id, 1)
    personaje = repo.insertar(tablas.CHARACTERS, "id", {"book_id": book_id, "canonical_name": "Elena"})
    evento = repo.insertar(tablas.EVENTS, "id", {
        "book_id": book_id, "chapter_id": cap1["id"], "title": "Elena llega al faro",
        "description": (
            "El barco no respondió a las señales, así que Elena sube los ciento veinte escalones "
            "del faro, encuentra la lámpara apagada y decide pasar allí la noche."
        ),
        "evidence_text": "ev", "importance": 4, "time_relation_type": "desconocido", "orden_narrativo": 1,
    })
    repo.insertar(tablas.EVENT_PARTICIPANTS, "id", {"event_id": evento["id"], "character_id": personaje["id"], "role": "protagonista"})

    entrada = personajes_service.obtener_cronologia(repo, book_id, personaje["id"], ultimo_capitulo_permitido=1)["timeline"][0]
    assert entrada["relato"].startswith("El barco no respondió")
    assert "decide pasar allí la noche" in entrada["relato"]
    assert entrada["importance"] == 4
