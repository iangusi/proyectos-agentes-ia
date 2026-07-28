"""Listado, ficha y cronología de personajes — siempre filtrados por progreso del lector."""
from domain import tablas
from domain.enums import EntityType
from services import progreso_service
from storage.base_repo import RepositorioBase


def listar_personajes(repo: RepositorioBase, book_id: str, ultimo_capitulo_permitido: int) -> list[dict]:
    capitulos = {c["id"]: c["sequence_number"] for c in repo.listar(tablas.CHAPTERS, book_id=book_id)}
    resultado = []
    for personaje in repo.listar(tablas.CHARACTERS, book_id=book_id):
        primera_aparicion = capitulos.get(personaje.get("first_appearance_chapter_id"))
        if primera_aparicion is not None and primera_aparicion > ultimo_capitulo_permitido:
            continue  # el personaje aún no debería "existir" para el lector
        resultado.append(
            {
                "id": personaje["id"],
                "canonical_name": personaje["canonical_name"],
                "first_appearance_chapter_number": primera_aparicion,
                "last_seen_chapter_number": min(personaje.get("last_seen_chapter_number") or 0, ultimo_capitulo_permitido),
            }
        )
    return resultado


def _explicacion_relacion_hasta(
    repo: RepositorioBase, relationship_id: str, capitulos: dict, ultimo_capitulo_permitido: int
) -> str | None:
    """La explicación de la relación TAL COMO SE CONOCÍA hasta `ultimo_capitulo_permitido`.

    Mismo patrón que la reconstrucción de description/status_text del personaje: se filtran los
    snapshots por capítulo y se recorre en orden quedándose con el último valor no nulo.
    """
    snapshots = repo.listar(tablas.RELATIONSHIP_SNAPSHOTS, relationship_id=relationship_id)
    for s in snapshots:
        s["chapter_number"] = capitulos.get(s.get("chapter_id"))
    snapshots = progreso_service.filtrar_por_capitulo(snapshots, "chapter_number", ultimo_capitulo_permitido)
    snapshots.sort(key=lambda s: s["chapter_number"])

    explicacion = None
    for s in snapshots:
        if s.get("explicacion"):
            explicacion = s["explicacion"]
    return explicacion


def obtener_ficha(repo: RepositorioBase, book_id: str, character_id: str, ultimo_capitulo_permitido: int) -> dict:
    personaje = repo.obtener_por_id(tablas.CHARACTERS, "id", character_id)
    if personaje is None or personaje["book_id"] != book_id:
        raise ValueError(f"el personaje {character_id} no existe en el libro {book_id}")

    capitulos = {c["id"]: c["sequence_number"] for c in repo.listar(tablas.CHAPTERS, book_id=book_id)}
    primera_aparicion = capitulos.get(personaje.get("first_appearance_chapter_id"))
    if primera_aparicion is not None and primera_aparicion > ultimo_capitulo_permitido:
        # el personaje aún no debería "existir" para el lector — ni su nombre es seguro de revelar
        raise ValueError(f"el personaje {character_id} no existe en el libro {book_id}")
    aliases = [
        a["alias"]
        for a in repo.listar(tablas.ENTITY_ALIASES, book_id=book_id, entity_type=EntityType.CHARACTER.value, entity_id=character_id)
        if not a["is_canonical"]
    ]

    personajes_por_id = {p["id"]: p["canonical_name"] for p in repo.listar(tablas.CHARACTERS, book_id=book_id)}
    relaciones_crudas = repo.listar(tablas.RELATIONSHIPS, book_id=book_id, source_character_id=character_id) + \
        repo.listar(tablas.RELATIONSHIPS, book_id=book_id, target_character_id=character_id)
    relaciones = []
    for r in relaciones_crudas:
        if r.get("valid_from_chapter") is not None and r["valid_from_chapter"] > ultimo_capitulo_permitido:
            continue
        otro_id = r["target_character_id"] if r["source_character_id"] == character_id else r["source_character_id"]
        relaciones.append(
            {
                # El id de la RELACIÓN, no solo el del otro personaje: dos personajes pueden estar
                # unidos por más de un vínculo (p. ej. "conoce" y "sospecha de"), así que
                # personaje_id no identifica una fila de forma única.
                "id": r["id"],
                "personaje_id": otro_id,
                "personaje_nombre": personajes_por_id.get(otro_id, "?"),
                "tipo_relacion": r["relationship_type"],
                # MISMA TRAMPA que characters.description: relationships.description es una caché
                # que el pipeline sobreescribe con lo último que aprendió, así que refleja siempre
                # el capítulo más reciente PROCESADO, no el más reciente LEÍDO. Filtrar por
                # valid_from_chapter no basta: una relación nacida en el cap. 1 cuya descripción se
                # reescribe en el cap. 7 filtraría el cap. 7. La fuente segura es el forward-scan
                # de relationship_snapshots ya filtrados por progreso.
                "descripcion": _explicacion_relacion_hasta(repo, r["id"], capitulos, ultimo_capitulo_permitido),
                "peso": r.get("weight"),
            }
        )

    participaciones = repo.listar(tablas.EVENT_PARTICIPANTS, character_id=character_id)
    roles_por_evento = {p["event_id"]: p["role"] for p in participaciones}
    eventos_principales = []
    for evento in repo.listar(tablas.EVENTS, book_id=book_id):
        if evento["id"] not in roles_por_evento:
            continue
        evento["chapter_number"] = capitulos.get(evento.get("chapter_id"))
        eventos_principales.append(evento)
    eventos_principales = progreso_service.filtrar_por_capitulo(eventos_principales, "chapter_number", ultimo_capitulo_permitido)
    eventos_principales.sort(key=lambda e: e.get("orden_narrativo") or 0)
    lugares = {l["id"]: l["canonical_name"] for l in repo.listar(tablas.LOCATIONS, book_id=book_id)}
    eventos_principales = [
        {
            "event_id": e["id"], "title": e["title"], "chapter_number": e["chapter_number"],
            "importance": e["importance"], "role": roles_por_evento.get(e["id"]),
            "relato": e.get("description"), "location": lugares.get(e.get("location_id")),
        }
        for e in eventos_principales
    ]

    snapshots = repo.listar(tablas.CHARACTER_PERSONALITY_SNAPSHOTS, character_id=character_id)
    for s in snapshots:
        s["chapter_number"] = capitulos.get(s.get("chapter_id"))
    snapshots = progreso_service.filtrar_por_capitulo(snapshots, "chapter_number", ultimo_capitulo_permitido)
    snapshots.sort(key=lambda s: s["chapter_number"])
    evolucion = [{"chapter_number": s["chapter_number"], "summary": s["summary"], "traits": s.get("traits") or []} for s in snapshots]

    # IMPORTANTE: nunca usar personaje["description"]/["status_text"] directo — esos campos son
    # una caché mutable que siempre refleja el capítulo más reciente procesado, sin filtrar por
    # progreso (ver pipeline/paso_14_narrative_state_update._registrar_snapshot_personaje). La
    # única fuente segura es un forward-scan de los snapshots YA filtrados por capítulo arriba,
    # quedándonos con el último valor no nulo — así nunca se revela una descripción/estado que
    # el personaje solo alcanzó en un capítulo futuro al progreso del lector.
    # Los campos del dossier (retrato/motivacion/arco/rol, que escribe el paso 14b) se reconstruyen
    # exactamente igual, y por eso heredan la misma protección sin lógica extra.
    campos_por_capitulo = ("description", "status_text", "retrato", "motivacion", "arco", "rol")
    dossier: dict[str, str | None] = {campo: None for campo in campos_por_capitulo}
    for s in snapshots:
        for campo in campos_por_capitulo:
            if s.get(campo):
                dossier[campo] = s[campo]

    return {
        "id": personaje["id"],
        "canonical_name": personaje["canonical_name"],
        "aliases": aliases,
        "description": dossier["description"],
        "status_text": dossier["status_text"],
        "retrato": dossier["retrato"],
        "motivacion": dossier["motivacion"],
        "arco": dossier["arco"],
        "rol": dossier["rol"],
        "first_appearance_chapter_number": capitulos.get(personaje.get("first_appearance_chapter_id")),
        "relaciones": relaciones,
        "eventos_principales": eventos_principales,
        "evolucion_personalidad": evolucion,
    }


def obtener_cronologia(repo: RepositorioBase, book_id: str, character_id: str, ultimo_capitulo_permitido: int) -> dict:
    capitulos = {c["id"]: c["sequence_number"] for c in repo.listar(tablas.CHAPTERS, book_id=book_id)}
    lugares = {l["id"]: l["canonical_name"] for l in repo.listar(tablas.LOCATIONS, book_id=book_id)}
    roles_por_evento = {p["event_id"]: p["role"] for p in repo.listar(tablas.EVENT_PARTICIPANTS, character_id=character_id)}

    eventos = []
    for evento in repo.listar(tablas.EVENTS, book_id=book_id):
        if evento["id"] not in roles_por_evento:
            continue
        evento["chapter_number"] = capitulos.get(evento.get("chapter_id"))
        eventos.append(evento)
    eventos = progreso_service.filtrar_por_capitulo(eventos, "chapter_number", ultimo_capitulo_permitido)
    eventos.sort(key=lambda e: e.get("orden_narrativo") or 0)

    timeline = [
        {
            "event_id": e["id"], "event": e["title"], "chapter": e["chapter_number"],
            "location": lugares.get(e.get("location_id")), "role": roles_por_evento.get(e["id"]),
            "relato": e.get("description"), "importance": e.get("importance"),
        }
        for e in eventos
    ]
    return {"character_id": character_id, "timeline": timeline}
