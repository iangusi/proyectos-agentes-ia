"""Chat RAG híbrido: pipeline FIJO de 4 pasos (query_analysis -> knowledge_retrieval ->
context_assembly -> response_generation), sin bucle agéntico ni function-calling nativo — a
diferencia del proyecto 02, aquí Chat.txt describe un flujo determinista, no un agente que decide
libremente qué herramienta invocar. `_enrutar` es una tabla estática intent -> estrategia.
"""
from dataclasses import dataclass
import json
from typing import Optional

import config
from domain import tablas
from domain.enums import IntentConsulta
from integrations import gemini_client
from llm.schemas_chat import AnalisisConsulta, RespuestaChat
from services import capitulos_service, personajes_service, progreso_service
from storage.base_repo import RepositorioBase
from storage.vector_base_repo import VectorRepositorioBase

_INSTRUCCIONES_ANALISIS = """Eres el clasificador de intención de un chat sobre un libro. Dada
una pregunta del lector, identifica: el intent (character_motivation, relationship_query,
timeline_query, comparison, interpretation, u open_question si no calza en las anteriores), las
entidades mencionadas (nombres de personajes o lugares, tal como los escribió el lector), y una
referencia temporal si la pregunta la tiene (p. ej. "antes de la boda", "al final del libro")."""

_REGLAS_RESPUESTA = """Eres un acompañante de lectura. Quien te pregunta puede no haber leído el
libro, o haberlo leído sin entenderlo: tu trabajo es que termine de leer tu respuesta habiendo
comprendido de verdad, no habiendo recibido un dato suelto.

Cómo responder:
- Desarrolla la respuesta en varios párrafos (sepáralos con una línea en blanco). Una sola frase
  casi nunca basta.
- La primera vez que nombres a un personaje o un lugar, sitúalo en media frase ("Ismael, el
  farero que llegó a la isla en el capítulo 1"). Nunca des por sabido quién es alguien.
- Cuenta los hechos con su contexto: qué pasó antes que lo explique, qué vino después por su
  causa. Responder "porque se lo prometió a su madre" sin contar la promesa no explica nada.
- En `puntos_clave`, 2-5 ideas que resuman lo esencial de tu respuesta, cada una autoexplicativa.
- En `contexto_para_entender`, el trasfondo que probablemente le falte a quien pregunta para que
  la respuesta tenga sentido. Déjalo vacío si la respuesta ya se basta.
- En `citas`, capítulo y escena de origen siempre que puedas.

Reglas que no puedes romper:
1. Usa ÚNICAMENTE información presente en el contexto de abajo. Extenderse significa EXPLICAR
   mejor lo que el contexto ya dice, jamás añadir hechos, personajes, eventos o relaciones que no
   estén ahí. Un párrafo bonito e inventado es peor que una respuesta corta.
2. Diferencia hechos (evidencia textual directa) de interpretaciones (rasgos de personalidad o
   motivaciones inferidas): márcalas con es_interpretacion=true y dilo también en el texto.
3. El contexto ya viene recortado hasta el capítulo que el lector ha leído. Nunca especules sobre
   lo que pasará después, ni siquiera insinuándolo, aunque te lo pregunten directamente: si te
   piden algo que el contexto no cubre, responde que aún no se ha leído esa parte.
4. Si el contexto no alcanza para responder, dilo explícitamente en vez de inventar."""


@dataclass
class EstrategiaRecuperacion:
    usar_eventos_personaje: bool = False
    usar_relaciones: bool = False
    usar_vectorial: bool = True
    usar_resumenes_capitulo: bool = True
    top_k_vectorial: int = 8


# Los top_k son ~el doble que en la primera versión: con menos fragmentos el modelo tenía material
# para una frase, no para una explicación. Los recaps de capítulo entran en casi todas las
# estrategias porque son lo que permite situar cualquier respuesta en la historia.
_ESTRATEGIAS: dict[IntentConsulta, EstrategiaRecuperacion] = {
    IntentConsulta.MOTIVACION_PERSONAJE: EstrategiaRecuperacion(usar_eventos_personaje=True, top_k_vectorial=8),
    IntentConsulta.RELACION: EstrategiaRecuperacion(usar_eventos_personaje=True, usar_relaciones=True, top_k_vectorial=6),
    IntentConsulta.CRONOLOGIA: EstrategiaRecuperacion(usar_eventos_personaje=True, top_k_vectorial=8),
    IntentConsulta.COMPARACION: EstrategiaRecuperacion(usar_eventos_personaje=True, usar_relaciones=True, top_k_vectorial=10),
    IntentConsulta.INTERPRETACION: EstrategiaRecuperacion(usar_eventos_personaje=True, usar_relaciones=True, top_k_vectorial=12),
    IntentConsulta.ABIERTA: EstrategiaRecuperacion(usar_eventos_personaje=True, usar_relaciones=True, top_k_vectorial=12),
}


def _enrutar(intent: IntentConsulta) -> EstrategiaRecuperacion:
    return _ESTRATEGIAS[intent]


def _resolver_personajes_mencionados(repo: RepositorioBase, book_id: str, entities: list[str]) -> list[str]:
    ids: list[str] = []
    for nombre in entities:
        for alias in repo.listar(tablas.ENTITY_ALIASES, book_id=book_id, entity_type="character", alias=nombre):
            if alias["entity_id"] not in ids:
                ids.append(alias["entity_id"])
    return ids


def _recuperar_estructurado(
    repo: RepositorioBase, book_id: str, analisis: AnalisisConsulta, ultimo_capitulo_permitido: int, estrategia: EstrategiaRecuperacion
) -> dict:
    contexto: dict = {"personajes": [], "eventos": [], "relaciones": []}
    if not (estrategia.usar_eventos_personaje or estrategia.usar_relaciones):
        return contexto

    ids_personajes = _resolver_personajes_mencionados(repo, book_id, analisis.entities)
    for character_id in ids_personajes:
        # SIEMPRE vía obtener_ficha (nunca leyendo characters.description directo): es la única
        # fuente que filtra la descripción/estado por progreso del lector, y también levanta
        # ValueError si el personaje todavía no debería "existir" a este progreso.
        try:
            ficha = personajes_service.obtener_ficha(repo, book_id, character_id, ultimo_capitulo_permitido)
        except ValueError:
            continue
        contexto["personajes"].append(
            {
                "id": character_id,
                "nombre": ficha["canonical_name"],
                "alias": ficha["aliases"],
                "descripcion": ficha["description"],
                # El dossier completo, no solo la descripción: es lo que permite explicar a un
                # personaje en vez de nombrarlo. Ya viene recortado por progreso desde obtener_ficha.
                "retrato": ficha["retrato"],
                "motivacion": ficha["motivacion"],
                "arco": ficha["arco"],
                "rol": ficha["rol"],
                "estado_actual": ficha["status_text"],
            }
        )

        if estrategia.usar_eventos_personaje:
            cronologia = personajes_service.obtener_cronologia(repo, book_id, character_id, ultimo_capitulo_permitido)
            contexto["eventos"].extend(cronologia["timeline"])

        if estrategia.usar_relaciones:
            contexto["relaciones"].extend(ficha["relaciones"])

    return contexto


def _recuperar_vectorial(
    vector_repo: VectorRepositorioBase, book_id: str, pregunta: str, ultimo_capitulo_permitido: int, estrategia: EstrategiaRecuperacion
) -> list[dict]:
    if not estrategia.usar_vectorial:
        return []
    embedding_consulta = gemini_client.generar_embedding(pregunta, task_type="RETRIEVAL_QUERY")
    filtro = progreso_service.construir_filtro_vectorial(book_id, ultimo_capitulo_permitido)
    resultados = vector_repo.buscar_similares(embedding_consulta, filtro, top_k=estrategia.top_k_vectorial)
    return [
        {
            "chapter_number": r.payload.get("chapter_number"),
            "scene_id": r.payload.get("scene_id"),
            "chunk_id": r.payload.get("chunk_id"),
            "content_text": r.payload.get("content_text"),
        }
        for r in resultados
    ]


def _recuperar_resumenes_capitulo(
    repo: RepositorioBase, book_id: str, ultimo_capitulo_permitido: int, estrategia: EstrategiaRecuperacion
) -> list[dict]:
    """Recaps de capítulo del rango leído: la columna vertebral que permite situar cualquier
    respuesta dentro de la historia.

    Solo los `config.CHAT_RESUMENES_COMPLETOS` más recientes van enteros; de los anteriores basta
    el resumen breve, que es un par de frases. Así el contexto crece con el libro sin dispararse.
    """
    if not estrategia.usar_resumenes_capitulo:
        return []
    capitulos = capitulos_service.obtener_resumenes(repo, book_id, ultimo_capitulo_permitido)["capitulos"]
    corte = max(0, len(capitulos) - config.CHAT_RESUMENES_COMPLETOS)
    resumenes = []
    for indice, capitulo in enumerate(capitulos):
        completo = indice >= corte
        resumenes.append(
            {
                "capitulo": capitulo["chapter_number"],
                "titulo": capitulo["chapter_title"],
                "resumen": (capitulo["resumen_extenso"] if completo else None) or capitulo["resumen_breve"],
            }
        )
    return resumenes


def _formatear_historial(historial: Optional[list[dict]]) -> str:
    """Los últimos turnos de la conversación, para que el chat entienda preguntas que se apoyan en
    la anterior ("¿y por qué hizo eso?"). Se recorta a los últimos N turnos: el contexto ya es
    grande y lo viejo aporta poco."""
    if not historial:
        return ""
    recientes = historial[-config.CHAT_MAX_TURNOS_HISTORIAL:]
    lineas = [
        f"{'Lector' if m.get('autor') == 'usuario' else 'Tú'}: {m.get('texto', '')}"
        for m in recientes
        if m.get("texto")
    ]
    return "\n".join(lineas)


def _ensamblar_contexto(
    pregunta: str,
    contexto_estructurado: dict,
    fragmentos: list[dict],
    resumenes_capitulo: Optional[list[dict]] = None,
    historial: Optional[list[dict]] = None,
) -> str:
    partes = [f"Pregunta del lector: {pregunta}"]
    conversacion = _formatear_historial(historial)
    if conversacion:
        partes.append("Conversación previa (la pregunta puede referirse a ella):\n" + conversacion)
    # Se cuenta aparte de `partes` porque el historial NO es contenido del libro: una conversación
    # previa no debe hacer creer al modelo que tiene material para responder.
    secciones_del_libro = 0
    if resumenes_capitulo:
        partes.append(
            "Qué ha pasado en cada capítulo leído (JSON):\n"
            + json.dumps(resumenes_capitulo, ensure_ascii=False, default=str)
        )
        secciones_del_libro += 1
    if contexto_estructurado["personajes"]:
        partes.append("Personajes relevantes (JSON):\n" + json.dumps(contexto_estructurado["personajes"], ensure_ascii=False))
        secciones_del_libro += 1
    if contexto_estructurado["eventos"]:
        partes.append("Eventos relevantes en orden narrativo (JSON):\n" + json.dumps(contexto_estructurado["eventos"], ensure_ascii=False, default=str))
        secciones_del_libro += 1
    if contexto_estructurado["relaciones"]:
        partes.append("Relaciones relevantes (JSON):\n" + json.dumps(contexto_estructurado["relaciones"], ensure_ascii=False))
        secciones_del_libro += 1
    if fragmentos:
        citas = "\n---\n".join(f"[capítulo {f['chapter_number']}] {f['content_text']}" for f in fragmentos)
        partes.append("Fragmentos originales del libro (para citar):\n" + citas)
        secciones_del_libro += 1
    if secciones_del_libro == 0:
        partes.append("No se encontró contexto estructurado ni fragmentos relevantes hasta el capítulo leído.")
    return "\n\n".join(partes)


def responder(
    repo: RepositorioBase,
    vector_repo: VectorRepositorioBase,
    book_id: str,
    pregunta: str,
    ultimo_capitulo_permitido: int,
    historial: Optional[list[dict]] = None,
) -> RespuestaChat:
    analisis = gemini_client.generar_structured(f"{_INSTRUCCIONES_ANALISIS}\n\nPregunta: {pregunta}", AnalisisConsulta)
    estrategia = _enrutar(analisis.intent)
    contexto_estructurado = _recuperar_estructurado(repo, book_id, analisis, ultimo_capitulo_permitido, estrategia)
    fragmentos = _recuperar_vectorial(vector_repo, book_id, pregunta, ultimo_capitulo_permitido, estrategia)
    resumenes = _recuperar_resumenes_capitulo(repo, book_id, ultimo_capitulo_permitido, estrategia)
    contexto = _ensamblar_contexto(pregunta, contexto_estructurado, fragmentos, resumenes, historial)
    return gemini_client.generar_structured(
        f"{_REGLAS_RESPUESTA}\n\n{contexto}",
        RespuestaChat,
        temperature=config.TEMPERATURA_CHAT,
        max_output_tokens=config.MAX_OUTPUT_TOKENS,
    )
