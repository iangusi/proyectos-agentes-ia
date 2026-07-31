"""Paso 14b: síntesis de un capítulo YA analizado, redactada para el lector.

Los pasos 13/14 extraen hechos escena por escena y los guardan como metadato de recuperación
(títulos, evidencia, importancia). Eso hace posible buscar, pero no comprender: nadie entiende un
libro leyendo una lista de títulos de evento. Este paso cierra ese hueco con UNA llamada al LLM
por capítulo que produce prosa: el recap del capítulo, el dossier de cada personaje activo en él y
la explicación de sus relaciones.

Por qué la granularidad es el capítulo y no la escena ni el libro:
- El modelo anti-spoiler del proyecto ya es por capítulo (`progreso_service.filtrar_por_capitulo`,
  snapshots con `chapter_id`), así que todo lo que aquí se persiste con un `chapter_id` queda
  filtrado por el progreso del lector sin una sola línea de lógica nueva.
- Una llamada por capítulo (y no por personaje y capítulo) mantiene el coste en +1 request por
  capítulo, que importa con la cuota diaria del free tier de Gemini.

Es idempotente: reejecutarlo sobre un capítulo ya sintetizado actualiza las filas existentes en
vez de duplicarlas (de ahí los UNIQUE en storage/schema.sql). scripts/resintetizar_libro.py se
apoya en eso para poblar libros ingeridos antes de que este paso existiera.
"""
from dataclasses import dataclass
import json
from typing import Optional

import config
from domain import tablas
from integrations import gemini_client
from llm.schemas_sintesis import SintesisCapitulo
from storage.base_repo import RepositorioBase

_INSTRUCCIONES = """Eres un divulgador narrativo. Tu trabajo es que una persona que NO ha leído
este libro —y que no va a leerlo— entienda de verdad qué pasa en este capítulo, quién es cada
personaje y por qué importa lo que ocurre.

Recibes el material ya extraído del capítulo: el resumen de cada una de sus escenas en orden, el
relato de cada uno de sus eventos, quién participa en ellos, y el estado de la historia hasta el
capítulo anterior — el detalle completo de los capítulos más recientes (`capitulos_anteriores`),
un digest de todo lo anterior a esos (`resumen_acumulado_previo`, puede venir vacío si el libro
todavía no tiene tantos capítulos), y los personajes recientes o recurrentes (`personajes_conocidos`,
no necesariamente todos los que hayan aparecido en el libro). Con eso redacta:

- `resumen_breve`: 2-3 frases. Lo que le contarías a alguien que solo quiere seguir el hilo de la
  historia: qué ocurre en este capítulo y en qué queda. Es lo primero (a veces lo único) que va a
  leer, así que tiene que sostenerse solo.
- `resumen_extenso`: 500-900 palabras. Cuenta el capítulo entero de principio a fin, en orden, en
  prosa continua y en presente. Nombra siempre a los personajes (nunca "el protagonista" a secas)
  y sitúa cada escena en su lugar. Parafrasea los diálogos que importan, recoge el detalle
  concreto (lo que se ve, se oye, se decide) y no te saltes ninguna escena. Debe leerse como el
  capítulo contado por alguien que acaba de leerlo. Si el capítulo es muy corto, escribe menos: la
  fidelidad manda sobre la extensión.
- `dossiers`: uno por cada personaje relevante en el capítulo. Escribe cada campo como texto
  corrido, no como etiquetas:
    * `retrato`: 2-3 párrafos. Quién es esta persona tal como se la conoce AL TERMINAR este
      capítulo: qué sabemos de su pasado, cómo es, cómo habla y actúa, cómo la ven los demás.
    * `estado_actual`: dónde está y cómo está al cerrar el capítulo.
    * `motivacion`: qué quiere y por qué, según lo que el texto ha mostrado.
    * `arco_hasta_aqui`: cómo ha cambiado desde su primera aparición hasta ahora.
    * `rol_en_la_historia`: qué función cumple en la trama (protagonista, antagonista, catalizador,
      testigo…) explicada, no solo nombrada.
- `relaciones_explicadas`: para cada par de personajes con vínculo visible, 2-4 frases contando
  qué los une, cómo llegaron a eso y cómo está esa relación al terminar el capítulo.
- `resumen_acumulado_historia`: comprime `resumen_acumulado_previo` (si vino) + lo esencial de ESTE
  capítulo en UN SOLO digest de la historia completa hasta aquí. Máximo 250-300 palabras SIEMPRE,
  sin importar cuántos capítulos lleve el libro: solo los hilos de trama y personajes que de verdad
  importan para seguir la historia, no un resumen escena por escena. Si `resumen_acumulado_previo`
  no vino (es de los primeros capítulos), redáctalo desde cero con lo que sabes hasta ahora.

REGLAS QUE NO PUEDES ROMPER:
1. Usa ÚNICAMENTE lo que aparece en el material del capítulo y en el estado de los capítulos
   anteriores. Extenderse es explicar mejor, nunca inventar sucesos, motivaciones no sugeridas ni
   relleno decorativo.
2. NUNCA anticipes nada posterior a este capítulo, ni siquiera insinuándolo. Escribe como si el
   libro terminara aquí: quien lea esto puede ir justo por este capítulo y arruinarle una
   revelación futura es el peor fallo posible.
3. Los dossiers describen al personaje tal como se le conoce AL TERMINAR ESTE CAPÍTULO, no al
   final del libro.
4. Si algo no se sabe todavía, dilo ("no se explica aún por qué…") en vez de rellenarlo.
5. TODO va en prosa continua: nada de encabezados, viñetas, listas ni fórmulas del tipo
   "Qué cambia:", "Por qué importa:" o "En resumen:". Estás contando una historia, no rellenando
   una ficha de estudio."""


@dataclass
class ResultadoSintesisCapitulo:
    chapter_id: str
    resumen_generado: bool = False
    dossiers_guardados: int = 0
    relaciones_explicadas: int = 0


def _recopilar_material(repo: RepositorioBase, book_id: str, chapter: dict) -> dict:
    """Arma, leyendo solo de la base, todo lo que el LLM necesita para redactar el capítulo."""
    personajes_por_id = {p["id"]: p["canonical_name"] for p in repo.listar(tablas.CHARACTERS, book_id=book_id)}
    lugares_por_id = {l["id"]: l["canonical_name"] for l in repo.listar(tablas.LOCATIONS, book_id=book_id)}

    escenas = sorted(
        repo.listar(tablas.SCENES, chapter_id=chapter["id"]),
        key=lambda e: e.get("sequence_number") or 0,
    )
    material_escenas = [
        {
            "orden": escena.get("sequence_number"),
            "resumen": escena.get("resumen") or "",
            "personajes": escena.get("notas_personajes") or [],
        }
        for escena in escenas
    ]

    eventos = sorted(
        repo.listar(tablas.EVENTS, book_id=book_id, chapter_id=chapter["id"]),
        key=lambda e: e.get("orden_narrativo") or 0,
    )
    material_eventos = []
    for evento in eventos:
        participantes = [
            {"personaje": personajes_por_id.get(p["character_id"], "?"), "rol": p.get("role")}
            for p in repo.listar(tablas.EVENT_PARTICIPANTS, event_id=evento["id"])
        ]
        material_eventos.append(
            {
                "titulo": evento.get("title"),
                "relato": evento.get("description"),  # la columna guarda el relato (ver paso 14)
                "importancia": evento.get("importance"),
                "lugar": lugares_por_id.get(evento.get("location_id")),
                "participantes": participantes,
            }
        )

    return {"escenas": material_escenas, "eventos": material_eventos}


def _contexto_capitulos_anteriores(repo: RepositorioBase, book_id: str, chapter: dict) -> dict:
    """Resúmenes y dossiers de los capítulos previos, para que el arco sea acumulativo.

    Acotado a propósito (config.VENTANA_CAPITULOS_SINTESIS / UMBRAL_APARICIONES_PERSONAJE_PRINCIPAL)
    para que este contexto no crezca sin límite capítulo a capítulo en libros largos: solo los
    últimos capítulos entran con su resumen completo, el resto queda comprimido en
    `resumen_acumulado_previo` (ver SintesisCapitulo.resumen_acumulado_historia, que cada capítulo
    regenera a partir del anterior); de los personajes, solo entran los vistos recientemente o los
    recurrentes (con dossier en varios capítulos, aunque lleven tiempo sin aparecer) — no todos los
    que hayan aparecido alguna vez en el libro.

    Solo se miran capítulos con `sequence_number` ESTRICTAMENTE MENOR: incluir uno posterior
    metería material del futuro en un texto que se le muestra a un lector que quizá va justo por
    aquí.
    """
    capitulos_previos = [
        c for c in repo.listar(tablas.CHAPTERS, book_id=book_id)
        if (c.get("sequence_number") or 0) < (chapter.get("sequence_number") or 0)
    ]
    capitulos_previos.sort(key=lambda c: c.get("sequence_number") or 0)

    ventana = capitulos_previos[-config.VENTANA_CAPITULOS_SINTESIS:] if config.VENTANA_CAPITULOS_SINTESIS else []
    fuera_de_ventana = capitulos_previos[: len(capitulos_previos) - len(ventana)]

    resumenes = []
    for previo in ventana:
        filas = repo.listar(tablas.CHAPTER_SUMMARIES, chapter_id=previo["id"])
        if filas:
            resumenes.append(
                {
                    "capitulo": previo.get("sequence_number"),
                    "titulo": previo.get("display_title"),
                    "resumen": filas[0].get("resumen_breve"),
                }
            )

    # El digest de "todo lo anterior" es el resumen_acumulado del capítulo previo más reciente que
    # quedó fuera de la ventana — cada capítulo ya lo regeneró comprimiendo el suyo, así que no hay
    # que reconstruirlo aquí, solo leer el más reciente disponible.
    resumen_acumulado_previo = None
    for previo in reversed(fuera_de_ventana):
        filas = repo.listar(tablas.CHAPTER_SUMMARIES, chapter_id=previo["id"])
        if filas and filas[0].get("resumen_acumulado"):
            resumen_acumulado_previo = filas[0]["resumen_acumulado"]
            break

    # Dossier más reciente de cada personaje entre TODOS los capítulos anteriores (forward-scan: se
    # recorren en orden ascendente y gana el último capítulo previo que lo describió), más en
    # cuántos capítulos distintos aparece (para detectar recurrentes fuera de la ventana reciente).
    # Se consulta capítulo a capítulo en vez de traer la tabla entera porque
    # character_personality_snapshots no tiene book_id: un listado sin filtro devolvería los
    # snapshots de todos los libros.
    personajes_por_id = {p["id"]: p for p in repo.listar(tablas.CHARACTERS, book_id=book_id)}
    dossiers_previos: dict[str, dict] = {}
    apariciones: dict[str, int] = {}
    for previo in capitulos_previos:
        for snapshot in repo.listar(tablas.CHARACTER_PERSONALITY_SNAPSHOTS, chapter_id=previo["id"]):
            personaje = personajes_por_id.get(snapshot.get("character_id"))
            nombre = personaje.get("canonical_name") if personaje else None
            if nombre is None:
                continue
            apariciones[nombre] = apariciones.get(nombre, 0) + 1
            if not snapshot.get("retrato"):
                continue
            dossiers_previos[nombre] = {
                "nombre": nombre,
                "retrato": snapshot.get("retrato"),
                "arco_hasta_aqui": snapshot.get("arco"),
            }

    numero_inicio_ventana = ventana[0].get("sequence_number") if ventana else None
    ultimo_visto_por_nombre = {p["canonical_name"]: p.get("last_seen_chapter_number") for p in personajes_por_id.values()}
    personajes_conocidos = [
        dossier for nombre, dossier in dossiers_previos.items()
        if (numero_inicio_ventana is not None and (ultimo_visto_por_nombre.get(nombre) or -1) >= numero_inicio_ventana)
        or apariciones.get(nombre, 0) >= config.UMBRAL_APARICIONES_PERSONAJE_PRINCIPAL
    ]

    return {
        "capitulos_anteriores": resumenes,
        "resumen_acumulado_previo": resumen_acumulado_previo,
        "personajes_conocidos": personajes_conocidos,
    }


def _persistir_resumen(repo: RepositorioBase, book_id: str, chapter_id: str, sintesis: SintesisCapitulo) -> None:
    campos = {
        "resumen_breve": sintesis.resumen_breve,
        "resumen_extenso": sintesis.resumen_extenso,
        "resumen_acumulado": sintesis.resumen_acumulado_historia,
    }
    existente = repo.listar(tablas.CHAPTER_SUMMARIES, chapter_id=chapter_id)
    if existente:
        repo.actualizar(tablas.CHAPTER_SUMMARIES, "id", existente[0]["id"], campos)
    else:
        repo.insertar(tablas.CHAPTER_SUMMARIES, "id", {"book_id": book_id, "chapter_id": chapter_id, **campos})


def _persistir_dossiers(repo: RepositorioBase, book_id: str, chapter_id: str, sintesis: SintesisCapitulo) -> int:
    """Escribe cada dossier en el snapshot (personaje, capítulo), que es la fila que
    personajes_service reconstruye por forward-scan filtrado por progreso."""
    ids_por_nombre = {p["canonical_name"]: p["id"] for p in repo.listar(tablas.CHARACTERS, book_id=book_id)}
    guardados = 0
    for dossier in sintesis.dossiers:
        character_id = ids_por_nombre.get(dossier.nombre_canonico)
        if character_id is None:
            continue  # el LLM nombró a alguien que el paso 14 nunca creó: se ignora, no se inventa
        campos = {
            "retrato": dossier.retrato,
            "motivacion": dossier.motivacion,
            "arco": dossier.arco_hasta_aqui,
            "rol": dossier.rol_en_la_historia,
            "status_text": dossier.estado_actual,
        }
        existente = repo.listar(tablas.CHARACTER_PERSONALITY_SNAPSHOTS, character_id=character_id, chapter_id=chapter_id)
        if existente:
            repo.actualizar(tablas.CHARACTER_PERSONALITY_SNAPSHOTS, "id", existente[0]["id"], campos)
        else:
            repo.insertar(
                tablas.CHARACTER_PERSONALITY_SNAPSHOTS, "id",
                {"character_id": character_id, "chapter_id": chapter_id, "summary": dossier.retrato, "traits": [], **campos},
            )
        guardados += 1
    return guardados


def _buscar_relacion(repo: RepositorioBase, book_id: str, id_a: str, id_b: str) -> Optional[dict]:
    """La relación entre A y B, en cualquiera de los dos sentidos (el par no está normalizado en
    `relationships`: se guarda tal como lo reportó la escena que la observó)."""
    for origen, destino in ((id_a, id_b), (id_b, id_a)):
        filas = repo.listar(tablas.RELATIONSHIPS, book_id=book_id, source_character_id=origen, target_character_id=destino)
        if filas:
            return filas[0]
    return None


def _persistir_relaciones(repo: RepositorioBase, book_id: str, chapter_id: str, sintesis: SintesisCapitulo) -> int:
    ids_por_nombre = {p["canonical_name"]: p["id"] for p in repo.listar(tablas.CHARACTERS, book_id=book_id)}
    guardadas = 0
    for relacion in sintesis.relaciones_explicadas:
        id_a = ids_por_nombre.get(relacion.personaje_a)
        id_b = ids_por_nombre.get(relacion.personaje_b)
        if id_a is None or id_b is None:
            continue
        fila_relacion = _buscar_relacion(repo, book_id, id_a, id_b)
        if fila_relacion is None:
            continue  # solo explicamos vínculos que el paso 14 ya registró como relación real
        existente = repo.listar(tablas.RELATIONSHIP_SNAPSHOTS, relationship_id=fila_relacion["id"], chapter_id=chapter_id)
        if existente:
            repo.actualizar(tablas.RELATIONSHIP_SNAPSHOTS, "id", existente[0]["id"], {"explicacion": relacion.explicacion})
        else:
            repo.insertar(
                tablas.RELATIONSHIP_SNAPSHOTS, "id",
                {"relationship_id": fila_relacion["id"], "chapter_id": chapter_id, "explicacion": relacion.explicacion},
            )
        guardadas += 1
    return guardadas


def ejecutar(repo: RepositorioBase, book_id: str, chapter: dict) -> ResultadoSintesisCapitulo:
    material = _recopilar_material(repo, book_id, chapter)
    if not material["escenas"] and not material["eventos"]:
        # Capítulo sin nada analizado (p. ej. una sección vacía detectada como capítulo): no hay
        # nada que sintetizar y una llamada al LLM aquí solo gastaría cuota.
        return ResultadoSintesisCapitulo(chapter_id=chapter["id"])

    entrada = {
        "capitulo": {"numero": chapter.get("sequence_number"), "titulo": chapter.get("display_title")},
        **_contexto_capitulos_anteriores(repo, book_id, chapter),
        **material,
    }
    prompt = (
        f"{_INSTRUCCIONES}\n\n## Material del capítulo y contexto previo (JSON)\n"
        f"{json.dumps(entrada, ensure_ascii=False, default=str, indent=2)}"
    )
    sintesis = gemini_client.generar_structured(
        prompt,
        SintesisCapitulo,
        temperature=config.TEMPERATURA_SINTESIS,
        max_output_tokens=config.MAX_OUTPUT_TOKENS,
    )

    _persistir_resumen(repo, book_id, chapter["id"], sintesis)
    return ResultadoSintesisCapitulo(
        chapter_id=chapter["id"],
        resumen_generado=True,
        dossiers_guardados=_persistir_dossiers(repo, book_id, chapter["id"], sintesis),
        relaciones_explicadas=_persistir_relaciones(repo, book_id, chapter["id"], sintesis),
    )
