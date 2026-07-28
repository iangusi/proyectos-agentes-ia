from pipeline import paso_06_scene_detection as paso


def test_sin_separadores_produce_escena_unica():
    texto = "Elena caminaba por la playa.\n\nMateo la esperaba en el muelle."
    escenas = paso.ejecutar(texto)
    assert len(escenas) == 1
    assert escenas[0].detection_method == "single_scene"
    assert escenas[0].start_offset == 0
    assert escenas[0].end_offset == len(texto)


def test_separador_explicito_divide_en_dos_escenas():
    texto = "Elena caminaba por la playa.\n\n***\n\nMateo la esperaba en el muelle."
    escenas = paso.ejecutar(texto)
    assert len(escenas) == 2
    assert all(e.detection_method == "separator" for e in escenas)
    assert "Elena caminaba" in escenas[0].content_text
    assert "***" not in escenas[0].content_text
    assert "Mateo" in escenas[1].content_text


def test_multiples_separadores_producen_multiples_escenas():
    texto = "Escena uno.\n\n* * *\n\nEscena dos.\n\n***\n\nEscena tres."
    escenas = paso.ejecutar(texto)
    assert len(escenas) == 3
    assert [e.sequence_number for e in escenas] == [0, 1, 2]


def test_escena_vacia_produce_lista_vacia():
    assert paso.ejecutar("") == []
    assert paso.ejecutar("   \n\n  ") == []


def test_offsets_coinciden_con_el_texto_original():
    texto = "Escena uno con más contenido.\n\n***\n\nEscena dos con otro contenido."
    escenas = paso.ejecutar(texto)
    for escena in escenas:
        assert texto[escena.start_offset:escena.end_offset] == escena.content_text
