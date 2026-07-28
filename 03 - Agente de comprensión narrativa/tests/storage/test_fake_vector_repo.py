"""Contrato de VectorRepositorioBase contra FakeVectorRepositorio."""
from storage.vector_base_repo import FiltroBusquedaVectorial, PuntoVectorial


def _punto(chunk_id, vector, **payload_extra):
    payload = {"book_id": "libro-1", "chapter_number": 1, **payload_extra}
    return PuntoVectorial(chunk_id=chunk_id, vector=vector, payload=payload)


def test_buscar_similares_ordena_por_score_descendente(vector_repo):
    vector_repo.upsert_chunks([
        _punto("c1", [1.0, 0.0]),
        _punto("c2", [0.0, 1.0]),
        _punto("c3", [0.9, 0.1]),
    ])
    resultados = vector_repo.buscar_similares([1.0, 0.0], FiltroBusquedaVectorial(book_id="libro-1", chapter_number_max=5))
    assert [r.chunk_id for r in resultados] == ["c1", "c3", "c2"]


def test_buscar_similares_filtra_por_book_id(vector_repo):
    vector_repo.upsert_chunks([
        _punto("c1", [1.0, 0.0], book_id="libro-1"),
        _punto("c2", [1.0, 0.0], book_id="libro-2"),
    ])
    resultados = vector_repo.buscar_similares([1.0, 0.0], FiltroBusquedaVectorial(book_id="libro-1", chapter_number_max=5))
    assert [r.chunk_id for r in resultados] == ["c1"]


def test_buscar_similares_filtra_por_chapter_number_max_incluye_igualdad(vector_repo):
    vector_repo.upsert_chunks([
        _punto("c1", [1.0, 0.0], chapter_number=2),
        _punto("c2", [1.0, 0.0], chapter_number=3),
    ])
    resultados = vector_repo.buscar_similares([1.0, 0.0], FiltroBusquedaVectorial(book_id="libro-1", chapter_number_max=2))
    assert [r.chunk_id for r in resultados] == ["c1"]


def test_buscar_similares_filtra_por_character_name(vector_repo):
    vector_repo.upsert_chunks([
        _punto("c1", [1.0, 0.0], characters=["Elena"]),
        _punto("c2", [1.0, 0.0], characters=["Mateo"]),
    ])
    resultados = vector_repo.buscar_similares(
        [1.0, 0.0],
        FiltroBusquedaVectorial(book_id="libro-1", chapter_number_max=5, character_name="Elena"),
    )
    assert [r.chunk_id for r in resultados] == ["c1"]


def test_buscar_similares_respeta_top_k(vector_repo):
    vector_repo.upsert_chunks([_punto(f"c{i}", [1.0, 0.0]) for i in range(5)])
    resultados = vector_repo.buscar_similares([1.0, 0.0], FiltroBusquedaVectorial(book_id="libro-1", chapter_number_max=5), top_k=2)
    assert len(resultados) == 2


def test_upsert_es_idempotente_por_chunk_id(vector_repo):
    vector_repo.upsert_chunks([_punto("c1", [1.0, 0.0])])
    vector_repo.upsert_chunks([_punto("c1", [0.0, 1.0])])
    resultados = vector_repo.buscar_similares([0.0, 1.0], FiltroBusquedaVectorial(book_id="libro-1", chapter_number_max=5))
    assert len(resultados) == 1
    assert resultados[0].score == 1.0


def test_eliminar_por_libro_no_toca_otros_libros(vector_repo):
    vector_repo.upsert_chunks([
        _punto("c1", [1.0, 0.0], book_id="libro-1"),
        _punto("c2", [1.0, 0.0], book_id="libro-2"),
    ])
    eliminados = vector_repo.eliminar_por_libro("libro-1")
    assert eliminados == 1
    restantes = vector_repo.buscar_similares([1.0, 0.0], FiltroBusquedaVectorial(book_id="libro-2", chapter_number_max=5))
    assert [r.chunk_id for r in restantes] == ["c2"]
