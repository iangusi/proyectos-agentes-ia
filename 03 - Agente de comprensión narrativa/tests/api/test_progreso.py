from domain import tablas


def _crear_libro(repo, chapter_count=3):
    return repo.insertar(tablas.BOOKS, "id", {"title": "X", "source_filename": "x.txt", "source_mime_type": "text/plain", "source_file_size": 1, "source_hash": "h", "source_storage_path": "x", "chapter_count": chapter_count})


def test_obtener_progreso_por_defecto_es_cero(client, repo):
    libro = _crear_libro(repo)
    respuesta = client.get(f"/libros/{libro['id']}/progreso")
    assert respuesta.status_code == 200
    assert respuesta.json()["last_read_chapter"] == 0


def test_fijar_progreso_valido(client, repo):
    libro = _crear_libro(repo)
    respuesta = client.put(f"/libros/{libro['id']}/progreso", json={"last_read_chapter": 2})
    assert respuesta.status_code == 200
    assert respuesta.json()["last_read_chapter"] == 2
    assert client.get(f"/libros/{libro['id']}/progreso").json()["last_read_chapter"] == 2


def test_fijar_progreso_fuera_de_rango_devuelve_400(client, repo):
    libro = _crear_libro(repo, chapter_count=3)
    respuesta = client.put(f"/libros/{libro['id']}/progreso", json={"last_read_chapter": 10})
    assert respuesta.status_code == 400
