import pytest

from domain import tablas
from services import progreso_service


def _crear_libro(repo, chapter_count=3):
    return repo.insertar(tablas.BOOKS, "id", {"title": "X", "source_filename": "x.txt", "source_mime_type": "text/plain", "source_file_size": 1, "source_hash": "h", "source_storage_path": "x", "chapter_count": chapter_count})


def test_progreso_por_defecto_es_cero(repo):
    libro = _crear_libro(repo)
    assert progreso_service.obtener_ultimo_capitulo_permitido(repo, libro["id"]) == 0


def test_fijar_progreso_crea_fila_la_primera_vez(repo):
    libro = _crear_libro(repo)
    progreso_service.fijar_progreso(repo, libro["id"], 2)
    assert progreso_service.obtener_ultimo_capitulo_permitido(repo, libro["id"]) == 2
    assert len(repo.listar(tablas.READER_PROGRESS, book_id=libro["id"])) == 1


def test_fijar_progreso_actualiza_sin_duplicar(repo):
    libro = _crear_libro(repo)
    progreso_service.fijar_progreso(repo, libro["id"], 1)
    progreso_service.fijar_progreso(repo, libro["id"], 2)
    assert progreso_service.obtener_ultimo_capitulo_permitido(repo, libro["id"]) == 2
    assert len(repo.listar(tablas.READER_PROGRESS, book_id=libro["id"])) == 1


def test_fijar_progreso_fuera_de_rango_lanza_error(repo):
    libro = _crear_libro(repo, chapter_count=3)
    with pytest.raises(ValueError):
        progreso_service.fijar_progreso(repo, libro["id"], 4)
    with pytest.raises(ValueError):
        progreso_service.fijar_progreso(repo, libro["id"], -1)


def test_fijar_progreso_libro_inexistente_lanza_error(repo):
    with pytest.raises(ValueError):
        progreso_service.fijar_progreso(repo, "no-existe", 1)


def test_filtrar_por_capitulo_incluye_igualdad_y_excluye_mayor():
    registros = [{"chapter_number": 1}, {"chapter_number": 2}, {"chapter_number": 3}]
    resultado = progreso_service.filtrar_por_capitulo(registros, "chapter_number", 2)
    assert [r["chapter_number"] for r in resultado] == [1, 2]


def test_filtrar_por_capitulo_excluye_registros_sin_el_campo():
    registros = [{"chapter_number": 1}, {"chapter_number": None}, {}]
    resultado = progreso_service.filtrar_por_capitulo(registros, "chapter_number", 5)
    assert resultado == [{"chapter_number": 1}]


def test_construir_filtro_vectorial_forma_correcta():
    filtro = progreso_service.construir_filtro_vectorial("libro-1", 3, character_name="Elena")
    assert filtro.book_id == "libro-1"
    assert filtro.chapter_number_max == 3
    assert filtro.character_name == "Elena"
