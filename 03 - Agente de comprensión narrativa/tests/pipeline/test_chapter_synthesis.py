"""Paso 14b: la síntesis por capítulo que redacta lo que el lector realmente lee."""
import json

from domain import tablas
from integrations import gemini_client
from llm.schemas_sintesis import DossierPersonajeCapitulo, RelacionExplicada, SintesisCapitulo
from pipeline import paso_14b_chapter_synthesis as paso


def _sintesis(**extra) -> SintesisCapitulo:
    campos = {
        "resumen_breve": "Elena sube al faro de noche y lo encuentra apagado.",
        "resumen_extenso": "Elena sube al faro y encuentra la lámpara apagada.",
    }
    campos.update(extra)
    return SintesisCapitulo(**campos)


def _preparar_capitulo(repo, book_id="libro-1", seq=1, con_evento=True):
    capitulo = repo.insertar(tablas.CHAPTERS, "id", {
        "book_id": book_id, "sequence_number": seq, "display_title": f"Capítulo {seq}",
        "chapter_type": "chapter", "content_text": "...", "start_offset": 0, "end_offset": 1,
    })
    repo.insertar(tablas.SCENES, "id", {
        "chapter_id": capitulo["id"], "sequence_number": 0, "content_text": "...", "start_offset": 0,
        "end_offset": 1, "detection_method": "single_scene", "boundary_confidence": 1.0,
        "resumen": "Elena sube al faro de noche.",
        "notas_personajes": [{"nombre": "Elena Duarte", "que_hace": "Sube los escalones."}],
    })
    if con_evento:
        repo.insertar(tablas.EVENTS, "id", {
            "book_id": book_id, "chapter_id": capitulo["id"], "title": "Elena llega al faro",
            "description": "Sube los ciento veinte escalones y encuentra la lámpara apagada, así que decide quedarse.",
            "evidence_text": "ev", "importance": 4, "time_relation_type": "desconocido", "orden_narrativo": 1,
        })
    return capitulo


def test_persiste_resumen_dossiers_y_relaciones(monkeypatch, repo):
    book_id = "libro-1"
    capitulo = _preparar_capitulo(repo, book_id)
    elena = repo.insertar(tablas.CHARACTERS, "id", {"book_id": book_id, "canonical_name": "Elena Duarte"})
    ismael = repo.insertar(tablas.CHARACTERS, "id", {"book_id": book_id, "canonical_name": "Ismael Roca"})
    relacion = repo.insertar(tablas.RELATIONSHIPS, "id", {
        "book_id": book_id, "source_character_id": elena["id"], "target_character_id": ismael["id"],
        "relationship_type": "conoce", "valid_from_chapter": 1,
    })

    monkeypatch.setattr(gemini_client, "generar_structured", lambda prompt, schema, **o: _sintesis(
        dossiers=[DossierPersonajeCapitulo(
            nombre_canonico="Elena Duarte", retrato="La hija del farero.", estado_actual="En lo alto del faro.",
            motivacion="Saber qué pasó con su padre.", arco_hasta_aqui="Deja de esperar.", rol_en_la_historia="Protagonista.",
        )],
        relaciones_explicadas=[RelacionExplicada(personaje_a="Elena Duarte", personaje_b="Ismael Roca", explicacion="Se conocen del muelle.")],
    ))

    resultado = paso.ejecutar(repo, book_id, capitulo)

    assert resultado.resumen_generado
    assert resultado.dossiers_guardados == 1
    assert resultado.relaciones_explicadas == 1

    resumen = repo.listar(tablas.CHAPTER_SUMMARIES, chapter_id=capitulo["id"])[0]
    assert resumen["resumen_extenso"].startswith("Elena sube")
    assert resumen["resumen_breve"].startswith("Elena sube al faro de noche")

    snapshot = repo.listar(tablas.CHARACTER_PERSONALITY_SNAPSHOTS, character_id=elena["id"], chapter_id=capitulo["id"])[0]
    assert snapshot["retrato"] == "La hija del farero."
    assert snapshot["rol"] == "Protagonista."

    explicacion = repo.listar(tablas.RELATIONSHIP_SNAPSHOTS, relationship_id=relacion["id"], chapter_id=capitulo["id"])[0]
    assert explicacion["explicacion"] == "Se conocen del muelle."


def test_reejecutar_actualiza_en_vez_de_duplicar(monkeypatch, repo):
    """Idempotencia: scripts/resintetizar_libro.py --forzar se apoya en esto."""
    book_id = "libro-1"
    capitulo = _preparar_capitulo(repo, book_id)
    repo.insertar(tablas.CHARACTERS, "id", {"book_id": book_id, "canonical_name": "Elena Duarte"})
    dossier = DossierPersonajeCapitulo(
        nombre_canonico="Elena Duarte", retrato="v1", estado_actual="e", motivacion="m",
        arco_hasta_aqui="a", rol_en_la_historia="r",
    )

    monkeypatch.setattr(gemini_client, "generar_structured", lambda prompt, schema, **o: _sintesis(dossiers=[dossier]))
    paso.ejecutar(repo, book_id, capitulo)

    monkeypatch.setattr(gemini_client, "generar_structured", lambda prompt, schema, **o: _sintesis(
        resumen_extenso="versión 2", dossiers=[dossier.model_copy(update={"retrato": "v2"})],
    ))
    paso.ejecutar(repo, book_id, capitulo)

    resumenes = repo.listar(tablas.CHAPTER_SUMMARIES, chapter_id=capitulo["id"])
    assert len(resumenes) == 1
    assert resumenes[0]["resumen_extenso"] == "versión 2"

    snapshots = repo.listar(tablas.CHARACTER_PERSONALITY_SNAPSHOTS, chapter_id=capitulo["id"])
    assert len(snapshots) == 1
    assert snapshots[0]["retrato"] == "v2"


def test_el_prompt_lleva_los_eventos_y_las_escenas_del_capitulo(monkeypatch, repo):
    book_id = "libro-1"
    capitulo = _preparar_capitulo(repo, book_id)
    prompts: list[str] = []

    def _capturar(prompt, schema, **opciones):
        prompts.append(prompt)
        return _sintesis()

    monkeypatch.setattr(gemini_client, "generar_structured", _capturar)
    paso.ejecutar(repo, book_id, capitulo)

    assert "Elena llega al faro" in prompts[0]
    assert "Sube los ciento veinte escalones" in prompts[0]
    assert "Elena sube al faro de noche." in prompts[0]


def test_no_incluye_material_de_capitulos_posteriores(monkeypatch, repo):
    """El contexto acumulado solo puede mirar hacia atrás: meter el capítulo siguiente
    contaminaría un texto que se le muestra a un lector que quizá va justo por este."""
    book_id = "libro-1"
    cap1 = _preparar_capitulo(repo, book_id, seq=1)
    cap2 = _preparar_capitulo(repo, book_id, seq=2, con_evento=False)
    repo.insertar(tablas.CHAPTER_SUMMARIES, "id", {
        "book_id": book_id, "chapter_id": cap2["id"], "resumen_extenso": "r",
        "resumen_breve": "SE REVELA EL ASESINO",
    })
    prompts: list[str] = []
    monkeypatch.setattr(gemini_client, "generar_structured", lambda prompt, schema, **o: prompts.append(prompt) or _sintesis())

    paso.ejecutar(repo, book_id, cap1)

    assert "SE REVELA EL ASESINO" not in prompts[0]


def test_capitulo_sin_material_no_llama_al_llm(monkeypatch, repo):
    """Un capítulo vacío (p. ej. una sección que la detección tomó por capítulo) no debe gastar
    cuota: con el free tier de Gemini cada llamada cuenta."""
    book_id = "libro-1"
    capitulo = repo.insertar(tablas.CHAPTERS, "id", {
        "book_id": book_id, "sequence_number": 1, "display_title": "Vacío", "chapter_type": "chapter",
        "content_text": "", "start_offset": 0, "end_offset": 0,
    })

    def _no_llamar(prompt, schema, **opciones):
        raise AssertionError("no debería llamarse al LLM para un capítulo sin material")

    monkeypatch.setattr(gemini_client, "generar_structured", _no_llamar)

    resultado = paso.ejecutar(repo, book_id, capitulo)
    assert not resultado.resumen_generado
    assert repo.listar(tablas.CHAPTER_SUMMARIES, chapter_id=capitulo["id"]) == []


def test_ignora_personajes_que_el_pipeline_nunca_creo(monkeypatch, repo):
    """El LLM puede nombrar a alguien que el paso 14 no registró: se ignora en vez de inventar
    una fila de personaje a partir de la síntesis."""
    book_id = "libro-1"
    capitulo = _preparar_capitulo(repo, book_id)
    monkeypatch.setattr(gemini_client, "generar_structured", lambda prompt, schema, **o: _sintesis(
        dossiers=[DossierPersonajeCapitulo(
            nombre_canonico="Fantasma Inexistente", retrato="r", estado_actual="e", motivacion="m",
            arco_hasta_aqui="a", rol_en_la_historia="rol",
        )],
    ))

    resultado = paso.ejecutar(repo, book_id, capitulo)

    assert resultado.dossiers_guardados == 0
    assert repo.listar(tablas.CHARACTERS, book_id=book_id) == []
