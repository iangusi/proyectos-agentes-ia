"""Paso 14: integra el AnalisisEscena (paso 13) al estado persistido.

Resuelve personajes/lugares por nombre canónico + alias (entity_aliases), crea entidades nuevas
la primera vez que aparecen, registra eventos/participantes/relaciones, acumula snapshots de
personalidad por capítulo, y actualiza narrative_state + guarda un checkpoint append-only.
"""
from dataclasses import dataclass, field
from datetime import datetime
from typing import Optional

from domain import tablas
from domain.enums import EntityType
from llm.schemas_extraccion import AnalisisEscena
from storage.base_repo import RepositorioBase


@dataclass
class ResultadoActualizacionEstado:
    scene_id: str
    events_created: int
    entities_updated: int
    characters_mencionados: list[str] = field(default_factory=list)
    location_dominante: Optional[str] = None
    point_of_view: Optional[str] = None


def _resolver_o_crear_entidad(
    repo: RepositorioBase,
    book_id: str,
    entity_type: str,
    nombre_canonico: str,
    alias_detectado: str,
    tabla: str,
    campos_extra: Optional[dict] = None,
) -> str:
    por_alias = repo.listar(tablas.ENTITY_ALIASES, book_id=book_id, entity_type=entity_type, alias=alias_detectado)
    if por_alias:
        return por_alias[0]["entity_id"]

    por_nombre_canonico = repo.listar(tablas.ENTITY_ALIASES, book_id=book_id, entity_type=entity_type, alias=nombre_canonico)
    if por_nombre_canonico:
        entity_id = por_nombre_canonico[0]["entity_id"]
    else:
        existentes = repo.listar(tabla, book_id=book_id, canonical_name=nombre_canonico)
        if existentes:
            entity_id = existentes[0]["id"]
        else:
            fila = repo.insertar(tabla, "id", {"book_id": book_id, "canonical_name": nombre_canonico, **(campos_extra or {})})
            entity_id = fila["id"]
        repo.insertar(
            tablas.ENTITY_ALIASES, "id",
            {"book_id": book_id, "entity_type": entity_type, "entity_id": entity_id, "alias": nombre_canonico, "is_canonical": True},
        )

    if alias_detectado != nombre_canonico:
        repo.insertar(
            tablas.ENTITY_ALIASES, "id",
            {"book_id": book_id, "entity_type": entity_type, "entity_id": entity_id, "alias": alias_detectado, "is_canonical": False},
        )
    return entity_id


def _resolver_personaje(repo: RepositorioBase, book_id: str, chapter_id: str, nombre_canonico: str, alias_detectado: str, descripcion: Optional[str], estado_actual: Optional[str]) -> str:
    entity_id = _resolver_o_crear_entidad(
        repo, book_id, EntityType.CHARACTER.value, nombre_canonico, alias_detectado, tablas.CHARACTERS,
        campos_extra={"first_appearance_chapter_id": chapter_id},
    )
    cambios = {}
    if descripcion:
        cambios["description"] = descripcion
    if estado_actual:
        cambios["status_text"] = estado_actual
    if cambios:
        repo.actualizar(tablas.CHARACTERS, "id", entity_id, cambios)
    return entity_id


def _resolver_lugar(repo: RepositorioBase, book_id: str, nombre_canonico: str, alias_detectado: str, region: Optional[str], tipo_lugar: Optional[str]) -> str:
    entity_id = _resolver_o_crear_entidad(repo, book_id, EntityType.LOCATION.value, nombre_canonico, alias_detectado, tablas.LOCATIONS)
    cambios = {}
    if region:
        cambios["region"] = region
    if tipo_lugar:
        cambios["location_type"] = tipo_lugar
    if cambios:
        repo.actualizar(tablas.LOCATIONS, "id", entity_id, cambios)
    return entity_id


def _resolver_lugar_por_nombre(repo: RepositorioBase, book_id: str, nombre_canonico: Optional[str]) -> Optional[str]:
    if not nombre_canonico:
        return None
    coincidencias = repo.listar(tablas.ENTITY_ALIASES, book_id=book_id, entity_type=EntityType.LOCATION.value, alias=nombre_canonico)
    if coincidencias:
        return coincidencias[0]["entity_id"]
    return _resolver_lugar(repo, book_id, nombre_canonico, nombre_canonico, None, None)


def _resolver_evento_relacionado(repo: RepositorioBase, book_id: str, descripcion: Optional[str]) -> Optional[str]:
    if not descripcion:
        return None
    fragmento = descripcion.strip().lower()
    if not fragmento:
        return None
    for evento in repo.listar(tablas.EVENTS, book_id=book_id):
        titulo = (evento.get("title") or "").lower()
        cuerpo = (evento.get("description") or "").lower()
        if fragmento in titulo or fragmento in cuerpo or titulo in fragmento:
            return evento["id"]
    return None


def _parsear_fecha(valor: Optional[str]) -> Optional[str]:
    if not valor:
        return None
    try:
        datetime.fromisoformat(valor)
        return valor
    except ValueError:
        return None


def _registrar_snapshot_personaje(
    repo: RepositorioBase,
    character_id: str,
    chapter_id: str,
    resumen_escena: str,
    descripcion: Optional[str],
    estado_actual: Optional[str],
    rasgos_nuevos: list[dict],
) -> None:
    """Registra/actualiza el snapshot de personaje del CAPÍTULO ACTUAL — la única fuente segura
    para leer "qué se sabía de este personaje hasta este capítulo" desde services/personajes_service
    (que hace un forward-scan de snapshots ordenados por capítulo, tomando el último valor no
    nulo). `characters.description`/`status_text` (actualizados en _resolver_personaje) siguen
    existiendo solo como caché del último valor conocido para uso interno — NUNCA deben leerse
    directo desde un endpoint filtrado por progreso del lector, porque siempre reflejan el
    capítulo más reciente procesado, sin importar hasta dónde haya leído el lector."""
    existente = repo.listar(tablas.CHARACTER_PERSONALITY_SNAPSHOTS, character_id=character_id, chapter_id=chapter_id)
    if existente:
        fila = existente[0]
        cambios: dict = {"summary": resumen_escena, "traits": list(fila.get("traits") or []) + rasgos_nuevos}
        if descripcion:
            cambios["description"] = descripcion
        if estado_actual:
            cambios["status_text"] = estado_actual
        repo.actualizar(tablas.CHARACTER_PERSONALITY_SNAPSHOTS, "id", fila["id"], cambios)
    else:
        repo.insertar(
            tablas.CHARACTER_PERSONALITY_SNAPSHOTS, "id",
            {
                "character_id": character_id, "chapter_id": chapter_id, "summary": resumen_escena,
                "traits": rasgos_nuevos, "description": descripcion, "status_text": estado_actual,
            },
        )


def _actualizar_relacion(repo: RepositorioBase, book_id: str, id_a: str, id_b: str, tipo_relacion: str, descripcion: Optional[str], chapter_sequence: int, origin_event_id: Optional[str]) -> None:
    existentes = repo.listar(tablas.RELATIONSHIPS, book_id=book_id, source_character_id=id_a, target_character_id=id_b, relationship_type=tipo_relacion)
    if not existentes:
        existentes = repo.listar(tablas.RELATIONSHIPS, book_id=book_id, source_character_id=id_b, target_character_id=id_a, relationship_type=tipo_relacion)
    if existentes:
        fila = existentes[0]
        cambios = {"weight": float(fila.get("weight") or 1.0) + 1.0}
        if descripcion:
            cambios["description"] = descripcion
        repo.actualizar(tablas.RELATIONSHIPS, "id", fila["id"], cambios)
        return
    repo.insertar(
        tablas.RELATIONSHIPS, "id",
        {
            "book_id": book_id,
            "source_character_id": id_a,
            "target_character_id": id_b,
            "relationship_type": tipo_relacion,
            "weight": 1.0,
            "valid_from_chapter": chapter_sequence,
            "origin_event_id": origin_event_id,
            "description": descripcion,
        },
    )


def ejecutar(repo: RepositorioBase, book_id: str, chapter: dict, scene: dict, analisis: AnalisisEscena) -> ResultadoActualizacionEstado:
    entities_updated = 0
    personajes_por_nombre: dict[str, str] = {}

    for personaje in analisis.personajes:
        character_id = _resolver_personaje(
            repo, book_id, chapter["id"], personaje.nombre_canonico, personaje.alias_detectado,
            personaje.descripcion_nueva, personaje.estado_actual,
        )
        personajes_por_nombre[personaje.nombre_canonico] = character_id
        repo.actualizar(tablas.CHARACTERS, "id", character_id, {"last_seen_chapter_number": chapter["sequence_number"]})
        entities_updated += 1

    lugares_por_nombre: dict[str, str] = {}
    for lugar in analisis.lugares:
        location_id = _resolver_lugar(repo, book_id, lugar.nombre_canonico, lugar.alias_detectado, lugar.region, lugar.tipo_lugar)
        lugares_por_nombre[lugar.nombre_canonico] = location_id
        entities_updated += 1

    events_created = 0
    location_dominante = None
    point_of_view = None
    for evento in analisis.eventos:
        location_id = lugares_por_nombre.get(evento.lugar_nombre_canonico) or _resolver_lugar_por_nombre(repo, book_id, evento.lugar_nombre_canonico)
        if location_id and location_dominante is None:
            location_dominante = evento.lugar_nombre_canonico
        related_event_id = _resolver_evento_relacionado(repo, book_id, evento.descripcion_evento_relacionado)

        fila_evento = repo.insertar(
            tablas.EVENTS, "id",
            {
                "book_id": book_id,
                "chapter_id": chapter["id"],
                "scene_id": scene["id"],
                "location_id": location_id,
                "title": evento.titulo,
                # `description` guarda el RELATO del evento (prosa continua). La columna conserva
                # su nombre original en vez de renombrarse: la migración no aportaría nada y
                # obligaría a refrescar la caché de esquema de PostgREST. `immediate_cause` y
                # `consequence` son columnas heredadas del diseño inicial y ya no se pueblan —
                # ahora la causa y la consecuencia van hiladas dentro del propio relato.
                "description": evento.relato,
                "importance": evento.importancia,
                "evidence_text": evento.evidencia_textual,
                "time_relation_type": evento.tipo_relacion_temporal.value,
                "related_event_id": related_event_id,
                "tiempo_historia_estimado": _parsear_fecha(evento.tiempo_historia_estimado),
            },
        )
        events_created += 1

        ids_personajes_evento: set[str] = set()
        for participante in evento.participantes:
            character_id = personajes_por_nombre.get(participante.nombre_canonico_personaje) or _resolver_o_crear_entidad(
                repo, book_id, EntityType.CHARACTER.value, participante.nombre_canonico_personaje,
                participante.nombre_canonico_personaje, tablas.CHARACTERS,
                campos_extra={"first_appearance_chapter_id": chapter["id"]},
            )
            personajes_por_nombre.setdefault(participante.nombre_canonico_personaje, character_id)
            if point_of_view is None and participante.rol.value == "protagonista":
                point_of_view = participante.nombre_canonico_personaje
            if character_id in ids_personajes_evento:
                continue  # el LLM listó dos nombres/alias distintos que resuelven al mismo personaje
            ids_personajes_evento.add(character_id)
            repo.insertar(
                tablas.EVENT_PARTICIPANTS, "id",
                {"event_id": fila_evento["id"], "character_id": character_id, "role": participante.rol.value},
            )

    for relacion in analisis.relaciones:
        id_a = personajes_por_nombre.get(relacion.personaje_a_nombre_canonico) or _resolver_o_crear_entidad(
            repo, book_id, EntityType.CHARACTER.value, relacion.personaje_a_nombre_canonico,
            relacion.personaje_a_nombre_canonico, tablas.CHARACTERS, campos_extra={"first_appearance_chapter_id": chapter["id"]},
        )
        id_b = personajes_por_nombre.get(relacion.personaje_b_nombre_canonico) or _resolver_o_crear_entidad(
            repo, book_id, EntityType.CHARACTER.value, relacion.personaje_b_nombre_canonico,
            relacion.personaje_b_nombre_canonico, tablas.CHARACTERS, campos_extra={"first_appearance_chapter_id": chapter["id"]},
        )
        _actualizar_relacion(repo, book_id, id_a, id_b, relacion.tipo_relacion, relacion.descripcion, chapter["sequence_number"], None)

    rasgos_por_personaje: dict[str, list[dict]] = {}
    for rasgo in analisis.rasgos_personalidad:
        character_id = personajes_por_nombre.get(rasgo.personaje_nombre_canonico)
        if character_id is None:
            continue
        rasgos_por_personaje.setdefault(character_id, []).append(
            {"trait": rasgo.rasgo, "evidence_text": rasgo.evidencia_textual}
        )

    for personaje in analisis.personajes:
        character_id = personajes_por_nombre[personaje.nombre_canonico]
        rasgos_nuevos = rasgos_por_personaje.get(character_id, [])
        if personaje.descripcion_nueva or personaje.estado_actual or rasgos_nuevos:
            _registrar_snapshot_personaje(
                repo, character_id, chapter["id"], analisis.resumen_escena,
                personaje.descripcion_nueva, personaje.estado_actual, rasgos_nuevos,
            )

    # El resumen y las notas de personaje de ESTA escena se persisten en la propia escena, no solo
    # en narrative_state (que es un puntero móvil y se sobrescribe con cada escena nueva). El paso
    # 14b los relee para redactar el recap del capítulo, y scripts/resintetizar_libro.py depende de
    # que estén en la base para poder correr sin repetir el análisis escena por escena.
    repo.actualizar(
        tablas.SCENES, "id", scene["id"],
        {
            "resumen": analisis.resumen_escena,
            "notas_personajes": [
                {"nombre": p.nombre_canonico, "que_hace": p.que_hace_en_la_escena}
                for p in analisis.personajes
            ],
        },
    )

    fila_estado = repo.listar(tablas.NARRATIVE_STATE, book_id=book_id)[0]
    global_state = dict(fila_estado["global_state"])
    global_state["characters"] = sorted(set(global_state.get("characters", [])) | set(personajes_por_nombre.keys()))
    global_state["locations"] = sorted(set(global_state.get("locations", [])) | set(lugares_por_nombre.keys()))

    chapter_state = dict(fila_estado["chapter_state"])
    chapter_state["summary"] = analisis.resumen_escena
    chapter_state["active_characters"] = sorted(set(chapter_state.get("active_characters", [])) | set(personajes_por_nombre.keys()))
    chapter_state["active_locations"] = sorted(set(chapter_state.get("active_locations", [])) | set(lugares_por_nombre.keys()))

    scene_memory = {
        "previous_scene_summary": analisis.resumen_escena,
        "previous_scene_entities": list(personajes_por_nombre.keys()) + list(lugares_por_nombre.keys()),
        "previous_scene_events": [e.titulo for e in analisis.eventos],
    }

    repo.actualizar(
        tablas.NARRATIVE_STATE, "id", fila_estado["id"],
        {
            "global_state": global_state,
            "chapter_state": chapter_state,
            "scene_memory": scene_memory,
            "last_processed_chapter_id": chapter["id"],
            "last_processed_scene_id": scene["id"],
        },
    )
    repo.insertar(
        tablas.NARRATIVE_STATE_CHECKPOINTS, "id",
        {"book_id": book_id, "scene_id": scene["id"], "global_state": global_state, "chapter_state": chapter_state, "scene_memory": scene_memory},
    )

    return ResultadoActualizacionEstado(
        scene_id=scene["id"],
        events_created=events_created,
        entities_updated=entities_updated,
        characters_mencionados=list(personajes_por_nombre.keys()),
        location_dominante=location_dominante,
        point_of_view=point_of_view,
    )
