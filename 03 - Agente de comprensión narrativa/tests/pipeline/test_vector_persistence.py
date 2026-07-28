from domain import tablas
from pipeline import paso_11_vector_persistence as paso
from pipeline.paso_10_embedding_generation import EmbeddingGenerado
from storage.vector_base_repo import FiltroBusquedaVectorial


def _chunk(repo, scene_id="escena-1", texto="Elena llegó al faro."):
    return repo.insertar(tablas.CHUNKS, "id", {"scene_id": scene_id, "content_text": texto, "content_hash": "hash-1", "embedding_status": "pending"})


def test_ejecutar_sube_payload_inicial_sin_metadata_narrativa(repo, vector_repo):
    chunk = _chunk(repo)
    embeddings = [EmbeddingGenerado(chunk_id=chunk["id"], vector=[1.0, 0.0])]

    resultado = paso.ejecutar(repo, vector_repo, "libro-1", "cap-1", 2, "escena-1", [chunk], embeddings)

    assert resultado.vectors_indexed == 1
    encontrados = vector_repo.buscar_similares([1.0, 0.0], FiltroBusquedaVectorial(book_id="libro-1", chapter_number_max=5))
    assert len(encontrados) == 1
    assert encontrados[0].payload["chapter_number"] == 2
    assert encontrados[0].payload["characters"] == []
    assert encontrados[0].payload["location"] is None

    chunk_actualizado = repo.obtener_por_id(tablas.CHUNKS, "id", chunk["id"])
    assert chunk_actualizado["embedding_status"] == "embedded"
    assert chunk_actualizado["qdrant_point_id"] == chunk["id"]


def test_reindexar_con_metadata_narrativa_sobreescribe_el_payload(repo, vector_repo):
    chunk = _chunk(repo)
    embeddings = [EmbeddingGenerado(chunk_id=chunk["id"], vector=[1.0, 0.0])]
    paso.ejecutar(repo, vector_repo, "libro-1", "cap-1", 2, "escena-1", [chunk], embeddings)

    paso.reindexar_con_metadata_narrativa(
        vector_repo, "libro-1", "cap-1", 2, "escena-1", [chunk], embeddings,
        characters=["Elena", "Ismael"], location="Isla Gaviota", point_of_view="Elena",
    )

    encontrados = vector_repo.buscar_similares([1.0, 0.0], FiltroBusquedaVectorial(book_id="libro-1", chapter_number_max=5))
    assert len(encontrados) == 1  # sigue siendo el mismo punto (idempotente por chunk_id)
    assert encontrados[0].payload["characters"] == ["Elena", "Ismael"]
    assert encontrados[0].payload["location"] == "Isla Gaviota"
    assert encontrados[0].payload["point_of_view"] == "Elena"


def test_ejecutar_ignora_chunks_sin_embedding_correspondiente(repo, vector_repo):
    chunk = _chunk(repo)
    resultado = paso.ejecutar(repo, vector_repo, "libro-1", "cap-1", 1, "escena-1", [chunk], embeddings=[])
    assert resultado.vectors_indexed == 0
