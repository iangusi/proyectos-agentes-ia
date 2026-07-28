import pytest

import config
from domain import tablas
from services import libros_service


def test_registrar_libro_nuevo_crea_fila_y_copia_archivo(tmp_path, monkeypatch, repo):
    monkeypatch.setattr(config, "LIBROS_SUBIDOS_DIR", tmp_path)
    origen = tmp_path / "origen" / "faro.txt"
    origen.parent.mkdir()
    origen.write_text("Elena caminaba por la playa. " * 20, encoding="utf-8")

    resultado = libros_service.registrar_libro_nuevo(repo, origen, "faro.txt", {"title": "El Faro de Dos Mareas"})

    assert resultado["book"]["title"] == "El Faro de Dos Mareas"
    assert resultado["book"]["processing_status"] == "upload"
    assert resultado["ruta_archivo"].exists()
    assert repo.listar(tablas.BOOKS)


def test_registrar_libro_invalido_lanza_error_sin_crear_fila(tmp_path, monkeypatch, repo):
    monkeypatch.setattr(config, "LIBROS_SUBIDOS_DIR", tmp_path)
    origen = tmp_path / "corto.txt"
    origen.write_text("hola", encoding="utf-8")

    with pytest.raises(libros_service.ErrorLibroInvalido):
        libros_service.registrar_libro_nuevo(repo, origen, "corto.txt", {"title": "X"})

    assert repo.listar(tablas.BOOKS) == []


def test_registrar_libro_duplicado_lanza_error_referenciando_el_existente(tmp_path, monkeypatch, repo):
    monkeypatch.setattr(config, "LIBROS_SUBIDOS_DIR", tmp_path)
    origen = tmp_path / "faro.txt"
    origen.write_text("Elena caminaba por la playa. " * 20, encoding="utf-8")

    primero = libros_service.registrar_libro_nuevo(repo, origen, "faro.txt", {"title": "El Faro"})

    with pytest.raises(libros_service.ErrorLibroDuplicado) as exc_info:
        libros_service.registrar_libro_nuevo(repo, origen, "faro.txt", {"title": "El Faro otra vez"})

    assert exc_info.value.book_id == primero["book"]["id"]
    assert len(repo.listar(tablas.BOOKS)) == 1


def test_listar_y_obtener_libro(tmp_path, monkeypatch, repo):
    monkeypatch.setattr(config, "LIBROS_SUBIDOS_DIR", tmp_path)
    origen = tmp_path / "faro.txt"
    origen.write_text("Elena caminaba por la playa. " * 20, encoding="utf-8")
    resultado = libros_service.registrar_libro_nuevo(repo, origen, "faro.txt", {"title": "El Faro"})

    assert len(libros_service.listar_libros(repo)) == 1
    assert libros_service.obtener_libro(repo, resultado["book"]["id"])["title"] == "El Faro"
    assert libros_service.obtener_libro(repo, "no-existe") is None
