from domain import tablas
from llm.schemas_extraccion import (
    AnalisisEscena,
    EventoExtraido,
    LugarMencionado,
    ParticipanteEvento,
    PersonajeMencionado,
    RasgoPersonalidad,
    RelacionExtraida,
)
from pipeline import paso_12_narrative_context_initialization as paso_12
from pipeline import paso_14_narrative_state_update as paso


# Fábricas con valores por defecto para los campos narrados obligatorios (relato,
# que_hace_en_la_escena). Son obligatorios en el schema porque el LLM debe llenarlos siempre, pero
# repetirlos en cada test solo añadiría ruido a aserciones que no tratan de ellos.
def _personaje(nombre, alias=None, tipo_mencion="directa", **extra):
    return PersonajeMencionado(
        nombre_canonico=nombre,
        alias_detectado=alias or nombre,
        tipo_mencion=tipo_mencion,
        que_hace_en_la_escena=f"{nombre} participa en la escena.",
        **extra,
    )


def _evento(titulo, **extra):
    campos = {
        "relato": f"Relato narrado de lo que ocurre en: {titulo}. Cambia la situación de los personajes implicados.",
        "importancia": 3,
        "evidencia_textual": f"cita literal sobre {titulo}",
        "tipo_relacion_temporal": "desconocido",
    }
    campos.update(extra)
    return EventoExtraido(titulo=titulo, **campos)


def _relacion(nombre_a, nombre_b, tipo_relacion, descripcion=None):
    return RelacionExtraida(
        personaje_a_nombre_canonico=nombre_a,
        personaje_b_nombre_canonico=nombre_b,
        tipo_relacion=tipo_relacion,
        descripcion=descripcion or f"{nombre_a} y {nombre_b} se relacionan como '{tipo_relacion}'.",
    )


def _preparar_libro(repo, book_id="libro-1"):
    repo.insertar(tablas.BOOKS, "id", {"id": book_id, "title": "El Faro de Dos Mareas", "source_filename": "x.txt", "source_mime_type": "text/plain", "source_file_size": 1, "source_hash": "h", "source_storage_path": "x"})
    paso_12.ejecutar(repo, book_id)
    capitulo = repo.insertar(tablas.CHAPTERS, "id", {"book_id": book_id, "sequence_number": 0, "display_title": "Capítulo I", "chapter_type": "chapter", "content_text": "...", "start_offset": 0, "end_offset": 1})
    escena = repo.insertar(tablas.SCENES, "id", {"chapter_id": capitulo["id"], "sequence_number": 0, "content_text": "...", "start_offset": 0, "end_offset": 1, "detection_method": "single_scene", "boundary_confidence": 1.0})
    return book_id, capitulo, escena


def test_crea_personaje_nuevo_con_alias_canonico(repo):
    book_id, capitulo, escena = _preparar_libro(repo)
    analisis = AnalisisEscena(
        resumen_escena="Elena llega al faro.",
        personajes=[_personaje("Elena Duarte", "Elena", descripcion_nueva="hija del farero")],
    )

    resultado = paso.ejecutar(repo, book_id, capitulo, escena, analisis)

    personajes = repo.listar(tablas.CHARACTERS, book_id=book_id)
    assert len(personajes) == 1
    assert personajes[0]["canonical_name"] == "Elena Duarte"
    assert personajes[0]["description"] == "hija del farero"
    assert "Elena Duarte" in resultado.characters_mencionados

    alias = repo.listar(tablas.ENTITY_ALIASES, book_id=book_id, entity_type="character")
    valores_alias = {a["alias"] for a in alias}
    assert valores_alias == {"Elena Duarte", "Elena"}


def test_reutiliza_personaje_existente_por_alias_nuevo(repo):
    book_id, capitulo, escena = _preparar_libro(repo)
    paso.ejecutar(repo, book_id, capitulo, escena, AnalisisEscena(
        resumen_escena="s1",
        personajes=[_personaje("Elena Duarte", "Elena")],
    ))
    paso.ejecutar(repo, book_id, capitulo, escena, AnalisisEscena(
        resumen_escena="s2",
        personajes=[_personaje("Elena Duarte", "la joven", tipo_mencion="implicita")],
    ))

    assert len(repo.listar(tablas.CHARACTERS, book_id=book_id)) == 1
    alias = {a["alias"] for a in repo.listar(tablas.ENTITY_ALIASES, book_id=book_id, entity_type="character")}
    assert alias == {"Elena Duarte", "Elena", "la joven"}


def test_persiste_evento_con_lugar_y_participante_protagonista(repo):
    book_id, capitulo, escena = _preparar_libro(repo)
    analisis = AnalisisEscena(
        resumen_escena="Ismael llega a Punta Salina.",
        lugares=[LugarMencionado(nombre_canonico="Punta Salina", alias_detectado="el pueblo")],
        eventos=[
            _evento(
                "Ismael llega a Punta Salina",
                importancia=4,
                evidencia_textual="Un barco atracó esa mañana.",
                lugar_nombre_canonico="Punta Salina",
                participantes=[ParticipanteEvento(nombre_canonico_personaje="Ismael Roca", rol="protagonista")],
            )
        ],
    )

    resultado = paso.ejecutar(repo, book_id, capitulo, escena, analisis)

    eventos = repo.listar(tablas.EVENTS, book_id=book_id)
    assert len(eventos) == 1
    assert eventos[0]["title"] == "Ismael llega a Punta Salina"
    assert eventos[0]["location_id"] is not None
    assert resultado.events_created == 1
    assert resultado.point_of_view == "Ismael Roca"
    assert resultado.location_dominante == "Punta Salina"

    participantes = repo.listar(tablas.EVENT_PARTICIPANTS, event_id=eventos[0]["id"])
    assert len(participantes) == 1
    assert participantes[0]["role"] == "protagonista"


def test_participante_duplicado_en_el_mismo_evento_no_duplica_ni_falla(repo):
    # Simula el caso real: el LLM lista dos veces al mismo personaje en un evento (p. ej. con
    # dos epítetos distintos que resuelven al mismo nombre_canonico_personaje ya registrado).
    # Antes del fix esto violaba UNIQUE(event_id, character_id) en EVENT_PARTICIPANTS.
    book_id, capitulo, escena = _preparar_libro(repo)
    analisis = AnalisisEscena(
        resumen_escena="Odiseo defiende a Telémaco.",
        eventos=[
            _evento(
                "Odiseo defiende a Telémaco",
                participantes=[
                    ParticipanteEvento(nombre_canonico_personaje="Odiseo", rol="protagonista"),
                    ParticipanteEvento(nombre_canonico_personaje="Odiseo", rol="testigo"),
                ],
            )
        ],
    )

    resultado = paso.ejecutar(repo, book_id, capitulo, escena, analisis)

    eventos = repo.listar(tablas.EVENTS, book_id=book_id)
    participantes = repo.listar(tablas.EVENT_PARTICIPANTS, event_id=eventos[0]["id"])
    assert len(participantes) == 1
    assert participantes[0]["role"] == "protagonista"  # se conserva la primera aparición
    assert resultado.point_of_view == "Odiseo"


def test_relacion_repetida_incrementa_peso_sin_duplicar(repo):
    book_id, capitulo, escena = _preparar_libro(repo)
    relacion = _relacion("Elena Duarte", "Ismael Roca", "conoce")

    paso.ejecutar(repo, book_id, capitulo, escena, AnalisisEscena(resumen_escena="s1", relaciones=[relacion]))
    paso.ejecutar(repo, book_id, capitulo, escena, AnalisisEscena(resumen_escena="s2", relaciones=[relacion]))

    relaciones = repo.listar(tablas.RELATIONSHIPS, book_id=book_id)
    assert len(relaciones) == 1
    assert relaciones[0]["weight"] == 2.0


def test_relacion_en_orden_inverso_actualiza_la_misma_fila(repo):
    book_id, capitulo, escena = _preparar_libro(repo)
    paso.ejecutar(repo, book_id, capitulo, escena, AnalisisEscena(
        resumen_escena="s1",
        relaciones=[_relacion("Elena Duarte", "Ismael Roca", "conoce")],
    ))
    paso.ejecutar(repo, book_id, capitulo, escena, AnalisisEscena(
        resumen_escena="s2",
        relaciones=[_relacion("Ismael Roca", "Elena Duarte", "conoce")],
    ))
    assert len(repo.listar(tablas.RELATIONSHIPS, book_id=book_id)) == 1


def test_snapshot_de_personalidad_se_acumula_en_el_mismo_capitulo(repo):
    book_id, capitulo, escena = _preparar_libro(repo)
    paso.ejecutar(repo, book_id, capitulo, escena, AnalisisEscena(
        resumen_escena="s1",
        personajes=[_personaje("Elena Duarte", "Elena")],
        rasgos_personalidad=[RasgoPersonalidad(personaje_nombre_canonico="Elena Duarte", rasgo="valiente", evidencia_textual="no dudó en entrar al faro")],
    ))
    paso.ejecutar(repo, book_id, capitulo, escena, AnalisisEscena(
        resumen_escena="s2",
        personajes=[_personaje("Elena Duarte", "Elena")],
        rasgos_personalidad=[RasgoPersonalidad(personaje_nombre_canonico="Elena Duarte", rasgo="reservada", evidencia_textual="no habló del pasado")],
    ))

    snapshots = repo.listar(tablas.CHARACTER_PERSONALITY_SNAPSHOTS, chapter_id=capitulo["id"])
    assert len(snapshots) == 1
    assert len(snapshots[0]["traits"]) == 2


def test_evento_relacionado_se_resuelve_por_coincidencia_de_titulo(repo):
    book_id, capitulo, escena = _preparar_libro(repo)
    paso.ejecutar(repo, book_id, capitulo, escena, AnalisisEscena(
        resumen_escena="s1",
        eventos=[_evento("Ismael llega a Punta Salina", evidencia_textual="ev1")],
    ))
    evento_previo = repo.listar(tablas.EVENTS, book_id=book_id)[0]

    paso.ejecutar(repo, book_id, capitulo, escena, AnalisisEscena(
        resumen_escena="s2",
        eventos=[_evento(
            "La tormenta de hace diez años",
            importancia=5,
            evidencia_textual="ev2",
            tipo_relacion_temporal="antes_de",
            descripcion_evento_relacionado="Ismael llega a Punta Salina",
        )],
    ))

    eventos = repo.listar(tablas.EVENTS, book_id=book_id)
    nuevo_evento = next(e for e in eventos if e["title"] == "La tormenta de hace diez años")
    assert nuevo_evento["related_event_id"] == evento_previo["id"]


def test_fecha_invalida_en_tiempo_historia_estimado_se_ignora(repo):
    book_id, capitulo, escena = _preparar_libro(repo)
    paso.ejecutar(repo, book_id, capitulo, escena, AnalisisEscena(
        resumen_escena="s1",
        eventos=[_evento(
            "La tormenta", importancia=5, evidencia_textual="ev",
            tipo_relacion_temporal="aproximado", tiempo_historia_estimado="hace muchos años",
        )],
    ))
    evento = repo.listar(tablas.EVENTS, book_id=book_id)[0]
    assert evento["tiempo_historia_estimado"] is None


def test_actualiza_narrative_state_y_agrega_checkpoint(repo):
    book_id, capitulo, escena = _preparar_libro(repo)
    paso.ejecutar(repo, book_id, capitulo, escena, AnalisisEscena(resumen_escena="Elena llega al faro."))
    paso.ejecutar(repo, book_id, capitulo, escena, AnalisisEscena(resumen_escena="Elena explora el faro."))

    estado = repo.listar(tablas.NARRATIVE_STATE, book_id=book_id)[0]
    assert estado["scene_memory"]["previous_scene_summary"] == "Elena explora el faro."
    assert estado["last_processed_scene_id"] == escena["id"]

    checkpoints = repo.listar(tablas.NARRATIVE_STATE_CHECKPOINTS, book_id=book_id, scene_id=escena["id"])
    assert len(checkpoints) == 2


def test_snapshot_de_capitulo_posterior_no_pisa_el_del_capitulo_anterior(repo):
    """Regresión de un bug real encontrado en la Fase 9 de verificación en vivo: una revelación
    aprendida en un capítulo posterior (ej. "Ismael es hijo del capitán") NO debe sobreescribir
    la descripción registrada en un capítulo anterior — cada capítulo conserva su propio snapshot,
    para que personajes_service pueda reconstruir "lo que se sabía hasta el capítulo N"."""
    book_id, capitulo_1, escena = _preparar_libro(repo)
    capitulo_2 = repo.insertar(tablas.CHAPTERS, "id", {"book_id": book_id, "sequence_number": 1, "display_title": "Capítulo II", "chapter_type": "chapter", "content_text": "...", "start_offset": 1, "end_offset": 2})
    escena_2 = repo.insertar(tablas.SCENES, "id", {"chapter_id": capitulo_2["id"], "sequence_number": 0, "content_text": "...", "start_offset": 0, "end_offset": 1, "detection_method": "single_scene", "boundary_confidence": 1.0})

    paso.ejecutar(repo, book_id, capitulo_1, escena, AnalisisEscena(
        resumen_escena="Ismael llega al pueblo.",
        personajes=[_personaje("Ismael Roca", "Ismael", descripcion_nueva="forastero misterioso que llega en barco")],
    ))
    paso.ejecutar(repo, book_id, capitulo_2, escena_2, AnalisisEscena(
        resumen_escena="Ismael revela su origen.",
        personajes=[_personaje("Ismael Roca", "Ismael", descripcion_nueva="hijo del capitán que abandonó a la tripulación")],
    ))

    snapshot_cap1 = repo.listar(tablas.CHARACTER_PERSONALITY_SNAPSHOTS, chapter_id=capitulo_1["id"])[0]
    snapshot_cap2 = repo.listar(tablas.CHARACTER_PERSONALITY_SNAPSHOTS, chapter_id=capitulo_2["id"])[0]

    assert snapshot_cap1["description"] == "forastero misterioso que llega en barco"
    assert snapshot_cap2["description"] == "hijo del capitán que abandonó a la tripulación"
