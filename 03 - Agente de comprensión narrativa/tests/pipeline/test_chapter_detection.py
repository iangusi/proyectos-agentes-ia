from pipeline import paso_04_chapter_detection as paso


def test_detecta_prologo_y_capitulo_por_palabra_clave():
    texto = "Prólogo\n\nHace mucho tiempo, en un pueblo junto al mar.\n\nCapítulo I\n\nElena caminaba por la playa."
    capitulos = paso.ejecutar(texto)

    assert len(capitulos) == 2
    assert capitulos[0].sequence_number == 0
    assert capitulos[0].display_title == "Prólogo"
    assert capitulos[0].chapter_type == "prologue"
    assert capitulos[0].start_offset == 0
    assert capitulos[0].end_offset == texto.index("Capítulo I")

    assert capitulos[1].sequence_number == 1
    assert capitulos[1].display_title == "Capítulo I"
    assert capitulos[1].chapter_type == "chapter"
    assert capitulos[1].start_offset == texto.index("Capítulo I")
    assert capitulos[1].end_offset == len(texto)


def test_clasifica_epilogo():
    texto = "Capítulo I\n\n" + ("Elena llegó al faro. " * 20) + "\n\nEpílogo\n\nTodo terminó bien."
    capitulos = paso.ejecutar(texto)
    assert capitulos[-1].chapter_type == "epilogue"
    assert capitulos[-1].display_title == "Epílogo"


def test_sin_encabezados_produce_un_unico_capitulo():
    texto = "Elena caminaba por la playa mientras pensaba en su padre desaparecido."
    capitulos = paso.ejecutar(texto)
    assert len(capitulos) == 1
    assert capitulos[0].start_offset == 0
    assert capitulos[0].end_offset == len(texto)


def test_numeral_romano_solo_se_acepta_tras_seccion_larga():
    relleno_largo = "Ismael llegó al pueblo en un barco pesquero. " * 15  # > 200 caracteres
    texto = f"Capítulo I\n\n{relleno_largo}\n\nII\n\nElena y Mateo hablaron esa noche."
    capitulos = paso.ejecutar(texto)
    assert len(capitulos) == 2
    assert capitulos[1].display_title == "II"


def test_numeral_romano_se_rechaza_si_esta_muy_cerca_del_encabezado_anterior():
    texto = "Capítulo I\n\nHOLA\n\nMUNDO\n\nElena caminaba por la playa esa tarde."
    capitulos = paso.ejecutar(texto)
    assert len(capitulos) == 1
    assert "HOLA" in capitulos[0].display_title or capitulos[0].display_title == "Capítulo I"
    assert capitulos[0].end_offset == len(texto)


def test_word_count_coherente_con_contenido():
    texto = "Capítulo I\n\nUna dos tres cuatro cinco."
    capitulos = paso.ejecutar(texto)
    assert capitulos[0].word_count == len(texto.split())


def test_corrida_numerada_con_palabra_no_hardcodeada_como_canto():
    # "Canto" no está en PALABRAS_CLAVE_ENCABEZADO: debe reconocerse solo por la corrida I, II, III.
    texto = (
        "Canto I\n\nOdiseo partió de Troya con sus naves.\n\n"
        "Canto II\n\nTelémaco fue al ágora a hablar con los pretendientes.\n\n"
        "Canto III\n\nNéstor recibió a Telémaco en Pilos con hospitalidad."
    )
    capitulos = paso.ejecutar(texto)
    assert [c.display_title for c in capitulos] == ["Canto I", "Canto II", "Canto III"]
    assert [c.chapter_type for c in capitulos] == ["chapter", "chapter", "chapter"]
    assert capitulos[0].start_offset == 0
    assert capitulos[-1].end_offset == len(texto)


def test_corrida_numerada_sola_sin_prefijo():
    texto = "1\n\nElena llegó al pueblo.\n\n2\n\nMateo la esperaba en el muelle.\n\n3\n\nSe saludaron con cautela."
    capitulos = paso.ejecutar(texto)
    assert [c.display_title for c in capitulos] == ["1", "2", "3"]


def test_numeral_aislado_sin_corrida_no_se_promueve_por_numeracion():
    # Un solo numeral (no forma una corrida ≥3) no debe aparecer como capítulo aparte solo por
    # la señal de numeración; puede seguir aceptándose por la señal débil si cumple su propia
    # condición de distancia, como ya cubre test_numeral_romano_solo_se_acepta_tras_seccion_larga.
    texto = "Capítulo I\n\nHOLA\n\nElena caminaba por la playa esa tarde sin prisa alguna."
    capitulos = paso.ejecutar(texto)
    assert len(capitulos) == 1
    assert capitulos[0].display_title == "Capítulo I"


def test_corrida_numerada_con_prefijo_variable_no_listado():
    # "Libro" y "Parte" sí están en la lista editable, pero el punto es que la corrida numerada
    # funciona igual aunque la palabra de prefijo cambie de una sección a otra o no esté listada.
    texto = (
        "Fragmento I\n\nUn inicio cualquiera para probar el detector de encabezados.\n\n"
        "Fragmento II\n\nLa historia continúa con nuevos personajes en escena.\n\n"
        "Fragmento III\n\nY concluye con una resolución breve y satisfactoria."
    )
    capitulos = paso.ejecutar(texto)
    assert [c.display_title for c in capitulos] == ["Fragmento I", "Fragmento II", "Fragmento III"]
