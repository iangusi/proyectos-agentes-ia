from domain import tablas
from pipeline import paso_15_timeline_generation as paso


def _capitulo(repo, book_id, seq):
    return repo.insertar(tablas.CHAPTERS, "id", {"book_id": book_id, "sequence_number": seq, "display_title": f"Cap {seq}", "chapter_type": "chapter", "content_text": "...", "start_offset": 0, "end_offset": 1})


def _escena(repo, chapter_id, seq):
    return repo.insertar(tablas.SCENES, "id", {"chapter_id": chapter_id, "sequence_number": seq, "content_text": "...", "start_offset": 0, "end_offset": 1, "detection_method": "single_scene", "boundary_confidence": 1.0})


def _evento(repo, book_id, chapter_id, scene_id, titulo, **extra):
    base = {"book_id": book_id, "chapter_id": chapter_id, "scene_id": scene_id, "title": titulo, "evidence_text": "ev", "importance": 1, "time_relation_type": "desconocido"}
    base.update(extra)
    return repo.insertar(tablas.EVENTS, "id", base)


def test_sin_eventos_devuelve_cero(repo):
    resultado = paso.ejecutar(repo, "libro-vacio")
    assert resultado.events_processed == 0


def test_orden_narrativo_sigue_capitulo_y_escena_no_el_orden_de_insercion(repo):
    book_id = "libro-1"
    cap1 = _capitulo(repo, book_id, 0)
    cap2 = _capitulo(repo, book_id, 1)
    esc1 = _escena(repo, cap1["id"], 0)
    esc2 = _escena(repo, cap2["id"], 0)

    # Se insertan a propósito en orden inverso al narrativo.
    evento_b = _evento(repo, book_id, cap2["id"], esc2["id"], "Evento en capítulo 2")
    evento_a = _evento(repo, book_id, cap1["id"], esc1["id"], "Evento en capítulo 1")

    paso.ejecutar(repo, book_id)

    a = repo.obtener_por_id(tablas.EVENTS, "id", evento_a["id"])
    b = repo.obtener_por_id(tablas.EVENTS, "id", evento_b["id"])
    assert a["orden_narrativo"] < b["orden_narrativo"]


def test_eventos_simultaneos_comparten_parallel_group_id(repo):
    book_id = "libro-1"
    cap = _capitulo(repo, book_id, 0)
    esc = _escena(repo, cap["id"], 0)

    evento_a = _evento(repo, book_id, cap["id"], esc["id"], "Llegada a Invernalia")
    evento_b = _evento(repo, book_id, cap["id"], esc["id"], "Batalla en el Muro", time_relation_type="simultaneo", related_event_id=evento_a["id"])
    evento_c = _evento(repo, book_id, cap["id"], esc["id"], "Evento sin relación")

    resultado = paso.ejecutar(repo, book_id)

    a = repo.obtener_por_id(tablas.EVENTS, "id", evento_a["id"])
    b = repo.obtener_por_id(tablas.EVENTS, "id", evento_b["id"])
    c = repo.obtener_por_id(tablas.EVENTS, "id", evento_c["id"])

    assert a["parallel_group_id"] == b["parallel_group_id"]
    assert a["parallel_group_id"] != c["parallel_group_id"]
    assert resultado.parallel_groups == 1


def test_eventos_no_relacionados_reciben_grupos_distintos(repo):
    book_id = "libro-1"
    cap = _capitulo(repo, book_id, 0)
    esc = _escena(repo, cap["id"], 0)
    evento_1 = _evento(repo, book_id, cap["id"], esc["id"], "Uno")
    evento_2 = _evento(repo, book_id, cap["id"], esc["id"], "Dos")

    paso.ejecutar(repo, book_id)

    e1 = repo.obtener_por_id(tablas.EVENTS, "id", evento_1["id"])
    e2 = repo.obtener_por_id(tablas.EVENTS, "id", evento_2["id"])
    assert e1["parallel_group_id"] != e2["parallel_group_id"]
    assert e1["parallel_group_id"]  # nunca queda vacío/None
