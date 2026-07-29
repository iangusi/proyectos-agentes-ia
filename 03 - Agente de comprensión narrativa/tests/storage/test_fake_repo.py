"""Contrato completo de RepositorioBase contra FakeRepositorio."""
from domain import tablas


def test_insertar_autogenera_id_uuid(repo):
    fila = repo.insertar(tablas.BOOKS, "id", {"title": "El Faro de Dos Mareas"})
    assert fila["id"]
    assert len(fila["id"]) == 36  # forma de un UUID


def test_insertar_respeta_id_explicito(repo):
    fila = repo.insertar(tablas.BOOKS, "id", {"id": "id-fijo-1", "title": "X"})
    assert fila["id"] == "id-fijo-1"


def test_listar_sin_filtros_devuelve_todas(repo):
    repo.insertar(tablas.CHARACTERS, "id", {"canonical_name": "Elena"})
    repo.insertar(tablas.CHARACTERS, "id", {"canonical_name": "Mateo"})
    assert len(repo.listar(tablas.CHARACTERS)) == 2


def test_listar_filtros_es_and_exacto(repo):
    repo.insertar(tablas.EVENTS, "id", {"book_id": "b1", "chapter_id": "c1", "title": "A"})
    repo.insertar(tablas.EVENTS, "id", {"book_id": "b1", "chapter_id": "c2", "title": "B"})
    repo.insertar(tablas.EVENTS, "id", {"book_id": "b2", "chapter_id": "c1", "title": "C"})
    resultado = repo.listar(tablas.EVENTS, book_id="b1", chapter_id="c1")
    assert len(resultado) == 1
    assert resultado[0]["title"] == "A"


def test_listar_ignora_filtros_none(repo):
    repo.insertar(tablas.CHARACTERS, "id", {"canonical_name": "Elena", "description": None})
    resultado = repo.listar(tablas.CHARACTERS, canonical_name="Elena", description=None)
    assert len(resultado) == 1


def test_obtener_por_id_existente_y_ausente(repo):
    fila = repo.insertar(tablas.CHARACTERS, "id", {"canonical_name": "Elena"})
    encontrada = repo.obtener_por_id(tablas.CHARACTERS, "id", fila["id"])
    assert encontrada["canonical_name"] == "Elena"
    assert repo.obtener_por_id(tablas.CHARACTERS, "id", "no-existe") is None


def test_actualizar_none_no_toca_el_campo(repo):
    fila = repo.insertar(tablas.CHARACTERS, "id", {"canonical_name": "Elena", "description": "hija del farero"})
    actualizada = repo.actualizar(tablas.CHARACTERS, "id", fila["id"], {"description": None, "status_text": "viva"})
    assert actualizada["description"] == "hija del farero"
    assert actualizada["status_text"] == "viva"


def test_actualizar_cadena_vacia_limpia_explicitamente(repo):
    fila = repo.insertar(tablas.CHARACTERS, "id", {"canonical_name": "Elena", "description": "hija del farero"})
    actualizada = repo.actualizar(tablas.CHARACTERS, "id", fila["id"], {"description": ""})
    assert actualizada["description"] == ""


def test_actualizar_id_inexistente_devuelve_none(repo):
    assert repo.actualizar(tablas.CHARACTERS, "id", "no-existe", {"description": "x"}) is None


def test_reset_limpia_todas_las_tablas(repo):
    repo.insertar(tablas.CHARACTERS, "id", {"canonical_name": "Elena"})
    repo.reset()
    assert repo.listar(tablas.CHARACTERS) == []


def test_eliminar_por_filtro_borra_solo_lo_que_coincide(repo):
    repo.insertar(tablas.CHARACTERS, "id", {"canonical_name": "Elena", "book_id": "b1"})
    repo.insertar(tablas.CHARACTERS, "id", {"canonical_name": "Mateo", "book_id": "b2"})

    borrados = repo.eliminar_por_filtro(tablas.CHARACTERS, book_id="b1")

    assert borrados == 1
    restantes = repo.listar(tablas.CHARACTERS)
    assert len(restantes) == 1
    assert restantes[0]["canonical_name"] == "Mateo"


def test_eliminar_por_filtro_con_lista_es_in(repo):
    repo.insertar(tablas.SCENES, "id", {"id": "s1", "chapter_id": "c1"})
    repo.insertar(tablas.SCENES, "id", {"id": "s2", "chapter_id": "c2"})
    repo.insertar(tablas.SCENES, "id", {"id": "s3", "chapter_id": "c3"})

    borrados = repo.eliminar_por_filtro(tablas.SCENES, chapter_id=["c1", "c2"])

    assert borrados == 2
    restantes = repo.listar(tablas.SCENES)
    assert len(restantes) == 1
    assert restantes[0]["chapter_id"] == "c3"
