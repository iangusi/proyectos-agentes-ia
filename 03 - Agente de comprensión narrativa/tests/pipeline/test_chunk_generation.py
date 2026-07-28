import config
from pipeline import paso_08_chunk_generation as paso


def test_escena_vacia_produce_cero_chunks():
    assert paso.ejecutar("") == []
    assert paso.ejecutar("   \n\n  ") == []


def test_escena_corta_produce_un_solo_chunk_sin_overlap():
    texto = "Elena llegó al faro.\n\nMateo la esperaba en la puerta."
    chunks = paso.ejecutar(texto)
    assert len(chunks) == 1
    assert chunks[0].overlap_before == 0
    assert chunks[0].sequence_number == 0
    assert chunks[0].end_offset <= len(texto)


def test_escena_larga_produce_varios_chunks_con_overlap(monkeypatch):
    monkeypatch.setattr(config, "CHUNK_TOKENS_OBJETIVO", 50)
    monkeypatch.setattr(config, "CHUNK_TOKENS_MAX", 60)
    monkeypatch.setattr(config, "CHUNK_OVERLAP_TOKENS", 10)

    parrafos = [
        f"Este es el párrafo número {i} de la escena, con contenido narrativo sobre el faro y el mar."
        for i in range(20)
    ]
    texto = "\n\n".join(parrafos)

    chunks = paso.ejecutar(texto)

    assert len(chunks) >= 3
    assert chunks[0].overlap_before == 0
    assert all(c.overlap_before > 0 for c in chunks[1:])
    assert all(c.end_offset <= len(texto) for c in chunks)
    assert chunks[-1].end_offset == len(texto)


def test_offsets_de_chunks_consecutivos_no_se_solapan_en_el_core(monkeypatch):
    monkeypatch.setattr(config, "CHUNK_TOKENS_OBJETIVO", 50)
    monkeypatch.setattr(config, "CHUNK_TOKENS_MAX", 60)
    monkeypatch.setattr(config, "CHUNK_OVERLAP_TOKENS", 10)

    parrafos = [f"Párrafo {i} con algo de texto narrativo adicional para rellenar la escena de prueba." for i in range(15)]
    texto = "\n\n".join(parrafos)
    chunks = paso.ejecutar(texto)

    for anterior, siguiente in zip(chunks, chunks[1:]):
        assert siguiente.start_offset >= anterior.end_offset


def test_ningun_chunk_excede_los_limites_de_la_escena(monkeypatch):
    monkeypatch.setattr(config, "CHUNK_TOKENS_OBJETIVO", 50)
    monkeypatch.setattr(config, "CHUNK_TOKENS_MAX", 60)
    monkeypatch.setattr(config, "CHUNK_OVERLAP_TOKENS", 10)

    parrafos = [f"Escena de prueba con el párrafo {i} narrando eventos junto al faro." for i in range(10)]
    texto = "\n\n".join(parrafos)
    chunks = paso.ejecutar(texto)

    for chunk in chunks:
        assert 0 <= chunk.start_offset < chunk.end_offset <= len(texto)
