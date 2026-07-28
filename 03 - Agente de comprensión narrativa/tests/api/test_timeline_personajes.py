from domain import tablas


def _preparar(repo):
    book_id = "libro-1"
    repo.insertar(tablas.BOOKS, "id", {"id": book_id, "title": "X", "source_filename": "x.txt", "source_mime_type": "text/plain", "source_file_size": 1, "source_hash": "h", "source_storage_path": "x", "chapter_count": 2})
    cap1 = repo.insertar(tablas.CHAPTERS, "id", {"book_id": book_id, "sequence_number": 1, "display_title": "Cap 1", "chapter_type": "chapter", "content_text": "x", "start_offset": 0, "end_offset": 1})
    personaje = repo.insertar(tablas.CHARACTERS, "id", {"book_id": book_id, "canonical_name": "Elena Duarte", "first_appearance_chapter_id": cap1["id"]})
    evento = repo.insertar(tablas.EVENTS, "id", {"book_id": book_id, "chapter_id": cap1["id"], "title": "Elena llega", "evidence_text": "ev", "importance": 3, "time_relation_type": "desconocido", "orden_narrativo": 1})
    repo.insertar(tablas.EVENT_PARTICIPANTS, "id", {"event_id": evento["id"], "character_id": personaje["id"], "role": "protagonista"})
    return book_id, personaje


def test_linea_tiempo_devuelve_lanes(client, repo):
    book_id, _ = _preparar(repo)
    client.put(f"/libros/{book_id}/progreso", json={"last_read_chapter": 1})
    respuesta = client.get(f"/libros/{book_id}/linea-tiempo", params={"orden": "narrativo"})
    assert respuesta.status_code == 200
    cuerpo = respuesta.json()
    assert cuerpo["book_id"] == book_id
    assert len(cuerpo["lanes"]) >= 1


def test_listar_personajes(client, repo):
    book_id, personaje = _preparar(repo)
    client.put(f"/libros/{book_id}/progreso", json={"last_read_chapter": 1})
    respuesta = client.get(f"/libros/{book_id}/personajes")
    assert respuesta.status_code == 200
    nombres = {p["canonical_name"] for p in respuesta.json()}
    assert "Elena Duarte" in nombres


def test_obtener_ficha_de_personaje(client, repo):
    book_id, personaje = _preparar(repo)
    client.put(f"/libros/{book_id}/progreso", json={"last_read_chapter": 1})
    respuesta = client.get(f"/libros/{book_id}/personajes/{personaje['id']}")
    assert respuesta.status_code == 200
    assert respuesta.json()["canonical_name"] == "Elena Duarte"


def test_obtener_ficha_de_personaje_inexistente_404(client, repo):
    book_id, _ = _preparar(repo)
    respuesta = client.get(f"/libros/{book_id}/personajes/no-existe")
    assert respuesta.status_code == 404


def test_obtener_ficha_de_personaje_aun_no_aparecido_404(client, repo):
    book_id, personaje = _preparar(repo)
    # progreso por defecto es 0, y el personaje aparece por primera vez en el capítulo 1
    respuesta = client.get(f"/libros/{book_id}/personajes/{personaje['id']}")
    assert respuesta.status_code == 404


def test_obtener_cronologia_de_personaje(client, repo):
    book_id, personaje = _preparar(repo)
    respuesta = client.get(f"/libros/{book_id}/personajes/{personaje['id']}/cronologia")
    assert respuesta.status_code == 200
    assert respuesta.json()["character_id"] == personaje["id"]


def test_obtener_grafo(client, repo):
    book_id, _ = _preparar(repo)
    respuesta = client.get(f"/libros/{book_id}/grafo")
    assert respuesta.status_code == 200
    assert "nodes" in respuesta.json()
    assert "edges" in respuesta.json()


def test_resumenes_de_capitulo_respetan_el_progreso(client, repo):
    book_id, _ = _preparar(repo)
    cap2 = repo.insertar(tablas.CHAPTERS, "id", {"book_id": book_id, "sequence_number": 2, "display_title": "Cap 2", "chapter_type": "chapter", "content_text": "x", "start_offset": 1, "end_offset": 2})
    cap1 = repo.listar(tablas.CHAPTERS, book_id=book_id, sequence_number=1)[0]
    for capitulo, texto in ((cap1, "Elena llega al faro."), (cap2, "SE REVELA EL ASESINO")):
        repo.insertar(tablas.CHAPTER_SUMMARIES, "id", {
            "book_id": book_id, "chapter_id": capitulo["id"], "resumen_extenso": texto,
            "que_cambio": "c", "por_que_importa": "i", "preguntas_abiertas": [], "conceptos_clave": [],
        })

    client.put(f"/libros/{book_id}/progreso", json={"last_read_chapter": 1})
    respuesta = client.get(f"/libros/{book_id}/linea-tiempo/capitulos")

    assert respuesta.status_code == 200
    resumenes = respuesta.json()["capitulos"]
    assert [c["resumen_extenso"] for c in resumenes] == ["Elena llega al faro."]


def test_un_fallo_de_supabase_en_la_ficha_no_se_disfraza_de_404(client, repo, monkeypatch):
    """Regresión del bug que dejó todas las fichas inaccesibles durante una ronda entera.

    `relationship_snapshots` no existía todavía en Supabase, así que el repositorio lanzaba
    ErrorSupabase y el endpoint respondía 503 — pero el frontend lo mostraba como "este personaje
    aún no ha aparecido con tu progreso", indistinguible del filtro de spoilers funcionando bien.
    Solo un 404 puede significar "no visible todavía"; una avería tiene que verse como avería, y
    este test fija esa frontera del lado del servidor.
    """
    from integrations.errores import ErrorSupabase
    from services import personajes_service

    book_id, personaje = _preparar(repo)
    client.put(f"/libros/{book_id}/progreso", json={"last_read_chapter": 1})

    def _falla(*args, **kwargs):
        raise ErrorSupabase("Could not find the table 'public.relationship_snapshots'")

    monkeypatch.setattr(personajes_service, "obtener_ficha", _falla)

    respuesta = client.get(f"/libros/{book_id}/personajes/{personaje['id']}")
    assert respuesta.status_code == 503
    assert respuesta.status_code != 404
