from domain import tablas
from services import timeline_service


def _capitulo(repo, book_id, seq):
    return repo.insertar(tablas.CHAPTERS, "id", {"book_id": book_id, "sequence_number": seq, "display_title": f"Cap {seq}", "chapter_type": "chapter", "content_text": "x", "start_offset": 0, "end_offset": 1})


def _evento(repo, book_id, chapter_id, titulo, orden_narrativo, **extra):
    base = {"book_id": book_id, "chapter_id": chapter_id, "title": titulo, "evidence_text": "ev", "importance": 1, "time_relation_type": "desconocido", "orden_narrativo": orden_narrativo}
    base.update(extra)
    return repo.insertar(tablas.EVENTS, "id", base)


def test_filtra_eventos_por_progreso_del_lector(repo):
    book_id = "libro-1"
    cap1 = _capitulo(repo, book_id, 1)
    cap2 = _capitulo(repo, book_id, 2)
    cap3 = _capitulo(repo, book_id, 3)
    _evento(repo, book_id, cap1["id"], "Evento cap 1", 1)
    _evento(repo, book_id, cap2["id"], "Evento cap 2", 2)
    _evento(repo, book_id, cap3["id"], "Evento cap 3 (spoiler)", 3)

    resultado = timeline_service.obtener_linea_global(repo, book_id, ultimo_capitulo_permitido=2)

    titulos = {e["title"] for lane in resultado["lanes"] for e in lane["events"]}
    assert titulos == {"Evento cap 1", "Evento cap 2"}
    assert "Evento cap 3 (spoiler)" not in titulos


def test_agrupa_eventos_por_lugar(repo):
    book_id = "libro-1"
    cap = _capitulo(repo, book_id, 1)
    lugar_a = repo.insertar(tablas.LOCATIONS, "id", {"book_id": book_id, "canonical_name": "Punta Salina"})
    lugar_b = repo.insertar(tablas.LOCATIONS, "id", {"book_id": book_id, "canonical_name": "Isla Gaviota"})
    _evento(repo, book_id, cap["id"], "En el pueblo", 1, location_id=lugar_a["id"])
    _evento(repo, book_id, cap["id"], "En el faro", 2, location_id=lugar_b["id"])

    resultado = timeline_service.obtener_linea_global(repo, book_id, ultimo_capitulo_permitido=1)

    assert len(resultado["lanes"]) == 2
    nombres_lane = {lane["location_name"] for lane in resultado["lanes"]}
    assert nombres_lane == {"Punta Salina", "Isla Gaviota"}


def test_incluye_personajes_participantes(repo):
    book_id = "libro-1"
    cap = _capitulo(repo, book_id, 1)
    personaje = repo.insertar(tablas.CHARACTERS, "id", {"book_id": book_id, "canonical_name": "Elena Duarte"})
    evento = _evento(repo, book_id, cap["id"], "Elena llega", 1)
    repo.insertar(tablas.EVENT_PARTICIPANTS, "id", {"event_id": evento["id"], "character_id": personaje["id"], "role": "protagonista"})

    resultado = timeline_service.obtener_linea_global(repo, book_id, ultimo_capitulo_permitido=1)
    evento_resultado = resultado["lanes"][0]["events"][0]
    assert evento_resultado["characters"] == ["Elena Duarte"]


def test_parallel_with_solo_si_ambos_son_visibles(repo):
    book_id = "libro-1"
    cap1 = _capitulo(repo, book_id, 1)
    cap5 = _capitulo(repo, book_id, 5)
    grupo = "grupo-1"
    evento_a = _evento(repo, book_id, cap1["id"], "A", 1, parallel_group_id=grupo)
    evento_b = _evento(repo, book_id, cap1["id"], "B", 2, parallel_group_id=grupo)
    # C está en el mismo grupo pero en un capítulo aún no leído -> no debe filtrarse su existencia
    _evento(repo, book_id, cap5["id"], "C spoiler", 3, parallel_group_id=grupo)

    resultado = timeline_service.obtener_linea_global(repo, book_id, ultimo_capitulo_permitido=1)
    eventos_por_titulo = {e["title"]: e for lane in resultado["lanes"] for e in lane["events"]}

    assert set(eventos_por_titulo.keys()) == {"A", "B"}
    assert eventos_por_titulo["A"]["parallel_with"] == [evento_b["id"]]
    assert eventos_por_titulo["B"]["parallel_with"] == [evento_a["id"]]


def test_orden_narrativo_ordena_eventos_dentro_de_cada_lane(repo):
    book_id = "libro-1"
    cap = _capitulo(repo, book_id, 1)
    _evento(repo, book_id, cap["id"], "Segundo", 2)
    _evento(repo, book_id, cap["id"], "Primero", 1)

    resultado = timeline_service.obtener_linea_global(repo, book_id, ultimo_capitulo_permitido=1)
    titulos = [e["title"] for e in resultado["lanes"][0]["events"]]
    assert titulos == ["Primero", "Segundo"]


def test_el_evento_lleva_su_relato_y_los_participantes_con_rol(repo):
    """La línea de tiempo antes devolvía solo el título, así que el relato que el paso 13 sí
    extrae nunca llegaba a la pantalla."""
    book_id = "libro-1"
    cap = _capitulo(repo, book_id, 1)
    lugar = repo.insertar(tablas.LOCATIONS, "id", {"book_id": book_id, "canonical_name": "Punta Salina"})
    elena = repo.insertar(tablas.CHARACTERS, "id", {"book_id": book_id, "canonical_name": "Elena Duarte"})
    evento = _evento(
        repo, book_id, cap["id"], "Elena llega al faro", 1, location_id=lugar["id"],
        description=(
            "El barco no respondió a las señales, así que Elena sube los ciento veinte escalones "
            "del faro, encuentra la lámpara apagada y decide pasar allí la noche."
        ),
    )
    repo.insertar(tablas.EVENT_PARTICIPANTS, "id", {"event_id": evento["id"], "character_id": elena["id"], "role": "protagonista"})

    salida = timeline_service.obtener_linea_global(repo, book_id, ultimo_capitulo_permitido=1)["lanes"][0]["events"][0]

    assert salida["relato"].startswith("El barco no respondió")
    assert "decide pasar allí la noche" in salida["relato"]
    # La causa y la consecuencia van dentro del relato, no en campos aparte.
    assert "immediate_cause" not in salida
    assert "consequence" not in salida
    assert salida["location_name"] == "Punta Salina"
    assert salida["chapter_title"] == "Cap 1"
    assert salida["participantes"] == [{"personaje_id": elena["id"], "nombre": "Elena Duarte", "rol": "protagonista"}]
