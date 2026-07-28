"""Paso 15: recalcula orden_narrativo y parallel_group_id para TODOS los eventos del libro.

No filtra por progreso del lector (eso es responsabilidad de services/progreso_service en el
momento de la consulta) — aquí solo se calculan propiedades estructurales del libro completo.
Es barato de recorrer (a lo sumo unos cientos de eventos) y se puede recalcular por completo cada
vez que se agrega un capítulo, sin tocar embeddings ni el análisis LLM ya hecho.
"""
from dataclasses import dataclass
import uuid

from domain import tablas
from storage.base_repo import RepositorioBase


@dataclass
class ResultadoTimelineGeneration:
    events_processed: int
    parallel_groups: int


def _agrupar_simultaneos(eventos: list[dict]) -> dict[str, str]:
    """Devuelve un parallel_group_id para CADA evento — incluso los que no comparten con nadie
    reciben un grupo propio de un solo miembro. Así nunca hace falta "limpiar" un UUID a NULL,
    que el contrato de RepositorioBase.actualizar no puede expresar de forma segura para una
    columna UUID (su convención de cadena vacía "" solo es válida en columnas TEXT)."""
    padre: dict[str, str] = {}

    def encontrar(x: str) -> str:
        padre.setdefault(x, x)
        while padre[x] != x:
            x = padre[x]
        return x

    def unir(a: str, b: str) -> None:
        ra, rb = encontrar(a), encontrar(b)
        if ra != rb:
            padre[ra] = rb

    for evento in eventos:
        padre.setdefault(evento["id"], evento["id"])
        if evento.get("time_relation_type") == "simultaneo" and evento.get("related_event_id"):
            unir(evento["id"], evento["related_event_id"])

    grupos: dict[str, list[str]] = {}
    for evento_id in padre:
        grupos.setdefault(encontrar(evento_id), []).append(evento_id)

    asignacion: dict[str, str] = {}
    for miembros in grupos.values():
        grupo_id = str(uuid.uuid4())
        for miembro in miembros:
            asignacion[miembro] = grupo_id
    return asignacion


def ejecutar(repo: RepositorioBase, book_id: str) -> ResultadoTimelineGeneration:
    eventos = repo.listar(tablas.EVENTS, book_id=book_id)
    if not eventos:
        return ResultadoTimelineGeneration(events_processed=0, parallel_groups=0)

    capitulos = {c["id"]: c["sequence_number"] for c in repo.listar(tablas.CHAPTERS, book_id=book_id)}
    scene_ids = {e["scene_id"] for e in eventos if e.get("scene_id")}
    escenas = {sid: repo.obtener_por_id(tablas.SCENES, "id", sid) for sid in scene_ids}

    def clave_orden(evento: dict):
        capitulo_seq = capitulos.get(evento.get("chapter_id"), 0)
        escena = escenas.get(evento.get("scene_id"))
        escena_seq = escena["sequence_number"] if escena else 0
        return (capitulo_seq, escena_seq, evento.get("created_at") or "")

    eventos_ordenados = sorted(eventos, key=clave_orden)
    grupos_simultaneos = _agrupar_simultaneos(eventos)

    for i, evento in enumerate(eventos_ordenados, start=1):
        repo.actualizar(
            tablas.EVENTS, "id", evento["id"],
            {"orden_narrativo": i, "parallel_group_id": grupos_simultaneos[evento["id"]]},
        )

    tamanos_grupo: dict[str, int] = {}
    for grupo_id in grupos_simultaneos.values():
        tamanos_grupo[grupo_id] = tamanos_grupo.get(grupo_id, 0) + 1
    grupos_reales = sum(1 for tamano in tamanos_grupo.values() if tamano >= 2)

    return ResultadoTimelineGeneration(
        events_processed=len(eventos_ordenados),
        parallel_groups=grupos_reales,
    )
